# AGENTS.md

本文件是 **OrzMC 项目的唯一事实来源**（single source of truth），供所有 AI 智能体读取：Claude Code、OpenAI Codex、Gemini CLI、GitHub Copilot、Cursor 及任何支持 AGENTS.md 标准的工具。在不同工具间切换时，项目认知保持一致，配置不漂移。

## 项目简介

OrzMC 私服官网：Hugo 静态站（Ananke 主题），中文 Minecraft 服务器社区站。内容为服务端运维/插件开发/客户端教程文章 + 服务器实时状态组件。部署到 GitHub Pages（自定义域 `https://orzmc.jokerhub.cn`）。

## 常用命令

```bash
./preview          # 本地预览（Hugo server；`./preview -h` 看参数，可用 stop 停服）
./deploy -n        # 生产构建 + dry-run 对比（不上传）
./deploy           # 生产构建 + 发布到 gh-pages 分支（CI push main 时自动执行，一般不需手动跑）
hugo -e production --minify --gc   # 等价生产构建到 public/（deploy 内部调用）
```

没有传统测试与 lint。`scripts/check_content.py` 校验文章结构与 GEO/SEO 护栏（CI 已跑）；
`scripts/emoji_assets.py check` 校验「内容里的 emoji 是否都有本地资产」（CI 已跑，缺了跑 `sync`；切图形源用 `sync --source apple|twemoji`）；
`scripts/seo_audit.py` 审计线上 sitemap 全部 URL（发布后/定期手动跑）；
`scripts/post_deploy_check.py` 是**发布后自检**（`site_deploy.yml` 已接，CI 阻断）——直接把线上产物验一遍，
不健康就让 run red。
`./rsync_publish` 是发布到本地/远程 Nginx 的备用路径，一般不用于线上。

## 架构与关键约定

- **`themes/ananke` 是 git submodule，绝不修改**。所有定制放项目 `layouts/`、`content/`、`static/`、`config/`、`assets/` 下。Ananke 用 `partials.IncludeCached`，项目 `layouts/partials/` 的同名文件优先于主题。
- **Hugo 内置模板覆盖**（项目 `layouts/partials/`）：`opengraph.html`、`twitter_cards.html`、`schema.html`（JSON-LD）、`site-favicon.html`、`head-additions.html`（preconnect/manifest/theme-color/busuanzi 脚本、有 hero 页面的 preload）、`layouts/_default/baseof.html`（仅改 title/meta description：分类/标签页标题用术语名、术语页补「（标签）/（分类）」；升级主题时对比此文件）、`site-header.html`（hero 响应式 `<picture>`，含 `fetchpriority="high"`，档位来自 `func/hero-variants.html`）、`site-footer.html`（页脚，含不蒜子访问统计行 PV+UV）。`head-additions.html` 必须保留 `head-end` hook 调用；`site-header.html` 的 `else` 分支必须保留主题无 featured_image 写法。统计容器默认 `.dn` 隐藏、busuanzi 成功时 inline display 覆盖显示，改动时勿破坏此降级机制（详见记忆）。
- **server-status 组件**：完全 shortcode 驱动（`{{< server-status >}}`，带 refresh/columns/servers/tags/tabs 参数）。单一数据源是 `config/_default/params.toml` 的 `[server_status]`（服务器列表 + info_panels）。地址密文通过 JS 运行时解码的加密替换表生成，构建产物不含明文——新增/修改服务器只改 params.toml，别动 `server-status.js` 里的数据。
  **Tab 模式（多服务器共用一块展示区域）**：`tabs="true"`（或 `[server_status] tabs = true`）且服务器数 > 1 时，JS 在网格上方生成 `role=tablist` 的分段控件（每个 Tab = 状态色点 + 服务器名），下方同一时间只显示选中的卡（其余加 `.is-tab-hidden` 隐藏，**节点保留**，切回时玩家面板/地址明密文状态都还在）。Tab 色点随每次刷新同步（online/sleeping/offline/error/loading）；键盘 ←/→/↑/↓/Home/End 切换并聚焦。选中态存在 `activeKey`，手动刷新重渲染后不丢；`syncTabs()` 必须在 `renderCardInPlace` 两个出口都调用（`old.className = card.className` 会把隐藏类重置掉）。首页现为「国内服 + 开发测试服」两个 Tab（`content/_index.md` 的 `tags="cn,dev" tabs="true"`）；玩家手册仍单服、无 Tab。
  **垂直节奏与紧凑度（2026-11 优化）**：卡内所有区块统一 `gap: 0.5rem`（8px），次级组（地址胶囊之间、社群链接之间、标签 chip 之间）统一 `gap: 0.45rem`（≈7px）；说明文字 `margin: auto 0 0`（吸底且不引入 p 默认 margin——否则「说明→地址区」会多出 ~15px 的不一致间距）。地址胶囊靠 `@container (min-width: 28em)`（按卡片**内容宽**判定）切成单行 `[色点 标签] [地址 | 睁眼 复制]`，每枚省 ~28px；窄卡仍回退两行不挤压地址。**带背景的区块（MOTD 区块 + 地址胶囊）统一高度**：都用 `--ss-row-h: 2.75rem` 的 `min-height`，桌面端实测全部 44px（MOTD 块与胶囊同圆角/同 `--ss-tag-bg` 底/同 1px 边框，无左侧强调条、无「服务器标语」标签——2026-11 按维护者要求去掉）。改间距只改卡片的 `gap` 与次级组的 `gap`，勿再给子元素加 `margin-top/bottom`（会又变成不统一间距）。MOTD 掩码 `MASK` 取 10 个 •，保证 320px 窄卡地址单行不折行。
  每台服务器可配三种客户端地址，卡片上各渲染一枚地址胶囊（掩码 + 眼睛 + 复制），**未配置的客户端不渲染**：Java 版（`host`+`port`，必填；有第二/第三种客户端时标签改为「Java版客户端连接地址」）→ 基岩版（`bedrock_port`/`bedrock_host`，缺省沿用 Java 主机、端口 19132）→ **Web 版（`web_port`/`web_host`，浏览器客户端 Eaglercraft；`web_host` 缺省沿用 Java 主机、也可指向不同的 Web 访问地址如独立子域；`web_port` 缺省 443、443 不可用时走 18443）**。Web 版在 JS 侧拼成 `wss://<主机>:<端口>`（端口与 Java/基岩一致，**一律显式展示、不替 443 省略**；**不带结尾斜杠**，与 Java/基岩的 `主机:端口` 形态对齐），因为 26.3 客户端只接受 TLS 直连；协议/冒号/斜杠不参与加密，只加密主机（模板单点维护替换表）。配置 `web_client_url`（缺省 `https://eaglercraft.com/play?version=26.3`，置空则不显示）时，卡片在 **Web 地址胶囊正下方**（操作区顺序：Java → 基岩 → Web → 在浏览器中玩 → 社群链接；地址隐藏时它就是操作区第一行）渲染整行主操作「在浏览器中玩」（与地址胶囊同高 `--ss-row-h`、Web 端色填充、浏览器窗口图标 Lucide `app-window`(ISC)、新标签打开官方页并带 `joinServer=<本服 wss 地址>&version=<客户端版本>` 直接进服，同时复制地址备用），**一个 `<a>` 内两行布局**：第一行「图标 + 主标题」并排（`.server-status__play-head`，图标与文字同一行），第二行副标题 `.server-status__play-sub`（文案常量 `PLAY_SUB_TEXT`）「点击直接进服 · 同时复制地址备用」（整行居中、不从图标后缩进）——文案必须点明**复制的是 Web 客户端连接地址**，不能只说「复制地址」，否则用户到客户端里不知道该粘什么（点击后副标题短暂变「已复制地址备用」）——新标签打开后本页的反馈用户看不到，所以「会复制地址」的提示必须做进按钮本身（不额外占一行、整体仍是一个可点击区域）。**门控是「该服配了 Web 地址」而不是 `show_address`**：浏览器入口属于「能力开关」，地址隐藏的服也要能点；没适配 Eaglercraft 的服不会出现。按钮配色走 `--ss-play-*` 令牌（亮色：饱和紫底 `#6d28d9` + 白字 / 暗色：浅紫底 `#a78bfa` + 深字），hover 与 active 各用一档令牌（`-bg-hover` / `-bg-active`，都是**提高文字对比度**的方向）而不是 `filter: brightness()`；实测对比度：亮色 7.10 → hover 8.98 → 按下 10.95，暗色 6.71 → 9.90 → 13.16，副标题（0.85 透明）5.54 / 5.32，均 ≥ WCAG AA 4.5。文字色必须用 `html[data-theme] .server-status a.server-status__play` 提权：`html[data-theme="light"] .nested-links a`(#0b00e4) 与 `html[data-theme="dark"] a`(#9bd1ff) 的特异性会压过普通类选择器，曾导致两种主题下按钮文字都被染成链接色、对比度掉到 3.6。hover 效果包在 `@media (hover: hover)` 里，避免触摸设备卡在 hover 态。 **打开方式**：按钮仍带 `target="_blank"` + `rel="noopener noreferrer"`，同时 click 里显式 `window.open(web_client_url,'_blank')` 并 `preventDefault()`（成功才拦默认；被弹窗拦截时退回锚点默认行为），因为部分内置浏览器/WebView 会忽略 `target` 直接在原页加载；修饰键点击（Ctrl/⌘/Shift/中键）不抢，交给浏览器。卡片本体用中性 1px 边框（`--ss-border`），**不再按在线/离线整圈描边**（状态只由徽章/色点表达），`is-*` 类仍保留供内部元素着色。三枚胶囊的明/密文状态各自跨刷新保留（`addrReveals` 的 `java`/`bedrock`/`web`），色点按 `data-tone` 区分：green/blue/violet。服务端侧启用 Web 接入见父仓库 `deploy/docs/eaglercraft-deploy.md`。
  **2026-11-22 更新（官方深链）**：官方站支持 `/play?joinServer=<wss>&version=<ver>&launch=1`（首页服务器目录即此格式；`launch=1` 自动启动、跳过「启动游戏」）。「在浏览器中玩」按钮已改为打开该深链直接进服，同时复制地址备用；逐服可用 `web_version` 覆盖客户端版本。未登录首次启动时官方页可能弹「登录以保存你的进度」，点 × 关闭；按钮用固定窗口名复用同一标签页，同一会话内不反复弹。配置 `web_client_fallback_url`（模板占位符 `{address}`/`{version}`，空=不显示）时，按钮下方渲染次级链接「官方入口不可用？使用备用客户端」，指向自托管兜底客户端；托管/patch 见父仓库 `webmc/docs/self-hosted-client.md`（ARR，勿公开分发/入库）。
- **Emoji 统一渲染（2026-11-22 起）**：全站 emoji 不再交给操作系统字体绘制（Windows 上 `🇨🇳` 会显示成灰底 `CN`、`🩷` 是豆腐块、`⚠`/`⚠️` 单色或彩色大小不一），改为**站点自托管图形**。管线：`assets/emoji/`（按需下载）+ `data/emoji_map.yaml`（字符→资产，`scripts/emoji_assets.py` 生成，**顺序=字符数降序**，保证 ZWJ 序列先于单颗心命中）→ `layouts/partials/func/emoji.html`（先摘出 `<script>/<pre>/<code>` 段再逐条 `strings.Replace`；PNG 源构建期输出 128px webp+png 的 `<picture>`；`<img alt>` 写 HTML 实体避免二次命中）→ `custom.css` 的 `.emoji{1.15em, vertical-align:-0.15em}`（对齐 macOS 观感）。**图形源可切换**：默认 `--source apple`（Apple Color Emoji 160px PNG，取自 `iamcal/emoji-data`，与 macOS 逐字形一致，**图形著作权归 Apple Inc.**，署名/异议处理见 `content/licenses.md`），`--source twemoji` 一键切回 Twemoji SVG（CC-BY 4.0，完全合规）。**内容作者照常直接写 emoji**；用了新的 emoji 时 CI 的 `emoji_assets.py check` 会列出缺失，本地跑 `python3 scripts/emoji_assets.py sync`（按当前源下载 + 重建映射表）。只对**可见输出**接入 `partial "func/emoji"`，**禁止**接进 `og:*`/`twitter:*`/JSON-LD/RSS/`llms.txt`/`<meta name=description>`（纯文本通道，塞 `<img>` 会变字符串垃圾）。`hugo.toml` 的 `title` **保持纯文本**（`"OrzMC"`，不带 emoji）：它进 `<title>`（浏览器标签页）/`og:*`/JSON-LD/RSS/`llms.txt` 这些纯文本通道，emoji 只能由平台字体渲染——`🇨🇳` 在 Windows 上会变成 `CN` 字母，**标签页永远无法跨平台一致**。品牌国旗只在**页面内可见位置**出现：`params.toml` 的 `brand_mark`（默认 `🇨🇳`）由 `site-navigation.html` / `site-footer.html` 经 `partial "func/emoji"` 渲染；页面标题前的装饰（如首页 `❤️‍🔥`）放 frontmatter 的 `hero_mark`，只在 hero 渲染、不进 `<title>`。**不要**为这些标记单独写图片 partial。**server-status 的配置 JSON（`<script type=application/json>`）不能替换**，服务器名另走 `name_html` 字段、由 JS 用 `innerHTML` 渲染（Tab 与卡片标题都是）。`←↑→↓⌘` 等非 emoji 符号保持原字符（`emoji_assets.py` 的 `EXEMPT`）。**不要**在 PNG 分支外访问 `resource.RelPermalink`——那会让 160px 原图也被发布。不覆盖：`<title>`/社交预览/RSS 里的 emoji（平台渲染）、服务器 MOTD（外部实时数据）。详解见 [`docs/emoji-and-icons.md`](docs/emoji-and-icons.md)。
- **正文表格（移动端可读性）**：`layouts/_default/_markup/render-table.html` 渲染钩子把 markdown 表格包成 `.table-wrap > .table-scroll`（内层才是横向滚动视口，外层承载右缘渐隐提示）。列宽策略在 `custom.css` 的 `.article-content table`：`width:max-content` + `min-width:100%` + `max-width:var(--table-max)`（窄屏 800px、`@media (min-width:48em)` 放宽到 100%），且每个单元格 `min-width:7em` / `max-width:32em`——短列有内容地板（不被 auto 布局挤成单字列）、长文本列封顶折行。**列地板是关键**：只给整表设上限时，auto 布局会把宽度让给长列、把 CJK 短列挤成一字一行（min-content 只有 1 字），这正是「不到五字也换行」的根因；必须同时约束每列的上下限才能让每列接近自然宽。单元格必须用 `overflow-wrap:break-word` + `word-break:normal`，**切勿改回 `anywhere` / `word-break:break-word`**（它们会把 min-content 缩到单字符参与列宽计算，正是列被压窄的根因）。`.is-scrollable`/`.at-end` 类与提示遮罩由 `site-scripts.html` 的 JS 按实际溢出切换（纯装饰，JS 禁用时 `overflow-x:auto` 仍可滚动）；调表格宽度/折行只改 `--table-max` 与单元格的 `min-width`/`max-width`。
- **GEO / AI 搜索**：`/llms.txt` 由 `layouts/index.llms.txt` + `[outputFormats.LLMS]` 自动生成（描述取自 frontmatter `description`/`summary`）；`robots.txt` 显式放行主流 AI 爬虫；发布后由 workflow 自动向 IndexNow 提交 sitemap URL（key 文件 `static/<key>.txt`）。站长验证：**已用「网域 jokerhub.cn + DNS TXT」完成**（GSC 与 BWT 均是），因此 `params.toml` 的 `google_site_verification` / `bing_site_verification` **留空是预期**——不要在页面里加 meta（那样多一个不能删的依赖）；`scripts/seo_audit.py` 会用 DoH 查 DNS TXT 并输出 `[info]`。**独立页必须写 `description`**，否则 meta 描述会退化成整页正文。提交/观察步骤见 [`docs/seo-search-engines.md`](docs/seo-search-engines.md)。
- **SEO 层**：og:image 解析链路在 `func/get-og-image.html`（优先级 `images[0]` → `featured_image` → `default_og_image`；命中 `assets/images/` 资源时输出构建期生成的 **≤1280px PNG 档**而非原始母版，避免几 MB 原图被发布上线供社交爬虫抓取）；面包屑数据在 `func/breadcrumbs.html`（与可见面包屑同源）；JSON-LD 的 `dateModified` 由 `enableGitInfo` 从 git 派生，文章 `date` 取自 git 首次提交日期，**不编造日期**。
- **薄内容治理（标签/分类页 noindex）**：`kind = taxonomy`/`term` 的页面是自动生成的列表页（38 条，标题/描述都是模板文案），`layouts/_default/baseof.html` 对它们输出 `noindex, follow`（保留内链权重传递），`layouts/sitemap.xml`（项目级覆盖，过滤这两种 kind）同时把它们从 sitemap 剔除——避免「sitemap 收录 noindex 页」的矛盾信号。改这一策略时**两处必须同时改**；sitemap 因此从 59 条降到 21 条（真实内容页 + 首页/归档）。
- **广告位（Google AdSense，默认关闭）**：唯一开关是 `params.toml` 的 `[ads].enabled`（默认 `false`，关闭时全站**零广告字节**）；渲染入口只有 `layouts/partials/ads/{enabled,head,slot}.html` + `layouts/index.ads.txt`（由 `adsense_client` 派生，自动去掉 `ca-` 前缀），页面模板里不要再另写 AdSense 脚本。已接的位：文章正文下方（`_default/single.html`，仅 `posts`）、首页网格下方（`index.html`）、归档页列表下方（`posts/list.html`）。**禁止**放进 `server-status` 卡片/Tab（`site-scripts.js` 整块重渲染 + `@container` 布局会被破坏）、`/sponsor/`、`/client/`、`/user/`、`/plugin/`、`/privacy/`、`/licenses/`；逐页关闭用 frontmatter `no_ads: true`。固定 `min-height` 占位防 CLS，「广告」标签必须可见（AdSense 政策要求与正文可区分）。**开启前必须先改父仓库 `docs/compliance/privacy.md` 与 `llms.txt` 的「非商业/不投放广告」口径**并跑 `scripts/sync_compliance.py`（隐私政策是单一事实源，`content/privacy.md` 由它生成，禁止手改）。完整步骤/回滚/验收见 [`docs/ads.md`](docs/ads.md)。
- **图片约定（用户明确要求）**：
  - **featured_image 全站统一走 `assets/images/` 构建期管线（零手工）**：源图放 `assets/images/`（页面级 hero 放根目录、文章封面放 `posts/` 子目录），页面/文章 frontmatter 写 `featured_image: "/images/<相对 assets 的路径>"` 即可。`func/hero-variants.html` 在编译期解码源宽、按「标准档位 ≤ 源宽」规则自动生成变体（webp q90 / png 兜底 / 非标准源宽补原生宽最高档），`site-header.html` 渲染 `<picture>`（默认 **fit 等比全宽展示**：全宽图按源图比例显示不裁不拉伸（主体任何视口完整可见，sizes=100vw），**≥60em（导航单行）**：图等比全宽展示不裁不拉伸；导航悬浮图顶（渐变遮罩），标题水平垂直居中悬浮。**<60em（导航折行）**：导航仍悬浮图顶；图改 cover + 左对齐（右侧可裁，素材主体靠左构图），hero 高 clamp(500px,72vh,560px) 兜底（下限 500px 为容纳折行导航+标题区，防 320/360px 短屏标题顶进导航区），标题悬浮图内左下角左对齐（max-width 收窄）——悬浮层与折行导航不重叠。）、`head-additions.html` 在**有 featured_image 的页面**输出同源 `imagesrcset` preload、og/twitter/schema 引用带指纹的发布产物。**hero 标题/描述默认不输出**（`hero_title` 缺省 false：主标题由正文内容区 h1/h2 承担，防同页双标题；逐页 frontmatter 设 `hero_title: true` 可图面叠字——首页已开，开启时正文标题自动降为 h2 防同页双 h1；图面副标题优先取 `hero_description`，缺省用 `description`，便于把 SEO 描述与品牌文案解耦）。页面 frontmatter 可设 `hero_display: "cover"` 回退旧全出血裁切海报模式（标题压图，sizes 分段抬档）。**换图 = 覆盖 assets 下的源文件**，禁止对源图做超采样的 2560/3840 假档；手工预生成变体与 `[featured_image_widths]` 登记已废弃。
  - 现有页面级 hero 源：首页 `minecraft_homepage.png`（3840×1280 宽幅，**唯一源文件**，禁止直接压缩/降质，清晰度优先）、`minecraft_sponsor.png`（1672×300，赞助页）、`minecraft_client.png`（1668×556）、`minecraft_user.png`/`minecraft_plugin.png`（1672×300，client/user/plugin 页各一）——均为 3:1 左右宽幅横幅。文章封面源放 `assets/images/posts/`，建议统一 16:9、宽 ≥1280、PNG/JPG/WebP ≤2MB。
  - **作者模板与尺寸自查（复制即用）**——文章想显示头图时，frontmatter 加 `featured_image` 一行即可：
    ```
    ---
    title: "文章标题"
    summary: "一句话摘要（列表卡片显示）"
    weight: 12          # 数值编号，与文件名 <编号>.<slug> 保持一致
    tags: ["标签A", "标签B"]
    categories: ["客户端"]   # 与分类目录一致：客户端 / 服务端 / 其他
    featured_image: "/images/posts/12.<slug>.png"   # ← 可选；图放 assets/images/posts/，见下
    # date 勿手填：文章日期取自 git 首次提交日期
    ---
    ```
    尺寸自查（放图前过一遍，5 秒）：
    - [ ] 文件放在 **`assets/images/posts/`**（不是 static/，也不用自己生成任何变体）
    - [ ] 宽度 **≥1280px**（社交分享图需 ≥1200；建议 1600–1920，最高 3840 已足够）
    - [ ] 比例 **16:9 左右**；构图主体居中——顶部约 1/4 会被导航栏与标题暗层遮挡、超宽/过窄的边缘会被 cover 裁掉
    - [ ] PNG/JPG/WebP、**≤2MB**、sRGB
    - [ ] frontmatter 路径与文件名**完全一致**（`/images/posts/` + 文件名，含扩展名）
    - [ ] `./preview` 目测头图；换图 = 覆盖同名文件后重新构建（产物带指纹，URL 自动更新）
    > 忘记放文件或路径写错不会构建失败：页面自动回退纯黑 header，检查 frontmatter 拼写与文件是否存在即可。
  - **cover 模式的 `sizes` 分段抬档（仅 `hero_display: "cover"` 时生效；fit 默认恒为 `100vw`，勿改回 cover 段位）**：手机 hero 是竖容器，`object-fit: cover` 按高填满导致图被横向放大 ~2.7x，`sizes=100vw` 的朴素选档会欠采样发糊（实测 390×3 需 ~3159px、1280 档欠采样 2.47x）。故 `sizes="(min-width:60em) 100vw, (min-width:48em) 120vw, 180vw"`：手机(<48em)用 180vw 按 DPR 抬档（DPR2→1920w、DPR3→2560w），平板(48-60em)120vw 防过载，桌面(≥60em)1:1 保持 100vw。**2560 档**同时兜住 DPR1.25–1.5 笔记本与 2K 屏（缺它这些屏会直跳 3840w 白掏流量，2K 屏 3840→2560 流量减半且无损）。png 1280 档是 `<picture>` 不支持的旧浏览器 `<img>` 兜底（构建期生成）。3840 档是 Retina 桌面 2x 兜底。质量目标等同 q90+lanczos（PSNR 38.8→43.7dB 水平），**勿降回低质量**。
  - favicon 必须保持原 `static/images/favicon.png`，不要用自绘 SVG 替代；
  - 分享图 `static/images/og-default.png` 是 hero 图 1200×630 中心裁剪版（`ffmpeg -vf "scale=1200:630:force_original_aspect_ratio=increase,crop=1200:630"`），不加载 hero 全分辨率原图；首页/赞助页 frontmatter 的 `images` 指向它（og 优先 `images[0]`）。
- **Hugo 函数风格**：项目用新命名空间函数（`compare.Default`、`collections.Slice/Append`、`partials.Include`、`fmt.Printf`、`safe.HTMLAttr`），新代码保持一致，不用旧风格。注意：本 Hugo 版本 `strings.TrimPrefix`/`strings.TrimSuffix` 参数序是 **（prefix/suffix, s）**——去前导斜杠写 `strings.TrimPrefix "/" $s`，写反会得到空/根路径（如 `resources.Get` 命中 assets 根目录）。
- **部署**：push main → GitHub Actions `site_deploy.yml` → `./deploy` 构建并发布 gh-pages → **`scripts/post_deploy_check.py` 发布后自检**（CI 阻断）。GitHub Pages CDN 有 `max-age=600` 缓存，部署后需等 CDN 刷新或用 raw.githubusercontent.com 的 gh-pages 分支确认产物。
  **为什么要自检**：部署窗口正是 GSC/BWT 最容易抓到坏内容的时候（2026-12-01 GSC 判 `/sitemap.xml`「无法读取」，就是抓取撞上了我们换 sitemap 模板的那次部署，错误状态挂了一整天）。自检项：`/sitemap.xml` 200 + 合法 XML + 条目 ≥1 + 全站内 + 不含标签/分类薄页、`robots.txt` 声明 sitemap、`llms.txt` 结构、首页 title/description/canonical、**广告位开关一致性**（`[ads].enabled=false` 时首页/文章页零 `adsbygoogle` 且 `/ads.txt` 404；启用时必须有加载器与合法 ads.txt）、标签页 `noindex`。脚本内部按 `--wait` 重试（默认 240s）以等 CDN 生效。

## 工具坑

- ** markdown 正文里不能用 `{{/* … */}}` 写注释**：那是模板注释语法，只在模板文件（`layouts/`）生效；写在 `content/*.md` 里会被当成普通文字**直接渲染到页面上**（2026-11 踩过：首页 Tab 上方多出一行注释原文）。正文需要注释时用 HTML 注释 `<!-- -->`（本仓未开 `markup.goldmark.renderer.unsafe`，原始 HTML 会被 Hugo 丢掉，不影响显示），或者干脆不写。
- `sips` 重编码 PNG 会膨胀；图片缩放/裁剪用 `ffmpeg`。`rsvg-convert` 可渲染中文 SVG→PNG。
- **本机 ffmpeg（8.x）编译时未含 `libwebp` 编码器**，且 `brew install webp` 可能网络超时。hero 变体已由 Hugo 构建期自动生成（不需要手工 webp）；一次性转换（分享图 1200×630 裁剪、正文图压 webp/缩图）可用 ffmpeg（缩放/裁剪）或系统 python3 + Pillow（webp：`Image.LANCZOS` + `WEBP quality=90`）。
- `hugo --minify` 会剥 HTML 属性引号（`type="application/ld+json"` → `type=application/ld+json`）、CSS 属性引号与缩进，但**含空格/括号等需转义的属性值会保留引号**（含空格值不会剥引号）。另注意：Hugo 对 `link[imagesrcset]` 等动作输出做 URL 上下文转义会把空格变 `%20`——head-additions 首页 preload 已用 `printf`+`safe.HTML` 规避；grep 验证 picture/preload/fetchpriority 等产物时用宽松 pattern（如 `grep -oE 'fetchpriority=[a-z]+'`、`grep -oE 'minecraft_homepage_[a-z0-9]+\.(webp|png)'`，构建期产物文件名为 `stem_hu_<hash>.webp` 带指纹）。
- 正文容器被 Ananke 包 `.nested-links`，Tachyons `.nested-links a{color:#357edd}` 特异性(0,1,1)会压过自定义 CSS 里的裸 `a`/`.sponsor-cta__btn`——想改正文链接/按钮颜色必须用 `html[data-theme="light"] .nested-links a…` 同容器提权（暗色靠 `html[data-theme="dark"] a`(0,1,2) 已覆盖）。
- TOML 带连字符的键（如 `site.Params.ananke.social.x-twitter`）必须用 `(index ... "x-twitter")` 访问，点号解析会失败。
- 本机 `cp` 被 alias 成交互模式，覆盖文件用 `command cp -f`。
- 移动端/响应式布局验证依赖容器查询，改动布局后需检查 `custom.css` 中 `@container` 规则与暗色模式覆盖。

## 内容更新与 GEO/SEO 护栏

- `scripts/check_content.py`（CI 阻断）：文章 weight/图片资源、title、独立页 `description`（20–160 字）、
  文章 `summary`/`description`、重复 title；顶层页未进主导航时警告。
- 发布自动生成：`sitemap.xml`、`llms.txt`（主要页面按 `menu.main` 自动收录，文章自动列出）、
  robots、canonical/OG/JSON-LD、IndexNow 提交。
- 新增独立页：写 `description` + 加进 `menu.main`；新增产品/下载页还要在
  `layouts/partials/schema.html` 的 `SoftwareApplication` 分支登记（client/plugin 为示例）。
- 改 URL：优先不改；必须改用 `aliases` 生成跳转页，并更新内链。
- 新增第三方脚本/分析：改父仓库 `docs/compliance/privacy.md` → `python3 scripts/sync_compliance.py` → 发布。
- 发布后/每周：`python3 scripts/seo_audit.py` 审计线上全量；发布后自检 `python3 scripts/post_deploy_check.py`
  （CI 已接，本地可用 `--base-url http://127.0.0.1:1313` 指向 `./preview`）；GSC/Bing 与 AI 引用观察见
  [`docs/seo-search-engines.md`](docs/seo-search-engines.md)。

## 内容结构

- 文章在 `content/posts/<分类>/<编号>.<slug>.md`，13 篇，frontmatter 含 `tags`/`categories`/`date`/`weight`（可选加 `featured_image` 显示文章头图，源图放 `assets/images/posts/`，见图片约定）。`content/posts/_index.md` 是归档页 frontmatter（不是文章）。
- 独立页：`content/_index.md`（主页，含 server-status）、`content/sponsor.md`、`content/user.md`、`content/client.md`、`content/plugin.md`。
- 主页文章列表在 `layouts/index.html`（双列网格 `posts-grid-home`），归档页在 `layouts/posts/list.html`。
