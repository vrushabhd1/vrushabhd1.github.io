const root = document.documentElement;
const header = document.querySelector('[data-header]');
const scrollProgress = document.querySelector('[data-scroll-progress]');
const themeToggle = document.querySelector('[data-theme-toggle]');
const themeMeta = document.querySelector('meta[name="theme-color"]');
const navToggle = document.querySelector('.nav-toggle');
const navLinks = [...document.querySelectorAll('.site-nav a')];

function applyTheme(theme) {
  const isLight = theme === 'light';
  root.dataset.theme = isLight ? 'light' : 'dark';
  if (themeMeta) themeMeta.setAttribute('content', isLight ? '#f5f8f2' : '#06140f');
  if (themeToggle) {
    themeToggle.setAttribute('aria-pressed', String(isLight));
    themeToggle.setAttribute('aria-label', isLight ? 'Switch to dark mode' : 'Switch to light mode');
  }
}

applyTheme(root.dataset.theme === 'light' ? 'light' : 'dark');

themeToggle?.addEventListener('click', () => {
  const next = root.dataset.theme === 'light' ? 'dark' : 'light';
  applyTheme(next);
  try {
    localStorage.setItem('vd-theme', next);
  } catch {}
});

const sectionEntries = navLinks
  .map((link) => {
    const id = link.getAttribute('href');
    const target = id && id.startsWith('#') ? document.querySelector(id) : null;
    return target ? { link, target } : null;
  })
  .filter(Boolean);

let scrollTicking = false;

function updateScrollUI() {
  scrollTicking = false;
  const scrollY = window.scrollY;
  header?.classList.toggle('scrolled', scrollY > 24);

  if (scrollProgress) {
    const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
    const ratio = Math.min(1, Math.max(0, scrollY / maxScroll));
    scrollProgress.style.transform = `scaleX(${ratio.toFixed(4)})`;
  }

  const probe = scrollY + Math.min(220, window.innerHeight * 0.34);
  let activeEntry = null;
  for (const entry of sectionEntries) {
    if (entry.target.offsetTop <= probe) activeEntry = entry;
  }
  if (window.innerHeight + scrollY >= document.documentElement.scrollHeight - 24) {
    activeEntry = sectionEntries[sectionEntries.length - 1] || activeEntry;
  }

  sectionEntries.forEach(({ link }) => {
    const isActive = activeEntry?.link === link;
    link.classList.toggle('is-active', isActive);
    if (isActive) link.setAttribute('aria-current', 'true');
    else link.removeAttribute('aria-current');
  });
}

updateScrollUI();
window.addEventListener('scroll', () => {
  if (scrollTicking) return;
  scrollTicking = true;
  window.requestAnimationFrame(updateScrollUI);
}, { passive: true });
window.addEventListener('resize', updateScrollUI, { passive: true });

navToggle?.addEventListener('click', () => {
  const isOpen = document.body.classList.toggle('nav-open');
  navToggle.setAttribute('aria-expanded', String(isOpen));
});

navLinks.forEach((link) => link.addEventListener('click', () => {
  document.body.classList.remove('nav-open');
  navToggle?.setAttribute('aria-expanded', 'false');
}));

document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && document.body.classList.contains('nav-open')) {
    document.body.classList.remove('nav-open');
    navToggle?.setAttribute('aria-expanded', 'false');
    navToggle?.focus();
  }
});

const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const reveals = document.querySelectorAll('.reveal');
if (reducedMotion || !('IntersectionObserver' in window)) {
  reveals.forEach((element) => element.classList.add('visible'));
} else {
  const revealObserver = new IntersectionObserver((entries, observer) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      entry.target.classList.add('visible');
      observer.unobserve(entry.target);
    });
  }, { rootMargin: '0px 0px -8% 0px', threshold: 0.08 });
  reveals.forEach((element) => revealObserver.observe(element));
}

// Interactive 33-bus distribution feeder voltage inspector
const voltageDemo = document.querySelector('.voltage-demo');
const voltageSvg = document.querySelector('[data-voltage-svg]');
const chartReadout = document.querySelector('[data-chart-readout]');
const chartStat = document.querySelector('[data-chart-stat]');
const chartModes = [...document.querySelectorAll('[data-chart-mode]')];
const rawPathEl = document.querySelector('[data-raw-path]');
const controlPathEl = document.querySelector('[data-control-path]');
const areaPathEl = document.querySelector('[data-area-path]');
const cursorGroup = document.querySelector('[data-chart-cursor]');
const cursorLine = document.querySelector('[data-cursor-line]');
const cursorRaw = document.querySelector('[data-cursor-raw]');
const cursorControl = document.querySelector('[data-cursor-control]');

if (voltageDemo && voltageSvg && rawPathEl && controlPathEl && areaPathEl) {
  const BUS_COUNT = 33;
  const X_START = 52;
  const X_END = 612;
  const Y_BOTTOM = 256;
  const puToY = (pu) => 150 - (pu - 1.0) * 900;

  const buses = Array.from({ length: BUS_COUNT }, (_, idx) => {
    const t = idx / (BUS_COUNT - 1);
    const x = X_START + t * (X_END - X_START);
    const rawPu = 1.012 - 0.044 * t + 0.068 * Math.exp(-Math.pow((t - 0.22) / 0.14, 2)) - 0.056 * Math.exp(-Math.pow((t - 0.72) / 0.20, 2));
    const ctrlPu = 1.010 - 0.011 * t + 0.007 * Math.sin(t * Math.PI * 1.4) - 0.004 * Math.exp(-Math.pow((t - 0.72) / 0.20, 2));
    return {
      bus: idx + 1,
      x,
      rawPu,
      ctrlPu,
      rawY: puToY(rawPu),
      ctrlY: puToY(ctrlPu),
    };
  });

  const buildPath = (pts, key) => pts
    .map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x.toFixed(1)} ${p[key].toFixed(1)}`)
    .join(' ');

  const rawD = buildPath(buses, 'rawY');
  const ctrlD = buildPath(buses, 'ctrlY');
  rawPathEl.setAttribute('d', rawD);
  controlPathEl.setAttribute('d', ctrlD);
  areaPathEl.setAttribute('d', `${ctrlD} L${X_END} ${Y_BOTTOM} L${X_START} ${Y_BOTTOM}Z`);

  const maxCtrlDev = Math.max(...buses.map((b) => Math.abs(b.ctrlPu - 1.0)));
  const maxRawDev = Math.max(...buses.map((b) => Math.abs(b.rawPu - 1.0)));
  const rawViolations = buses.filter((b) => b.rawPu < 0.95 || b.rawPu > 1.05).length;
  const ctrlInBand = buses.filter((b) => b.ctrlPu >= 0.95 && b.ctrlPu <= 1.05).length;

  const defaultReadout = 'ANSI C84.1 · 0.95–1.05 p.u.';
  const statCopy = {
    compare: `Max |ΔV|: ${maxCtrlDev.toFixed(3)} p.u. · ${ctrlInBand}/${BUS_COUNT} buses in band`,
    raw: `Max |ΔV|: ${maxRawDev.toFixed(3)} p.u. · ${rawViolations} buses outside band`,
    control: `Max |ΔV|: ${maxCtrlDev.toFixed(3)} p.u. · ${ctrlInBand}/${BUS_COUNT} buses in band`,
  };

  if (chartStat) chartStat.textContent = statCopy.compare;

  let activeBusIdx = 0;

  function showBus(idx) {
    activeBusIdx = Math.max(0, Math.min(BUS_COUNT - 1, idx));
    const b = buses[activeBusIdx];
    const mode = voltageDemo.dataset.mode || 'compare';

    cursorLine?.setAttribute('x1', b.x.toFixed(1));
    cursorLine?.setAttribute('x2', b.x.toFixed(1));
    cursorRaw?.setAttribute('cx', b.x.toFixed(1));
    cursorRaw?.setAttribute('cy', b.rawY.toFixed(1));
    cursorControl?.setAttribute('cx', b.x.toFixed(1));
    cursorControl?.setAttribute('cy', b.ctrlY.toFixed(1));
    cursorGroup?.removeAttribute('hidden');

    if (chartReadout) {
      const busLabel = `Bus ${String(b.bus).padStart(2, '0')}`;
      if (mode === 'raw') {
        chartReadout.textContent = `${busLabel} · Base ${b.rawPu.toFixed(3)} p.u.`;
      } else if (mode === 'control') {
        chartReadout.textContent = `${busLabel} · NN ${b.ctrlPu.toFixed(3)} p.u.`;
      } else {
        chartReadout.textContent = `${busLabel} · Base ${b.rawPu.toFixed(3)} → NN ${b.ctrlPu.toFixed(3)} p.u.`;
      }
    }
  }

  function hideBus() {
    cursorGroup?.setAttribute('hidden', '');
    if (chartReadout) chartReadout.textContent = defaultReadout;
  }

  function pointerToBusIdx(clientX) {
    const rect = voltageSvg.getBoundingClientRect();
    if (!rect.width) return 0;
    const svgX = ((clientX - rect.left) / rect.width) * 640;
    const ratio = (svgX - X_START) / (X_END - X_START);
    return Math.round(Math.max(0, Math.min(1, ratio)) * (BUS_COUNT - 1));
  }

  voltageSvg.addEventListener('pointermove', (event) => showBus(pointerToBusIdx(event.clientX)));
  voltageSvg.addEventListener('pointerdown', (event) => showBus(pointerToBusIdx(event.clientX)));
  voltageSvg.addEventListener('pointerleave', hideBus);
  voltageSvg.addEventListener('blur', hideBus);
  voltageSvg.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowRight') {
      event.preventDefault();
      showBus(activeBusIdx + 1);
    } else if (event.key === 'ArrowLeft') {
      event.preventDefault();
      showBus(activeBusIdx - 1);
    }
  });

  chartModes.forEach((button) => button.addEventListener('click', () => {
    const mode = button.dataset.chartMode || 'compare';
    voltageDemo.dataset.mode = mode;
    chartModes.forEach((btn) => {
      const active = btn === button;
      btn.classList.toggle('active', active);
      btn.setAttribute('aria-pressed', String(active));
    });
    if (chartStat) chartStat.textContent = statCopy[mode] || statCopy.compare;
    if (!cursorGroup?.hasAttribute('hidden')) showBus(activeBusIdx);
  }));
}

// Publications filter, search & citation copy
const filterButtons = [...document.querySelectorAll('.filter-button')];
const publicationItems = [...document.querySelectorAll('.publication-item')];
const publicationSearch = document.querySelector('#publication-search');
const noResults = document.querySelector('.no-results');
let activeFilter = 'all';

function updatePublications() {
  const query = publicationSearch?.value.trim().toLowerCase() || '';
  let visibleCount = 0;

  publicationItems.forEach((item) => {
    const matchesType = activeFilter === 'all' || item.dataset.type === activeFilter;
    const matchesSearch = !query || item.dataset.search.includes(query) || item.textContent.toLowerCase().includes(query);
    const isVisible = matchesType && matchesSearch;
    item.hidden = !isVisible;
    if (isVisible) visibleCount += 1;
  });

  if (noResults) noResults.hidden = visibleCount !== 0;
}

filterButtons.forEach((button) => button.addEventListener('click', () => {
  activeFilter = button.dataset.filter;
  filterButtons.forEach((item) => {
    const active = item === button;
    item.classList.toggle('active', active);
    item.setAttribute('aria-pressed', String(active));
  });
  updatePublications();
}));

publicationSearch?.addEventListener('input', updatePublications);

document.querySelectorAll('[data-copy-cite]').forEach((button) => {
  button.addEventListener('click', async () => {
    const item = button.closest('.publication-item');
    if (!item) return;
    const year = item.querySelector('.pub-year')?.textContent.trim() || '';
    const title = item.querySelector('.pub-main h3')?.textContent.trim() || '';
    const meta = item.querySelector('.pub-main p')?.textContent.trim() || '';
    const [authors, venue] = meta.split('·').map((part) => part.trim());
    const url = item.querySelector('.pub-link')?.href || '';
    const citation = `${authors}, "${title}," ${venue || ''}${venue ? ', ' : ''}${year}. ${url}`.trim();

    try {
      await navigator.clipboard.writeText(citation);
      button.classList.add('copied');
      button.textContent = 'Copied';
      window.setTimeout(() => {
        button.classList.remove('copied');
        button.textContent = 'Cite';
      }, 1800);
    } catch {
      button.textContent = 'Unavailable';
      window.setTimeout(() => {
        button.textContent = 'Cite';
      }, 1800);
    }
  });
});

// Blog Hub filter and search
const blogFilterButtons = [...document.querySelectorAll('[data-blog-filter]')];
const blogCards = [...document.querySelectorAll('.blog-card')];
const blogSearch = document.querySelector('#blog-search');
const blogEmpty = document.querySelector('[data-blog-empty]');
let activeBlogFilter = 'all';

function updateBlogs() {
  const query = blogSearch?.value.trim().toLowerCase() || '';
  let visibleCount = 0;

  blogCards.forEach((card) => {
    const tags = (card.dataset.tags || '').split('|').filter(Boolean);
    const matchesTag = activeBlogFilter === 'all' || tags.includes(activeBlogFilter);
    const matchesSearch = !query || (card.dataset.search || '').includes(query) || card.textContent.toLowerCase().includes(query);
    const isVisible = matchesTag && matchesSearch;
    card.hidden = !isVisible;
    if (isVisible) visibleCount += 1;
  });

  if (blogEmpty) blogEmpty.hidden = visibleCount !== 0;
}

blogFilterButtons.forEach((button) => button.addEventListener('click', () => {
  activeBlogFilter = button.dataset.blogFilter || 'all';
  blogFilterButtons.forEach((item) => {
    const active = item === button;
    item.classList.toggle('active', active);
    item.setAttribute('aria-pressed', String(active));
  });
  updateBlogs();
}));

blogSearch?.addEventListener('input', updateBlogs);

// Sticky Table of Contents scroll-spy on article pages
const tocLinks = [...document.querySelectorAll('[data-toc] a[href^="#"]')];
if (tocLinks.length) {
  const tocEntries = tocLinks
    .map((link) => {
      const target = document.getElementById(link.getAttribute('href').slice(1));
      return target ? { link, target } : null;
    })
    .filter(Boolean);

  let tocTicking = false;
  const updateToc = () => {
    tocTicking = false;
    const probe = window.scrollY + 140;
    let current = tocEntries[0] || null;
    for (const entry of tocEntries) {
      if (entry.target.offsetTop <= probe) current = entry;
    }
    tocEntries.forEach(({ link }) => link.classList.toggle('is-active', current?.link === link));
  };

  updateToc();
  window.addEventListener('scroll', () => {
    if (tocTicking) return;
    tocTicking = true;
    window.requestAnimationFrame(updateToc);
  }, { passive: true });
}

// One-click code block copy
document.querySelectorAll('[data-copy-code]').forEach((button) => {
  button.addEventListener('click', async () => {
    const code = button.closest('.code-block')?.querySelector('pre code')?.textContent || '';
    if (!code) return;
    try {
      await navigator.clipboard.writeText(code);
      button.classList.add('copied');
      button.textContent = 'Copied';
      window.setTimeout(() => {
        button.classList.remove('copied');
        button.textContent = 'Copy';
      }, 1600);
    } catch {}
  });
});

// Copy canonical article URL
document.querySelectorAll('[data-copy-url]').forEach((button) => {
  button.addEventListener('click', async () => {
    const canonical = document.querySelector('link[rel="canonical"]')?.href || window.location.href;
    try {
      await navigator.clipboard.writeText(canonical);
      button.textContent = 'Link copied';
      window.setTimeout(() => {
        button.textContent = 'Copy link';
      }, 1800);
    } catch {}
  });
});

document.querySelectorAll('[data-year]').forEach((element) => {
  element.textContent = new Date().getFullYear();
});
