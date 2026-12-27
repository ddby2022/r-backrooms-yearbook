# R-The Backrooms 数据年鉴 2022—2026

一个纯静态的数据可视化网站，用 1,498 个页面、21,301 次修订、5,394 条论坛帖子与 339 个附件，回看 **R-The Backrooms 同人创作站** 从 2022 年 10 月 7 日到 2026 年 12 月 18 日的五年。

> 这是基于公开修订记录制作的第三方数据年鉴。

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
| `/method/` | 数据说明一下 |
| `/sitemap.xml`、`/robots.txt` | 站点地图与抓取说明 |

## 技术栈

- [Astro](https://astro.build/) 7 + TypeScript
- Tailwind CSS 4 + 自定义设计系统
- [ECharts](https://echarts.apache.org/) 6（按需模块、SVG 渲染）
- 自托管 Inter / Newsreader / JetBrains Mono 可变字体
- GitHub Actions + GitHub Pages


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
