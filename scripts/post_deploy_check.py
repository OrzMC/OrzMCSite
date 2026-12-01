#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""发布后自检（CI 阻断）：确认线上产物是「这一次」部署后的健康站点。

背景：2026-12-01 GSC 报「无法读取此站点地图」，回查发现抓取正好落在 GitHub Pages
的部署窗口里（那一次同时换了 sitemap 模板与条数 59→21），Google 抓到的不是 XML，
错误状态被它记住并挂了一整天。与其事后去 GSC 猜，不如在每次发布的 workflow 里
自己先验一遍：不健康就让 run 直接 red。

检查项：
  1. /sitemap.xml → 200、XML 可解析、条目 ≥1、全部属于本站、不含标签/分类页（薄页策略）
  2. /robots.txt  → 200、Allow: /、声明 Sitemap、显式放行 GPTBot（GEO）
  3. /llms.txt    → 200、以 "# " 开头、含「## 主要页面」（GEO）
  4. /            → 200、有 title / meta description / canonical
  5. 广告位       → [ads].enabled=false 时首页/文章页**不得**出现 adsbygoogle（零广告字节），
                    且 /ads.txt 为 404；enabled=true 时必须有加载器 + 合法 ads.txt 记录
  6. 标签页       → noindex, follow（薄内容不参与索引）

部署后 GitHub Pages 的 CDN 有 max-age=600，新产物可能要几十秒才生效，
所以默认会重试：`--wait`（总时长）/ `--interval`（间隔）。

用法：
  python3 scripts/post_deploy_check.py                       # 校验线上
  python3 scripts/post_deploy_check.py --base-url http://127.0.0.1:8000
  python3 scripts/post_deploy_check.py --wait 300 --interval 15
  python3 scripts/post_deploy_check.py --expect-ads on|off   # 覆盖自动探测
退出码 1 = 有失败项（CI 应阻断）。
"""
from __future__ import annotations

import argparse
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

try:  # Python ≥ 3.11；更老的环境回退到正则解析（CI 与本地都用 3.11+）
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None  # type: ignore[assignment]

REPO = Path(__file__).resolve().parents[1]
PARAMS = REPO / "config" / "_default" / "params.toml"
HUGO = REPO / "config" / "_default" / "hugo.toml"
UA = "Mozilla/5.0 (compatible; OrzMC-PostDeploy/1.0; +https://orzmc.jokerhub.cn)"
NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def header(headers: dict[str, str], name: str) -> str:
    """大小写无关地取头（http.client 给的首字母大写形式与 CDN 不一定一致）。"""
    lowered = name.lower()
    for key, value in headers.items():
        if key.lower() == lowered:
            return value
    return ""


def load_base_url() -> str:
    """从 hugo.toml 读 baseURL —— sitemap / robots 里的绝对 URL 应以它为准，
    而不是我们实际请求的 --base-url（本地校验时两者不同，否则会误报站外 URL）。"""
    try:
        text = HUGO.read_text(encoding="utf-8")
    except Exception:  # noqa: BLE001
        return "https://orzmc.jokerhub.cn"
    m = re.search(r'(?m)^baseURL\s*=\s*"([^"]+)"', text)
    return (m.group(1) if m else "https://orzmc.jokerhub.cn").rstrip("/")


def expected_origin() -> str:
    base = load_base_url()
    m = re.match(r"(https?://[^/]+)", base)
    return m.group(1) if m else base


def fetch(url: str, timeout: int = 30) -> tuple[int, dict[str, str], bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers or {}), exc.read() or b""


def load_ads_config() -> tuple[bool, str]:
    """读 params.toml 的 [ads]：返回 (是否启用, adsense_client)。"""
    try:
        text = PARAMS.read_text(encoding="utf-8")
    except Exception as exc:  # noqa: BLE001 - 配置读不出来不算致命，按“关闭”处理并提示
        print(f"  ! 读不到 {PARAMS}（{exc}），按未启用广告处理", file=sys.stderr)
        return False, ""
    if tomllib is not None:
        ads = (tomllib.loads(text).get("ads") or {})
        return bool(ads.get("enabled")), str(ads.get("adsense_client") or "")
    # 回退：只在 [ads] 段内找 enabled / adsense_client
    block = re.search(r"(?ms)^\[ads\]$(.*?)(?=^\[|\Z)", text)
    body = block.group(1) if block else ""
    enabled = bool(re.search(r"(?m)^enabled\s*=\s*true", body))
    client = re.search(r'(?m)^adsense_client\s*=\s*"([^"]*)"', body)
    return enabled, client.group(1) if client else ""


def check_sitemap(base: str) -> tuple[list[str], list[str]]:
    """返回 (failures, 文章 URL 列表)。"""
    fails: list[str] = []
    status, headers, body = fetch(f"{base}/sitemap.xml?postdeploy={int(time.time())}")
    if status != 200:
        return [f"/sitemap.xml HTTP {status}"], []
    ctype = header(headers, "Content-Type")
    if "xml" not in ctype.lower():
        fails.append(f"/sitemap.xml Content-Type 不是 XML（{ctype!r}）")
    try:
        root = ET.fromstring(body)
    except ET.ParseError as exc:
        return fails + [f"/sitemap.xml 不是合法 XML：{exc}"], []
    if not root.tag.endswith("urlset"):
        fails.append(f"/sitemap.xml 根节点不是 urlset（{root.tag}）")
    locs = [e.text.strip() for e in root.iter("{" + NS["sm"] + "}loc") if e.text]
    if not locs:
        fails.append("/sitemap.xml 没有任何 <loc>")
    origin = expected_origin()
    outside = [u for u in locs if not u.startswith(origin + "/")]
    if outside:
        fails.append(f"/sitemap.xml 含站外 URL：{outside[:3]}")
    thin = [u for u in locs if "/tags/" in u or "/categories/" in u]
    if thin:
        fails.append(f"/sitemap.xml 含标签/分类薄页（应已 noindex 且移出）：{thin[:3]}")
    posts = [u for u in locs if "/posts/" in u and not u.rstrip("/").endswith("/posts")]
    if not posts:
        fails.append("/sitemap.xml 里没有文章 URL")
    return fails, posts


def check_robots(base: str) -> list[str]:
    fails: list[str] = []
    status, _, body = fetch(f"{base}/robots.txt?postdeploy={int(time.time())}")
    text = body.decode("utf-8", "replace")
    if status != 200:
        return [f"/robots.txt HTTP {status}"]
    if "Allow: /" not in text:
        fails.append("/robots.txt 缺少 Allow: /（生产环境应为放行）")
    if f"Sitemap: {expected_origin()}/sitemap.xml" not in text:
        fails.append("/robots.txt 未声明 sitemap")
    if "GPTBot" not in text:
        fails.append("/robots.txt 未放行 GPTBot（GEO）")
    return fails


def check_llms(base: str) -> list[str]:
    status, _, body = fetch(f"{base}/llms.txt?postdeploy={int(time.time())}")
    text = body.decode("utf-8", "replace")
    if status != 200:
        return [f"/llms.txt HTTP {status}"]
    fails: list[str] = []
    if not text.startswith("# "):
        fails.append("/llms.txt 未以 H1 站名开头")
    if "## 主要页面" not in text:
        fails.append("/llms.txt 缺少「## 主要页面」段")
    return fails


def check_home(base: str) -> list[str]:
    status, _, body = fetch(f"{base}/?postdeploy={int(time.time())}")
    if status != 200:
        return [f"/ HTTP {status}"]
    html = body.decode("utf-8", "replace")
    fails: list[str] = []
    if "<title>" not in html:
        fails.append("/ 缺少 <title>")
    if "name=description" not in html and 'name="description"' not in html:
        fails.append("/ 缺少 meta description")
    if "rel=canonical" not in html and 'rel="canonical"' not in html:
        fails.append("/ 缺少 canonical")
    return fails


def check_taxonomy(base: str) -> list[str]:
    status, _, body = fetch(f"{base}/tags/?postdeploy={int(time.time())}")
    if status != 200:
        return [f"/tags/ HTTP {status}"]
    html = body.decode("utf-8", "replace")
    if "noindex" not in html:
        return ["/tags/ 未标 noindex（薄内容策略失效）"]
    return []


def check_ads(base: str, enabled: bool, client: str, post_url: str | None) -> list[str]:
    fails: list[str] = []
    status, _, body = fetch(f"{base}/ads.txt?postdeploy={int(time.time())}")
    text = body.decode("utf-8", "replace").strip()

    if not enabled or not client:
        if status == 200 and text:
            fails.append(f"/ads.txt 在广告关闭时仍有内容：{text[:60]!r}")
        for page, label in ((f"{base}/", "首页"), (post_url, "文章页")):
            if not page:
                continue
            _, _, html = fetch(f"{page}?postdeploy={int(time.time())}")
            if b"adsbygoogle" in html:
                fails.append(f"{label}在 [ads].enabled=false 时仍输出 adsbygoogle（应为零广告字节）")
        return fails

    if status != 200:
        fails.append(f"广告已启用但 /ads.txt HTTP {status}")
    elif "google.com, pub-" not in text:
        fails.append(f"/ads.txt 内容不合法：{text[:60]!r}")
    _, _, html = fetch(f"{base}/?postdeploy={int(time.time())}")
    if b"adsbygoogle.js" not in html:
        fails.append("广告已启用但首页没有 AdSense 加载器")
    return fails


def run_once(base: str, ads_enabled: bool, client: str) -> list[str]:
    fails: list[str] = []
    sm_fails, posts = check_sitemap(base)
    fails += sm_fails
    if posts:
        print(f"  sitemap：{len(posts)} 篇文章 URL，示例 {posts[0]}")
    for label, fn in (
        ("robots.txt", lambda: check_robots(base)),
        ("llms.txt", lambda: check_llms(base)),
        ("首页", lambda: check_home(base)),
        ("标签页", lambda: check_taxonomy(base)),
        ("广告位", lambda: check_ads(base, ads_enabled, client, posts[0] if posts else None)),
    ):
        sub = fn()
        if sub:
            fails += [f"{label}: {f}" for f in sub]
        else:
            print(f"  {label}：OK")
    return fails


def main() -> int:
    ap = argparse.ArgumentParser(description="OrzMC 官网发布后自检")
    ap.add_argument("--base-url", default="https://orzmc.jokerhub.cn")
    ap.add_argument("--wait", type=int, default=240, help="CDN 生效等待上限（秒）")
    ap.add_argument("--interval", type=int, default=15, help="重试间隔（秒）")
    ap.add_argument("--expect-ads", choices=["auto", "on", "off"], default="auto")
    args = ap.parse_args()

    base = args.base_url.rstrip("/")
    enabled, client = load_ads_config()
    if args.expect_ads == "on":
        enabled = True
    elif args.expect_ads == "off":
        enabled = False

    print(f"发布后自检：{base}（广告 {'已启用' if enabled else '关闭'}，等待上限 {args.wait}s）")
    start = time.time()
    fails: list[str] = []
    while True:
        fails = run_once(base, enabled, client)
        if not fails:
            print(f"自检通过（{time.time() - start:.0f}s）")
            return 0
        elapsed = time.time() - start
        if elapsed + args.interval > args.wait:
            break
        print(f"  未通过（{elapsed:.0f}s），{args.interval}s 后重试：{fails[0]}")
        time.sleep(args.interval)

    print(f"\n自检失败：{len(fails)} 项", file=sys.stderr)
    for f in fails:
        print(f"  [error] {f}", file=sys.stderr)
    print(
        "\n排查提示：若只是刚部署完 → CDN max-age=600，稍后重跑；"
        "若 sitemap/ads.txt 长期不一致 → 检查 deploy 是否成功推送 gh-pages。",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
