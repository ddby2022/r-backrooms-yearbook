# R-The Backrooms 数据年鉴 2022—2026

一个纯静态的数据可视化网站，用 1,498 个页面、21,301 次修订、5,394 条论坛帖子与 339 个附件，回看 **R-The Backrooms 同人创作站** 从 2022 年 10 月 7 日到 2026 年 12 月 18 日的五年。

> 这是基于公开修订记录制作的第三方数据年鉴，不是 Wikidot 官方产品，也不是站点的完整内容镜像。

![R-The Backrooms 数据年鉴首页](docs/preview.png)

## 页面

| 路由 | 内容 |
|---|---|
| `/` | 数据年鉴首页、年度切片、累计成长曲线与章节入口 |
| `/timeline/` | 51 个月度切片、4 组趋势图、13 个数据里程碑与 5 个年度章节 |
| `/content/` | 命名空间、标签、篇幅、评分、跨站依赖与编辑标记 |
| `/community/` | 编辑者、编辑时段热力图、作者队列、投票与评分分布 |
| `/forum/` | 论坛分类、月度讨论、回复层级、热门主题与发帖者 |
| `/media/` | 附件类型、上传年份、最大文件、重复文件与页面分布 |
| `/pages/` | 1,498 个页面的客户端搜索、筛选、排序与分页索引 |
| `/pages/:page_id/` | 每个页面的静态统计详情页（不复制全文） |
| `/method/` | 数据来源、口径、覆盖范围、已知缺口与隐私说明 |
| `/sitemap.xml`、`/robots.txt` | 站点地图与抓取说明 |

## 技术栈

- [Astro](https://astro.build/) 7 + TypeScript
- Tailwind CSS 4 + 自定义设计系统
- [ECharts](https://echarts.apache.org/) 6（按需模块、SVG 渲染）
- 自托管 Inter / Newsreader / JetBrains Mono 可变字体，不依赖 Google Fonts
- GitHub Actions + GitHub Pages

所有图表都提供可展开的数据表；筛选与搜索在浏览器内完成，没有后端服务。

## 数据快照

- **数据截至**：2026 年 12 月 18 日 22:55（北京时间）
- **最早可追溯修订**：2022 年 10 月 7 日 10:33（北京时间）
- **站点**：`r-backrooms-wiki-cn.wikidot.com`（站点 ID `4862068`）
- **页面**：1,498 个，21,301 个修订
- **论坛**：1,603 个主题、5,394 个帖子
- **附件**：339 个，443,089,321 字节
- **用户资料**：758 份；元数据中出现 815 个活动用户 ID

完整结论见 [`docs/backup-analysis.md`](docs/backup-analysis.md)。

## 质量检查

交付前完成了以下检查：

- `pnpm build` 通过（1,498 个页面详情 + 8 个章节/工具页 + 404、sitemap、robots）。
- 全站内部 `href`/`src` 逐一检查，53,071 个本地引用无缺失。
- 使用 Axe 对 10 个代表性视图做 WCAG 2 A/AA 检查，结果为 0 项违规。
- ECharts 运行库按视口懒加载；首页首屏不会下载图表库。
- 在 390px 手机宽度下逐页检查，无横向溢出；导航、搜索、筛选、分页和图表数据表切换正常。
- 使用 `BASE_PATH=/r-backrooms-yearbook/` 做过一次子路径构建验证，canonical、favicon、数据请求、sitemap 与页面链接均带上 base path。

### 已知缺口

- `phenomenon-r-35` 在备份中没有页面元数据、sitemap 条目或内容归档；线上页面仍存在。
- 57 个活动用户 ID 没有找到用户资料。
- “单页讨论”分类的计数与备份中可枚举的线程数不一致（2,145 vs 1,204 个主题）。
- 论坛只保存渲染后的 HTML，不保存原始论坛 Wiki 源码。
- 附件只保存当前版本，且包含 13 组内容完全相同的重复文件。
- 3,030 次 `[[include]]` 指向 46 个其他 Wikidot 站点；这些外部依赖不在这份数据中。
- 页面 `version` 字段统一为 18，是 wikit 的元数据模式版本，不是页面修订号。

## 本地开发

要求：

- Node.js 24+
- pnpm 11+
- Python 3.12+（仅在重新生成数据时需要）
- 原始 Wikidot 备份目录（原始备份不进入这个仓库）

```bash
pnpm install
pnpm dev
```

生产构建：

```bash
pnpm build
pnpm preview
```

### 重新生成数据

派生数据已经提交在 `src/data/` 与 `public/data/` 中，正常构建不需要原始备份。如果要从备份重新生成：

```bash
python -m pip install -r requirements.txt
python scripts/build_data.py /path/to/wikidot-backup
```

脚本会：

1. 解包页面修订（`pages/*.7z`）到一个临时 `_build` 目录；
2. 逐页校验修订号与文本；
3. 计算时间线、年度切片、社区、论坛、附件与质量指标；
4. 写入 `src/data/yearbook.json`、`src/data/pages-index.json`、`src/data/pages-detail.json`、`src/data/people.json`，以及公开下载文件 `public/data/*.json`。

不使用原始备份时应保持现有 JSON 不变，直接构建即可。

## 部署到 GitHub Pages

1. 创建一个 GitHub 仓库，把本目录（`data-yearbook/`）作为仓库根目录推送。不要推送原始备份目录。

   ```bash
   git init -b main
   git add .
   git commit -m "Build R-The Backrooms data yearbook"
   git remote add origin https://github.com/<your-name>/<repo>.git
   git push -u origin main
   ```

2. 进入仓库 **Settings → Pages**，把 **Build and deployment → Source** 设为 **GitHub Actions**。
3. 把默认分支设为 `main`，或修改 `.github/workflows/deploy.yml` 中的触发分支。
4. 推送后，Actions 会执行 `pnpm install`、构建静态站点、上传 artifact 并部署。
5. 项目页面会自动使用 `/仓库名/` 作为 base path；用户页或自定义域名通常使用根路径。

工作流会通过 `actions/configure-pages` 自动传入：

- `SITE_URL`：用于 canonical、sitemap 和 Open Graph 的站点源地址
- `BASE_PATH`：用于 Astro 的 base 路径

本地构建时默认：

```text
SITE_URL=https://example.github.io
BASE_PATH=/
```

需要手动指定时：

```bash
BASE_PATH=/r-backrooms-yearbook/ SITE_URL=https://username.github.io pnpm build
```

Powershell：

```powershell
$env:BASE_PATH = "/r-backrooms-yearbook/"
$env:SITE_URL = "https://username.github.io"
pnpm build
```

如果使用自定义域名，需要在 `public/` 中添加 `CNAME`，并确保 DNS 指向 GitHub Pages。

## 目录结构

```text
.
├── .github/workflows/deploy.yml
├── public/
│   ├── data/                    # 可下载的公开 JSON
│   ├── favicon.svg
│   ├── og.png
│   └── .nojekyll
├── scripts/
│   ├── build_data.py            # 从 Wikidot 备份生成聚合数据
│   └── make_og.py               # 生成 Open Graph 图（需要 Windows 字体）
├── src/
│   ├── components/              # Chart、PageHero、导航、页脚等
│   ├── data/                    # 构建时读取的数据
│   ├── layouts/BaseLayout.astro
│   ├── lib/                     # URL 与图表配置辅助
│   ├── pages/                   # 各章节与页面详情路由
│   ├── scripts/                 # 图表、导航与页面档案交互
│   └── styles/global.css
├── astro.config.mjs
├── package.json
└── pnpm-lock.yaml
```

## 隐私与内容边界

- 不包含 `http_cookies.json`、Cookie、邮箱或登录凭据。
- 不包含真实姓名、生日、地区、网站、性别等用户资料字段。
- 页面档案只使用 Wikidot 公开用户名和公开统计。
- 不发布文章全文；页面详情只展示统计与修订元数据。
- 不发布附件原文件，只展示聚合指标与文件元数据。
- 原始备份始终保留在站点仓库之外。

## 致谢与说明

- 归档格式来自 [kakushi-w/wikit](https://github.com/kakushi-w/wikit)，可在其 README 中看到与该仓库一致的目录布局、字段和用户分桶规则。
- 原始页面、帖子、附件与用户资料的版权属于原站点及其贡献者。本仓库只对公开元数据做聚合、统计和再组织。
- 如果后续要更新到新的快照，需要重新运行数据管线并覆盖派生 JSON；页面中的“数据截至”日期应与新快照同步更新。
