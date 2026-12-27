import type { APIRoute } from 'astro';
import pagesIndex from '../data/pages-index.json';

const routes = ['', 'timeline/', 'content/', 'community/', 'forum/', 'media/', 'pages/', 'method/'];
const base = (import.meta.env.BASE_URL || '/').replace(/^\/+|\/+$/g, '');
const prefix = base ? `/${base}/` : '/';

function absolute(path: string, site: URL): string {
  return new URL(`${prefix}${path}`.replace(/\/{2,}/g, '/'), site).toString();
}

export const GET: APIRoute = ({ site }) => {
  const origin = site ?? new URL('https://example.github.io');
  const page = pagesIndex.pages;

  const urls: string[] = routes.map(
    (route) => `  <url><loc>${absolute(route, origin)}</loc></url>`,
  );

  for (const item of page) {
    const lastmod = new Date(item.updated * 1000).toISOString().slice(0, 10);
    urls.push(
      `  <url><loc>${absolute(`pages/${item.page_id}/`, origin)}</loc><lastmod>${lastmod}</lastmod></url>`,
    );
  }

  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${urls.join('\n')}
</urlset>
`;

  return new Response(xml, {
    headers: {
      'Content-Type': 'application/xml; charset=utf-8',
    },
  });
};
