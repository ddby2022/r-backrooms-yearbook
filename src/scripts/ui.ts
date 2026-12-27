const header = document.querySelector<HTMLElement>('.site-header');
const navToggle = document.querySelector<HTMLButtonElement>('.nav-toggle');
const mobileMenu = document.querySelector<HTMLElement>('.mobile-menu');
const pageMain = document.querySelector<HTMLElement>('main');
const pageFooter = document.querySelector<HTMLElement>('.site-footer');

function setMenu(open: boolean) {
  if (!navToggle || !mobileMenu) return;
  navToggle.setAttribute('aria-expanded', String(open));
  navToggle.setAttribute('aria-label', open ? '关闭导航菜单' : '打开导航菜单');
  mobileMenu.classList.toggle('is-open', open);
  mobileMenu.toggleAttribute('inert', !open);
  pageMain?.toggleAttribute('inert', open);
  pageFooter?.toggleAttribute('inert', open);
  document.body.classList.toggle('menu-open', open);
}

function syncHeader() {
  if (!header) return;
  header.classList.toggle('is-scrolled', window.scrollY > 8);
}

if (navToggle && mobileMenu) {
  navToggle.addEventListener('click', () => {
    const open = navToggle.getAttribute('aria-expanded') !== 'true';
    setMenu(open);
  });

  mobileMenu.querySelectorAll('a').forEach((link) => {
    link.addEventListener('click', () => setMenu(false));
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && navToggle.getAttribute('aria-expanded') === 'true') {
      setMenu(false);
      navToggle.focus();
    }
  });

  window.addEventListener('resize', () => {
    if (window.innerWidth > 1040) setMenu(false);
  });
}

syncHeader();
window.addEventListener('scroll', syncHeader, { passive: true });

document.addEventListener('click', (event) => {
  const target = event.target as HTMLElement | null;
  const toggle = target?.closest<HTMLButtonElement>('[data-chart-table-toggle]');
  if (!toggle) return;
  const tableId = toggle.getAttribute('aria-controls');
  if (!tableId) return;
  const table = document.getElementById(tableId);
  if (!table) return;
  const willOpen = table.hasAttribute('hidden');
  if (willOpen) table.removeAttribute('hidden');
  else table.setAttribute('hidden', '');
  toggle.setAttribute('aria-expanded', String(willOpen));
  toggle.textContent = willOpen ? '收起数据' : '数据表';
});

// ECharts is a sizable client-only dependency. Load the chart runtime only
// when a chart approaches the viewport, keeping initial page work small.
let chartsModule: Promise<typeof import('./charts')> | null = null;

function loadChart(element: HTMLElement) {
  if (element.hasAttribute('data-chart-ready')) return;
  element.setAttribute('data-chart-ready', 'true');
  chartsModule ??= import('./charts');
  chartsModule
    .then(({ initChart }) => initChart(element))
    .catch((error) => {
      console.error('Could not load chart runtime', error);
      element.removeAttribute('data-chart-ready');
    });
}

const chartElements = Array.from(document.querySelectorAll<HTMLElement>('[data-chart]'));
if ('IntersectionObserver' in window) {
  const chartObserver = new IntersectionObserver(
    (entries, observer) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        observer.unobserve(entry.target);
        loadChart(entry.target as HTMLElement);
      });
    },
    { rootMargin: '320px 0px' },
  );
  chartElements.forEach((element) => chartObserver.observe(element));
} else {
  chartElements.forEach(loadChart);
}
