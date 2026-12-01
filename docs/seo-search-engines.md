# 搜索引擎 / AI 搜索提交与观察

> 状态：生效中 · 最后更新：2026-11-26

## 当前状态（2026-12-01 实测）

- 线上 sitemap 21 条 URL（13 篇文章 + 8 个独立页 + 首页/归档），`scripts/seo_audit.py` 全量：**0 错误 0 警告**。
- **站长验证已做，走的是「网域 + DNS TXT」**：GSC 与 BWT 都以网域 `jokerhub.cn` 添加，
  DNS 里已有两条 `google-site-verification=` TXT（覆盖全部子域，含 `orzmc.jokerhub.cn`）。
  → `params.toml` 的 `google_site_verification` / `bing_site_verification` **保持空值是预期**，
  不要为了“填上”去改用「网址前缀 + HTML 标记」（那样会多一个必须长期保留的 meta）。
- `seo_audit.py` 已能自动识别：页面无 meta 时会用 DoH（`dns.google` / `cloudflare-dns.com`）
  查 `主机 + 父域` 的 TXT；查到 `google-site-verification=` 就输出 `[info]` 而不是 warn。
  BWT 若用「网域 + 从 GSC 导入」验证，站点侧无法探测，脚本只给 info。
- **待维护者操作**：在 GSC（网域 `jokerhub.cn` 资源）与 BWT 里**提交 sitemap**：
  `https://orzmc.jokerhub.cn/sitemap.xml`（网域资源自动包含所有子域，但每个子域的 sitemap
  要分别提交）；提交后一周内看「网页收录」与「国家/地区」分布。

## 已自动化（无需账号）

- **sitemap.xml**：`/sitemap.xml` 由 Hugo 生成，含全部页面与 `lastmod`。
- **robots.txt**：显式放行主流 AI 爬虫（GPTBot / OAI-SearchBot / ClaudeBot / PerplexityBot / Google-Extended 等）。
- **llms.txt**：`/llms.txt` 由 `layouts/index.llms.txt` 自动生成，列出站点摘要、主要页面、文章与项目入口。
- **IndexNow**：`main` 每次发布后，`site_deploy.yml` 会把 sitemap 里的全部 URL 提交到
  `https://api.indexnow.org/indexnow`（Bing / Yandex / Seznam / Naver 共享），失败不影响发布。
  验证文件是 `static/<key>.txt`（文件名即 key），不要删除或改名。
- **结构化数据**：WebSite / Organization / WebPage / SoftwareApplication / Article / BreadcrumbList。
- **发布后自检（CI 阻断）**：`scripts/post_deploy_check.py` 在 `site_deploy.yml` 的 `./deploy` 之后跑，
  直接验线上产物：sitemap 200 + 合法 XML + 条目 ≥1 + 全站内 + 不含标签/分类薄页、robots 声明 sitemap、
  llms.txt 结构、首页 title/description/canonical、广告位开关一致性、标签页 noindex。
  背景：2026-12-01 GSC 判 `/sitemap.xml`「无法读取」，回查是抓取撞上部署窗口（同一次换了 sitemap 模板），
  之后才在 workflow 里补上这道自检——以后这类问题会当场 red，而不是等搜索引擎隔天报错。
- **站长验证 meta**：`params.toml` 预留 `google_site_verification` / `bing_site_verification`，
  填入后自动输出 `google-site-verification` / `msvalidate.01`。

## 需要维护者账号（一次性）

### Google Search Console

1. 打开 <https://search.google.com/search-console>，添加资源（推荐「网域」，需 DNS 权限；或「网址前缀」）。
2. 验证：DNS TXT（推荐）或 HTML 标记——把 HTML 标记里的 `content` 值填入
   `config/_default/params.toml` 的 `google_site_verification`，push `main` 发布后再点验证。
3. 提交 Sitemap：`https://orzmc.jokerhub.cn/sitemap.xml`。
4. 对 `/client/`、`/plugin/`、`/user/` 等关键页用「网址检查 → 请求编入索引」。

### Bing Webmaster Tools

1. 打开 <https://www.bing.com/webmasters>，添加站点（支持从 GSC 导入）。
2. 验证：DNS 或 HTML meta——把值填入 `bing_site_verification`，发布后验证。
3. 提交 Sitemap；「IndexNow」页可查看自动提交记录。
4. 可在「URL 提交」里补交重点页面（IndexNow 已覆盖全量 sitemap）。

## 观察 AI 引用

- **Bing Webmaster**：查看「AI Performance」报告（Copilot / Bing AI 的引用与展示）。
- **GSC**：看品牌词（OrzMC、OrzMC 启动器、OrzMC 插件）的展示/点击与落地页；
  AI Overviews 的引用不单独区分，只能从查询与页面趋势间接观察。
- **手工抽查（建议每月）**：在 ChatGPT / Perplexity / Copilot 提问
  「OrzMC 启动器怎么用」「OrzMC 插件是什么」，记录是否引用官网、引用了哪个页面。
- 本站无服务端访问日志，统计只有不蒜子的聚合 PV/UV，**无法按 referrer 归因 AI 流量**。
  若需要精确归因，需引入隐私友好的分析服务并同步更新隐私政策。

## 薄内容治理（2026-11-26）

- 标签 / 分类页（`kind = taxonomy` / `term`，共 38 条）是自动生成的列表页，标题与描述都是模板文案，
  没有独立检索价值：`layouts/_default/baseof.html` 对它们输出 `<meta name="robots" content="noindex, follow">`
  （保留内链权重传递），`layouts/sitemap.xml` 同时把它们从 sitemap 剔除，避免「sitemap 收了 noindex 页」的矛盾信号。
- 因此 sitemap 从 59 条降到 21 条。新增页面/文章不受影响（它们仍是 index, follow）。
- 需要恢复某类页面的收录时：改 `baseof.html` 的 `$taxonomy` 判定 + `layouts/sitemap.xml` 的过滤条件，两处必须同时改。

## 注意

- `llms.txt` 只是给 AI 爬虫的摘要声明，是否收录/引用由各家决定，不保证生效。
- 更新验证码或 SEO 参数后必须重新发布（push `main`）。
- 引入广告（AdSense）后须同步更新隐私政策口径，见 [`ads.md`](ads.md)。

## 日常更新护栏（减少遗忘）

- **CI 阻断**（`scripts/check_content.py`）：标题/描述/图片资源/重复标题；独立页描述必须 20–160 字。
- **自动生成**：sitemap、llms.txt（主要页面按 `menu.main` 自动收录）、robots、JSON-LD、IndexNow。
- **新增独立页**：写 `description` + 加进 `menu.main`；产品页还要在 `schema.html` 登记 `SoftwareApplication`。
- **改 URL**：用 `aliases`，避免旧链接 404。
- **第三方脚本/分析**：先改 `docs/compliance/privacy.md` 再跑同步器。
- **定期审计**：`python3 scripts/seo_audit.py`（线上全量）；GitHub Actions `SEO / GEO Audit` 每周一自动跑。
