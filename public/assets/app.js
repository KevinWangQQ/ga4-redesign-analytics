// Shared helpers: number formatting, ECharts theme, data fetch, header/footer.
//
// All site-specific text (brand name, tagline, data window, GA4 property)
// is pulled from /data/meta.json — DO NOT hardcode it here.

const fmtInt = new Intl.NumberFormat('en-US');
const fmtPct = (n, d = 1) => `${(n * 100).toFixed(d)}%`;
const fmtDur = (s) => {
  if (!isFinite(s) || !s) return '0s';
  if (s < 60) return `${Math.round(s)}s`;
  const m = Math.floor(s / 60);
  const rem = Math.round(s - m * 60);
  return `${m}m ${rem}s`;
};

// Default labels for the page-bucket classifier in preprocess.py.
// You can override per-bucket labels by editing this map.
const CLASS_LABEL = {
  home: 'Homepage',
  faq: 'Support · FAQ',
  download: 'Support · Download',
  support_other: 'Support · Other',
  pdp: 'Product Detail',
  pdp_cat: 'Product Category',
  compare: 'Compare',
  search: 'Site Search',
  other: 'Other',
};

const CLASS_COLOR = {
  home: '#71e2c8',
  faq: '#f5a524',
  download: '#ff9f6e',
  support_other: '#d388ff',
  pdp: '#5ab8ff',
  pdp_cat: '#8ac5ff',
  compare: '#c3f57c',
  search: '#4ade80',
  other: '#7c8696',
};

async function loadJSON(name) {
  const r = await fetch(`/data/${name}.json`);
  if (!r.ok) throw new Error(`fetch ${name}: ${r.status}`);
  return r.json();
}

function chart(el, opt) {
  const inst = echarts.init(el, null, { renderer: 'canvas' });
  const merged = Object.assign({
    backgroundColor: 'transparent',
    textStyle: { color: '#9aa3ad', fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace' },
    legend: {
      textStyle: { color: '#9aa3ad', fontSize: 11 },
      itemWidth: 14, itemHeight: 8,
    },
    tooltip: {
      backgroundColor: 'rgba(26,31,37,0.95)',
      borderColor: '#2b323b',
      borderWidth: 1,
      textStyle: { color: '#e9edf2', fontSize: 12 },
      extraCssText: 'box-shadow: 0 8px 30px rgba(0,0,0,.5); border-radius: 8px;',
    },
    grid: { left: 56, right: 28, top: 36, bottom: 44, containLabel: false },
  }, opt);
  inst.setOption(merged);
  window.addEventListener('resize', () => inst.resize());
  return inst;
}

function palette() {
  return ['#71e2c8', '#5ab8ff', '#f5a524', '#d388ff', '#ff9f6e', '#4ade80', '#ef5b5b', '#c3f57c', '#7c8696', '#a3e3ff'];
}

function makeKPI(el, items) {
  el.innerHTML = items.map(it => `
    <div class="kpi ${it.accent ? 'accent' : ''}">
      <div class="label">${it.label}</div>
      <div class="value">${it.value}</div>
      ${it.sub ? `<div class="delta">${it.sub}</div>` : ''}
    </div>`).join('');
}

function pct(v, d = 1) { return fmtPct(v, d); }

function shortenPath(p, max = 54) {
  if (!p) return '';
  if (p.length <= max) return p;
  return p.slice(0, max - 1) + '…';
}

function tableRows(headers, rows) {
  const thead = `<thead><tr>${headers.map(h => `<th class="${h.cls || ''}">${h.label}</th>`).join('')}</tr></thead>`;
  const tbody = `<tbody>${rows.map(r => `<tr>${headers.map(h => `<td class="${h.cls || ''}">${h.render ? h.render(r) : (r[h.key] ?? '')}</td>`).join('')}</tr>`).join('')}</tbody>`;
  return `<div class="table-wrap"><table class="data">${thead}${tbody}</table></div>`;
}

const NAV_LINKS = [
  { href: '/', label: 'Overview' },
  { href: '/sources.html', label: 'Sources' },
  { href: '/users.html', label: 'Users' },
  { href: '/distribution.html', label: 'Distribution' },
  { href: '/journey.html', label: 'Journey' },
  { href: '/support.html', label: 'Support' },
  { href: '/pdp.html', label: 'PDP' },
  { href: '/app-traffic.html', label: 'App Traffic' },
  { href: '/search.html', label: 'Search' },
  { href: '/ai.html', label: 'AI' },
  { href: '/trends.html', label: 'Trends' },
];

function buildNav(current, meta) {
  const brand = (meta && meta.siteName) ? meta.siteName : 'Your Site';
  const tagline = (meta && meta.tagline) ? meta.tagline : 'Redesign Analytics';
  const tag = (meta && meta.versionTag) ? meta.versionTag : '';
  return `
    <div class="nav">
      <a class="brand" href="/">
        <span class="dot"></span>
        <span>${brand} · ${tagline}</span>
        ${tag ? `<span class="tag">${tag}</span>` : ''}
      </a>
      <ul>
        ${NAV_LINKS.map(l => `<li><a href="${l.href}" class="${current === l.href ? 'active' : ''}">${l.label}</a></li>`).join('')}
      </ul>
    </div>`;
}

function mountHeader(current, meta) {
  const h = document.createElement('header');
  h.className = 'site';
  h.innerHTML = buildNav(current, meta);
  document.body.prepend(h);
}

function mountFooter(meta) {
  const f = document.createElement('footer');
  f.className = 'site';
  const window_ = (meta && meta.dataWindow) || '—';
  const prop = (meta && meta.ga4Property) || '—';
  const propLabel = (meta && meta.propertyLabel) || '';
  const filterNote = (meta && meta.pathFilterNote) || 'pagePath / landingPage';
  const prefix = (meta && meta.pathPrefix) ? meta.pathPrefix : '';
  f.innerHTML = `
    Data window: ${window_} · GA4 property ${prop}${propLabel ? ` (${propLabel})` : ''}
    ${prefix ? `· filtered to ${filterNote} prefix <code>${prefix}</code>` : ''}
    <br>
    Source: GA4 CSV slices preprocessed to JSON at build time. Charts: ECharts.
  `;
  document.body.appendChild(f);
}

window.addEventListener('DOMContentLoaded', async () => {
  const current = window.__PAGE__ || location.pathname || '/';
  let meta = null;
  try { meta = await loadJSON('meta'); } catch (e) { /* ignore */ }
  mountHeader(current, meta);
  mountFooter(meta);
  // Update document title with brand
  if (meta && meta.siteName && !document.title.includes(meta.siteName)) {
    document.title = `${meta.siteName} · ${document.title}`;
  }
});

window.App = {
  loadJSON, chart, makeKPI, fmtInt, fmtPct, pct, fmtDur,
  palette, CLASS_LABEL, CLASS_COLOR, shortenPath, tableRows,
};
