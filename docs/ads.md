# 广告位（Google AdSense）

> 状态：**骨架已就绪，默认关闭**（`params.toml` → `[ads].enabled = false`）· 最后更新：2026-11-26
>
> 本文只讲「怎么开、放哪里、不能违反什么」。**是否要做商业化是产品决策**，
> 站点当前对外口径是「开源、非商业、不投放广告」（见父仓库 `docs/compliance/privacy.md`），
> 开启广告前必须先改口径（见 §5），否则站内自相矛盾。

---

## 1. 为什么默认关闭

- 广告会引入第三方脚本与 Cookie，与本仓库「零追踪、纯静态」的现状相反；
- 中国大陆受众访问 `pagead2.googlesyndication.com` 不稳定，可能出现大面积空位与首屏变慢；
- 收益要先用数据判断：**先做 GSC 验证拿到国家分布**，再看 AdSense 是否划算
  （海外占比低时，通常不如 `/sponsor/` + 爱发电 / GitHub Sponsors）。

关闭状态下全站输出**零广告字节**：无脚本、无 `adsbygoogle`、不生成 `/ads.txt`（404）。

---

## 2. 单一开关与配置

全部在 `config/_default/params.toml` 的 `[ads]`：

| 键 | 说明 |
|---|---|
| `enabled` | 总开关。`false` 时 `ads/enabled.html` 返回 false，head 脚本与所有广告位都不渲染 |
| `adsense_client` | 发布商 ID `ca-pub-…`。空 = 不加载脚本；也不生成 `/ads.txt` |
| `slot_article` | 文章正文下方广告单元 ID（AdSense「展示广告」单元，纯数字） |
| `slot_list` | 首页 / 归档页列表下方广告单元 ID |
| `label` | 广告位标识文案（默认「广告」）。AdSense 政策要求广告与正文可区分 |
| `min_height` | 固定占位高度（默认 `17.5rem`），避免广告懒加载造成 CLS |

渲染入口只有三个文件，改行为改这里，不要在页面模板里另写脚本：

- `layouts/partials/ads/enabled.html` —— 唯一判定入口（总开关 + 页面类型 + `no_ads` 逃生阀）
- `layouts/partials/ads/head.html` —— AdSense 加载器（`head-additions.html` 调用）
- `layouts/partials/ads/slot.html` —— 单个广告位（`<ins class="adsbygoogle">` + push）
- `layouts/index.ads.txt` —— `/ads.txt`（由 `adsense_client` 派生，自动去掉 `ca-` 前缀）

---

## 3. 广告位放在哪 / 不放哪

| 位置 | 是否放 | 模板 |
|---|---|---|
| 文章正文下方（`posts` 目录） | ✅ | `layouts/_default/single.html` |
| 首页文章网格下方 | ✅ | `layouts/index.html` |
| 归档页 `/posts/` 列表下方 | ✅ | `layouts/posts/list.html` |
| 标签 / 分类页 | ❌ 同时是 `noindex, follow`（薄内容） | `baseof.html` |
| `/sponsor/`、`/client/`、`/user/`、`/plugin/` | ❌ 产品/转化页，与 CTA 抢注意力 | — |
| `/privacy/`、`/licenses/` | ❌ AdSense 政策不鼓励；隐私页本身要说明广告 | — |
| `server-status` 卡片 / Tab 面板内 | 🚫 **绝对不要** | `site-scripts.js` 会整块重渲染卡片，`@container` 布局会被破坏 |

单页页数上限：一篇正文一个广告位即可；不要为了多赚在首屏、hero 上方或正文中插多个单元
（会拉低 CWV 与 AdSense 的「广告与内容比例」评分）。

需要临时逐页关闭时，在 frontmatter 写 `no_ads: true`。

---

## 4. 开启步骤（拿到 AdSense 账号之后）

1. `params.toml`：`enabled = true`、填 `adsense_client` 与两个 slot id。
2. 本地验收：
   ```bash
   ./preview                                  # 目测亮/暗 × 手机/桌面 × 首页/文章/归档
   hugo -e production --minify --gc -d /tmp/ads-check
   grep -c adsbygoogle /tmp/ads-check/index.html          # 期望 ≥1
   cat /tmp/ads-check/ads.txt                             # 期望 google.com, pub-…, DIRECT, f08c47fec0942fa0
   ```
3. 上线后确认线上产物：`curl -s https://orzmc.jokerhub.cn/ads.txt`（200 且内容正确）、
   页面 HTML 里 `adsbygoogle.js?client=ca-pub-…` 存在。
4. AdSense 后台：站点已添加 → 等待审核通过 → 广告单元生效（未通过前 `<ins>` 只会留空占位）。

---

## 5. 合规联动（必须同一个 PR 做完，否则就是「说一套做一套」）

单一事实源在**父仓库**，不要在 site 里手写：

1. `docs/compliance/privacy.md`
   - §2「我们不会做的事」里删掉「不投放广告」；
   - §4「官方网站」新增「广告（Google AdSense）」：说明会加载 Google 广告脚本、
     可能写入 DoubleClick Cookie、个性化/非个性化广告的区别、
     退订入口 <https://adssettings.google.com>、以及同意管理（CMP）说明。
2. `python3 scripts/sync_compliance.py`（父仓库根目录）→ 重生成 `site/content/privacy.md`
   与页脚标记块；`--check` 必须通过（CI 会校验漂移）。
3. `site/layouts/index.llms.txt` 的「非商业」措辞：改成
   「开源社区，官网展示少量广告以覆盖服务器与域名成本」之类，别让 AI 摘要继续宣称无广告。
4. `site/AGENTS.md` 的第三方面板（`docs/seo-search-engines.md` 里「本站……不投放广告」的表述）同步改。

### 同意管理（CMP）

- EEA / UK / 瑞士流量：AdSense **要求**使用 Google 认证 CMP（后台「隐私与消息」开 GDPR 消息，零代码）。
- 其他地区：建议至少一个轻量 Cookie 提示；若不加，必须在隐私政策里说明第三方 Cookie 用途。

### 托管条款

GitHub Pages 条款不允许把 Pages 当作「主要面向商业交易/商业产品」的主站长期使用。
广告作为「覆盖成本」实际执行宽松，但若广告成为主要目的，考虑迁 Cloudflare Pages
（免费、支持商业用途、可自定义响应头做 CSP / 缓存策略）。

---

## 6. 发布后自检里的广告位断言

`scripts/post_deploy_check.py`（`site_deploy.yml` 已接）会断言开关与产物一致：

- `[ads].enabled=false` → 首页与文章页**零** `adsbygoogle`，且 `/ads.txt` 为 404；
- `enabled=true` → 首页必须有 AdSense 加载器，`/ads.txt` 必须是 `google.com, pub-…` 记录。

所以「改了 params 忘了发布」或「发布的产物里混进了旧配置」都会在 CI 当场报出来。

## 7. 回滚

`[ads].enabled = false` 一行 + push 即完全回滚（脚本、广告位、`/ads.txt` 内容同时消失）。
紧急情况下也可在 AdSense 后台暂停投放，前端不必改动。

---

## 8. 验收清单

- [ ] `python3 scripts/check_content.py` 通过
- [ ] `hugo -e production --minify --gc` 无警告
- [ ] `enabled=false` 时全站 `grep -r adsbygoogle public/` 无结果
- [ ] `enabled=true` 时文章页 1 个 `data-ad-position=article`、首页 1 个 `=list`
- [ ] 标签页、`/sponsor/`、`/privacy/` 无广告位
- [ ] `/ads.txt` 200 且为 `google.com, pub-…, DIRECT, f08c47fec0942fa0`
- [ ] 亮/暗 × 手机/桌面 目测：广告位有「广告」标识、不压缩正文宽度、无布局跳动
- [ ] 隐私政策已重生成（`sync_compliance.py --check` 通过），llms.txt 措辞已改
