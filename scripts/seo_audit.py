#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全站 GEO/SEO 审计（发布后手动 / 定期运行，纯标准库）。

检查 sitemap 里的全部 URL、llms.txt、robots.txt：
  - HTTP 200（不跟随到错误页）
  - canonical 与 sitemap URL 一致
  - 无 noindex
  - title / description / H1 存在；description 长度 20–160
  - 全站 title / description 不重复
  - llms.txt / robots.txt 可访问，robots 声明 sitemap
  - 站长验证（GSC / Bing）：页面 meta 没有时再用 DoH 查 DNS TXT（网域资源验证）

用法：
  python3 scripts/seo_audit.py                    # 审计线上 https://orzmc.jokerhub.cn
  python3 scripts/seo_audit.py --base-url http://127.0.0.1:1313
  python3 scripts/seo_audit.py --jobs 4 --max-desc 180
退出码 1 = 有错误；0 = 通过（警告不影响）。
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter

UA = "Mozilla/5.0 (compatible; OrzMC-SEO-Audit/1.0; +https://orzmc.jokerhub.cn)"
MIN_DESC = 20


def fetch(url: str, timeout: int = 30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, resp.geturl(), resp.read().decode("utf-8", "replace")


def strip_query(url: str) -> str:
    return urllib.parse.urlsplit(url)._replace(query="", fragment="").geturl()


def text(pattern: str, html: str):
    m = re.search(pattern, html, re.S)
    return m.group(1).strip() if m else None


def audit_page(url: str, ts: str, max_desc: int) -> dict:
    try:
        status, _, html = fetch(f"{url}?seo_audit={ts}")
    except Exception as exc:  # noqa: BLE001 - 审计脚本需要把网络错误作为结果返回
        return {"url": url, "error": str(exc)}

    canon = text(r'<link rel=canonical href=([^ >]+)', html)
    robots = text(r'<meta name=robots content="([^"]*)"', html)
    desc = text(r'<meta name=description content="([^"]*)"', html)
    h1 = len(re.findall(r"<h1[^>]*>", html))
    return {
        "url": url,
        "status": status,
        "canonical": canon,
        "robots": robots,
        "title": text(r"<title>(.*?)</title>", html),
        "desc": desc,
        "desc_len": len(desc) if desc else 0,
        "h1": h1,
    }


def doh_txt(name: str) -> list[str]:
    """DoH（DNS over HTTPS）查 TXT 记录，用于判断站长验证是不是走的 DNS（网域资源）。

    纯标准库、不需要装 dnsutils：`dns.google` 优先，`cloudflare-dns.com` 兜底；
    两者都不可达时返回空列表（调用方应把“查不到”当作“未知”而不是“没验证”）。
    """
    for endpoint in (
        "https://dns.google/resolve?name={}&type=TXT",
        "https://cloudflare-dns.com/dns-query?name={}&type=TXT",
    ):
        try:
            req = urllib.request.Request(
                endpoint.format(name),
                headers={"User-Agent": UA, "accept": "application/dns-json"},
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8", "replace"))
        except Exception:  # noqa: BLE001 - DoH 不可用不影响审计
            continue
        return [
            str(a.get("data", "")).strip('"')
            for a in (data.get("Answer") or [])
            if a.get("type") == 16
        ]
    return []


def main() -> int:
    ap = argparse.ArgumentParser(description="OrzMC 官网 GEO/SEO 审计")
    ap.add_argument("--base-url", default="https://orzmc.jokerhub.cn")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--max-desc", type=int, default=160)
    args = ap.parse_args()

    base = args.base_url.rstrip("/")
    ts = str(int(time.time()))
    errors: list[str] = []
    warnings: list[str] = []
    infos: list[str] = []

    # 1) sitemap / llms / robots
    try:
        _, _, sitemap = fetch(f"{base}/sitemap.xml?seo_audit={ts}")
        urls = re.findall(r"<loc>(.*?)</loc>", sitemap)
    except Exception as exc:  # noqa: BLE001
        print(f"[error] sitemap 不可用：{exc}", file=sys.stderr)
        return 1
    if not urls:
        errors.append("sitemap 为空或无法解析 <loc>")
    try:
        _, _, llms = fetch(f"{base}/llms.txt?seo_audit={ts}")
        if not llms.startswith("# "):
            warnings.append("llms.txt 缺少 H1 标题")
    except Exception as exc:  # noqa: BLE001
        errors.append(f"llms.txt 不可访问：{exc}")
    try:
        _, _, robots = fetch(f"{base}/robots.txt?seo_audit={ts}")
        if "Sitemap:" not in robots:
            warnings.append("robots.txt 未声明 Sitemap")
        if "GPTBot" not in robots:
            warnings.append("robots.txt 未显式放行 GPTBot（AI 爬虫）")
    except Exception as exc:  # noqa: BLE001
        errors.append(f"robots.txt 不可访问：{exc}")

    # 1.1) 站长验证：先看页面 meta（HTML 标记 / 网址前缀资源），再看 DNS TXT（网域资源）。
    # 维护者当前用的是「网域 jokerhub.cn + DNS TXT」，所以 params.toml 两个 meta 值留空是预期。
    try:
        _, _, home = fetch(f"{base}/?seo_audit={ts}")
    except Exception as exc:  # noqa: BLE001
        home = ""
        warnings.append(f"首页抓取失败，跳过站长验证检查：{exc}")

    host = urllib.parse.urlsplit(base).hostname or ""
    labels = host.split(".")
    # 查主机本身与其各级父域（orzmc.jokerhub.cn → jokerhub.cn），最多两跳，不查到 TLD
    txts: list[str] = []
    for i in range(0, max(0, len(labels) - 1)):
        txts += doh_txt(".".join(labels[i:]))

    if "google-site-verification" in home:
        pass
    elif any("google-site-verification=" in t for t in txts):
        infos.append(
            "GSC 验证：页面无 meta，但 DNS TXT 有 google-site-verification（网域资源）——"
            "params.toml 的 google_site_verification 留空是预期，不是漏配"
        )
    else:
        warnings.append(
            "未检测到 GSC 验证（页面无 google-site-verification、DNS 无 TXT）："
            "去 Search Console 添加资源并按提示验证"
        )

    if "msvalidate.01" in home:
        pass
    elif any("msvalidate" in t.lower() or "bing" in t.lower() for t in txts):
        infos.append("Bing 验证：已通过 DNS 记录完成（页面无 meta 属正常）")
    else:
        infos.append(
            "Bing 验证：页面无 msvalidate.01、DNS 也无 bing 记录；"
            "若在 BWT 用「网域 + 从 GSC 导入」完成验证，这是预期（站点侧无法探测）"
        )

    # 2) 页面
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.jobs)) as ex:
        pages = list(ex.map(lambda u: audit_page(u, ts, args.max_desc), urls))

    for p in pages:
        if p.get("error"):
            errors.append(f"{p['url']}: {p['error']}")
            continue
        if p["status"] != 200:
            errors.append(f"{p['url']}: HTTP {p['status']}")
        if p["canonical"] and p["canonical"].rstrip("/") != strip_query(p["url"]).rstrip("/"):
            errors.append(f"{p['url']}: canonical 指向 {p['canonical']}")
        if p["robots"] and "noindex" in p["robots"]:
            errors.append(f"{p['url']}: noindex")
        if not p["title"]:
            errors.append(f"{p['url']}: 缺 title")
        if not p["desc"]:
            errors.append(f"{p['url']}: 缺 description")
        elif p["desc_len"] < MIN_DESC:
            errors.append(f"{p['url']}: description 过短（{p['desc_len']} 字）")
        elif p["desc_len"] > args.max_desc:
            warnings.append(f"{p['url']}: description 过长（{p['desc_len']} 字）")
        if not p["h1"]:
            errors.append(f"{p['url']}: 缺 H1")

    titles = Counter(p["title"] for p in pages if p.get("title"))
    descs = Counter(p["desc"] for p in pages if p.get("desc"))
    for title, n in titles.items():
        if n > 1:
            errors.append(f"重复 title（{n} 次）：{title}")
    for desc, n in descs.items():
        if n > 1:
            warnings.append(f"重复 description（{n} 次）：{desc[:60]}…")

    for i in infos:
        print(f"[info] {i}", file=sys.stderr)
    for w in warnings:
        print(f"[warn] {w}", file=sys.stderr)
    for e in errors:
        print(f"[error] {e}", file=sys.stderr)
    print(
        f"审计完成：{len(pages)} 个 URL，{len(errors)} 个错误，{len(warnings)} 个警告"
        f"（sitemap {len(urls)} 条）"
    )
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
