export const SITE = {
  name: 'R-The Backrooms 同人创作站',
  shortName: 'R-The Backrooms',
  title: 'R-The Backrooms 同人创作站 · 数据年鉴 2022—2026',
  description:
    '用数据回看 R-The Backrooms 同人创作站从 2022 年 10 月到 2026 年 12 月的五年：1,498 个页面、21,301 次修订、609 位创作者和 5,394 条论坛帖子。',
  year: '2026',
  snapshot: '2026.12.18',
  start: '2022.10.07',
  siteUrl: 'https://r-backrooms-wiki-cn.wikidot.com',
};

export const NAV_ITEMS = [
  { label: '总览', short: 'Overview', href: '/', section: '00' },
  { label: '站点年轮', short: 'Timeline', href: '/timeline/', section: '01' },
  { label: '内容图谱', short: 'Content', href: '/content/', section: '02' },
  { label: '社区', short: 'Community', href: '/community/', section: '03' },
  { label: '论坛', short: 'Forum', href: '/forum/', section: '04' },
  { label: '附件', short: 'Media', href: '/media/', section: '05' },
  { label: '页面档案', short: 'Archive', href: '/pages/', section: '06' },
  { label: '数据说明', short: 'Method', href: '/method/', section: '07' },
];

const base = import.meta.env.BASE_URL.endsWith('/')
  ? import.meta.env.BASE_URL
  : `${import.meta.env.BASE_URL}/`;

export function url(path = '/'): string {
  if (!path) return base;
  if (path.startsWith('http://') || path.startsWith('https://') || path.startsWith('mailto:')) {
    return path;
  }
  const cleanBase = base.replace(/\/$/, '');
  const cleanPath = path.startsWith('/') ? path : `/${path}`;
  return `${cleanBase}${cleanPath}` || '/';
}

export function assetUrl(path: string): string {
  return url(path);
}

export function formatNumber(value: number): string {
  return new Intl.NumberFormat('zh-CN').format(Math.round(value));
}

export function compactNumber(value: number, digits = 1): string {
  if (value >= 100_000_000) return `${(value / 100_000_000).toFixed(digits)} 亿`;
  if (value >= 10_000) return `${(value / 10_000).toFixed(digits)} 万`;
  return formatNumber(value);
}

export function padding(value: number, size = 2): string {
  return String(value).padStart(size, '0');
}

export function formatTimestamp(timestamp: number, withTime = false): string {
  const date = new Date(timestamp * 1000);
  const parts: Intl.DateTimeFormatOptions = {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  };
  if (withTime) {
    parts.hour = '2-digit';
    parts.minute = '2-digit';
    parts.hour12 = false;
  }
  return new Intl.DateTimeFormat('zh-CN', parts)
    .format(date)
    .replace(/\//g, '.')
    .replace(/\s+/g, ' ');
}

export function formatMonth(key: string): string {
  return key.replace('-', '.');
}

export function isCurrentPath(current: string, target: string): boolean {
  if (target === url('/')) return current === target;
  return current === target || current.startsWith(target);
}
