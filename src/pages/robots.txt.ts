import type { APIRoute } from 'astro';

const base = (import.meta.env.BASE_URL || '/').replace(/^\/+|\/+$/g, '');
const prefix = base ? `/${base}/` : '/';

export const GET: APIRoute = ({ site }) => {
  const origin = site ?? new URL('https://example.github.io');
  const sitemap = new URL(`${prefix}sitemap.xml`.replace(/\/{2,}/g, '/'), origin).toString();
  return new Response(`User-agent: *\nAllow: /\n\nSitemap: ${sitemap}\n`, {
    headers: {
      'Content-Type': 'text/plain; charset=utf-8',
    },
  });
};
