'use strict';
/*
 * Shared page shell (V4): header, main navigation and footer are defined once here.
 *
 * Each page includes, right after <body> and the skip link:
 *     <script src="./layout.js?v=4.1"></script>
 * and an empty footer placeholder before </body>:
 *     <footer class="footer" data-layout="v4"></footer>
 *
 * The script is synchronous on purpose: the header is in the DOM before the rest of the page
 * is parsed, so there is no flash or layout shift. Other shell scripts keep their jobs:
 *   shell.js           → theme toggle (#theme-toggle) and admin visibility (#admin-nav)
 *   ultimate-shell.js  → language selector + .v31-header-tools, notice banner, PWA
 *   community-shell.js → account menu (#top-account)
 *   experience-plus.js → search button (Ctrl+K)
 * The main navigation is a <div role="navigation"> (not <nav>) so the older scripts that append
 * links to ".header nav" leave it alone.
 */
(() => {
  const LANG_KEY = 'traffic-language';
  const lang = () => { try { return localStorage.getItem(LANG_KEY) === 'en' ? 'en' : 'vi'; } catch { return 'vi'; } };
  // Set <html lang> before the deferred scripts run, so every script that builds text with
  // document.documentElement.lang picks the saved language on first render.
  document.documentElement.lang = lang();

  // [file, vi title, en title, vi description, en description]
  const GROUPS = [
    { id: 'overview', vi: 'Tổng quan', en: 'Overview', href: 'index.html' },
    { id: 'maps', vi: 'Bản đồ & Đường', en: 'Maps & Routes', items: [
      ['map.html', 'Bản đồ trọng điểm', 'Key locations map', 'Điểm tham chiếu tại 5 thành phố', 'Reference points in 5 cities'],
      ['route.html', 'Chỉ đường thông minh', 'Smart routing', 'Tuyến nhanh nhất hoặc ngắn nhất', 'Fastest or shortest route'],
    ] },
    { id: 'simulate', vi: 'Mô phỏng', en: 'Simulation', items: [
      ['twin.html', 'Digital Twin', 'Digital Twin', 'Giao lộ 2D, so sánh hai phương án', '2D junction, compare two plans'],
      ['simulation.html', 'Mô phỏng & VSL', 'Simulation & VSL', 'Phát lại kịch bản, giới hạn tốc độ', 'Replay scenarios, speed limits'],
      ['graph.html', 'Thuật toán đồ thị', 'Graph algorithms', 'BFS, Dijkstra, luồng cực đại…', 'BFS, Dijkstra, max flow…'],
      ['workspace.html', 'Workspace cá nhân', 'Personal workspace', 'Dự án, tối ưu chu kỳ đèn', 'Projects, signal cycle tuning'],
    ] },
    { id: 'data', vi: 'Phân tích & Dữ liệu', en: 'Analytics & Data', items: [
      ['ultimate.html', 'Trung tâm phân tích', 'Analytics center', 'Báo cáo, thời tiết, heatmap', 'Reports, weather, heatmap'],
      ['analytics.html', 'Thống kê & phân tích', 'Statistics & analysis', 'Biểu đồ, sai số, dự báo nền', 'Charts, errors, baseline forecast'],
      ['forecast.html', 'Dự báo ML', 'ML forecast', 'Random Forest từ dữ liệu quan sát', 'Random Forest on observations'],
      ['statistics.html', 'Thư viện số liệu', 'Figures library', 'Mốc công bố và quy đổi đơn vị', 'Published figures, unit conversion'],
      ['library.html', 'Thư viện dữ liệu gốc', 'Source data library', 'Nguồn tham chiếu và số đo của bạn', 'References and your measurements'],
    ] },
    { id: 'ai', vi: 'AI & Camera', en: 'AI & Camera', items: [
      ['camera.html', 'Camera AI', 'Camera AI', 'Nhận diện phương tiện trên trình duyệt', 'In-browser vehicle detection'],
      ['assistant.html', 'Traffic Copilot', 'Traffic Copilot', 'Hỏi đáp GLM/Gemini, giọng nói', 'GLM/Gemini Q&A, voice'],
    ] },
    { id: 'help', vi: 'Trợ giúp', en: 'Help', items: [
      ['help.html', 'Trung tâm trợ giúp', 'Help center', 'Hướng dẫn từng bước, phím tắt', 'Step-by-step guides, shortcuts'],
      ['guide.html', 'Hướng dẫn sử dụng', 'User guide', 'Bắt đầu nhanh, giới hạn dữ liệu', 'Quick start, data limits'],
    ] },
    { id: 'admin', vi: 'Quản trị', en: 'Admin', admin: true, items: [
      ['admin.html', 'Tài khoản & truy cập', 'Accounts & access', 'Chặn, đăng xuất cưỡng bức', 'Block, force sign-out'],
      ['system-admin.html', 'Quản trị hệ thống', 'System admin', 'Bảo trì, vai trò, nhật ký', 'Maintenance, roles, audit log'],
      ['traffic-control.html', 'Tổng hợp giao thông', 'Traffic summary', 'Camera chia sẻ trong 24 giờ', 'Shared cameras, last 24 h'],
    ] },
  ];
  const TEXT = {
    vi: { home: 'TRAFFIC USAGE LAB STUDIO, trang chủ', nav: 'Điều hướng chính', menu: 'Menu', close: 'Đóng', open: 'mở menu', theme: 'Đổi giao diện sáng/tối',
      tagline: 'Nền tảng nghiên cứu dữ liệu, mô phỏng và AI cho giao thông đô thị.',
      disclaimer: 'Nguyên mẫu nghiên cứu · không phải hệ thống điều hành giao thông thực tế.', tools: 'Công cụ', data: 'Dữ liệu', support: 'Hỗ trợ', account: 'Tài khoản' },
    en: { home: 'TRAFFIC USAGE LAB STUDIO, home', nav: 'Main navigation', menu: 'Menu', close: 'Close', open: 'open menu', theme: 'Toggle light/dark theme',
      tagline: 'A research platform for traffic data, simulation and AI.',
      disclaimer: 'Research prototype · not a live traffic control system.', tools: 'Tools', data: 'Data', support: 'Support', account: 'Account' },
  };

  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const page = (document.documentElement.dataset.trafficPage || location.pathname.split('/').pop().replace(/\.html$/, '') || 'index') + '.html';

  function navHtml(l) {
    return GROUPS.map(g => {
      const title = g[l];
      if (g.href) return `<a class="nav-link" href="./${g.href}"${g.href === page ? ' aria-current="page"' : ''} data-layout-label="${g.id}">${esc(title)}</a>`;
      const current = g.items.some(([f]) => f === page);
      const items = g.items.map(([f, vt, et, vd, ed]) => `<a href="./${f}"${f === page ? ' aria-current="page"' : ''}><strong>${esc(l === 'en' ? et : vt)}</strong><small>${esc(l === 'en' ? ed : vd)}</small></a>`).join('');
      return `<details class="traffic-menu${current ? ' is-current' : ''}${g.admin ? ' nav-admin' : ''}"${g.admin ? ' id="admin-nav" hidden' : ''} data-group="${g.id}">` +
        `<summary aria-label="${esc(title)} – ${esc(TEXT[l].open)}">${esc(title)}</summary>` +
        `<div class="traffic-submenu${g.items.length > 4 ? ' is-wide' : ''}">${items}</div></details>`;
    }).join('');
  }

  function headerHtml(l) {
    const t = TEXT[l];
    return `<header class="header" data-layout="v4"><div class="wrap header-inner">` +
      `<a class="brand" href="./index.html" aria-label="${esc(t.home)}"><img class="traffic-icon" src="./brand/logo-mark.svg?v=5" alt="" width="38" height="38">` +
      `<span class="brand-name"><b>TRAFFIC USAGE</b> <small>LAB STUDIO</small></span></a>` +
      `<button class="nav-toggle" type="button" aria-expanded="false" aria-controls="site-nav"><span class="nav-toggle-bars" aria-hidden="true"></span><span class="nav-toggle-text">${esc(t.menu)}</span></button>` +
      `<div class="site-nav" id="site-nav" role="navigation" aria-label="${esc(t.nav)}">${navHtml(l)}</div>` +
      `<button type="button" class="button button-outline theme-toggle" id="theme-toggle" aria-pressed="false" title="${esc(t.theme)}">Giao diện tối</button>` +
      `</div></header>`;
  }

  function footerHtml(l) {
    const t = TEXT[l];
    const col = (title, files) => `<div><h2>${esc(title)}</h2><ul>${files.map(f => {
      const item = GROUPS.flatMap(g => g.items || []).find(([x]) => x === f);
      return `<li><a href="./${f}">${esc(l === 'en' ? item[2] : item[1])}</a></li>`;
    }).join('')}</ul></div>`;
    return `<div class="wrap footer-grid">` +
      `<div class="footer-about"><a class="brand" href="./index.html" aria-label="${esc(t.home)}"><span class="brand-name"><b>TRAFFIC USAGE</b> <small>LAB STUDIO</small></span></a><p>${esc(t.tagline)}</p></div>` +
      col(t.tools, ['twin.html', 'route.html', 'simulation.html', 'camera.html']) +
      col(t.data, ['ultimate.html', 'analytics.html', 'statistics.html', 'library.html']) +
      `<div><h2>${esc(t.support)}</h2><ul><li><a href="./help.html">${esc(l === 'en' ? 'Help center' : 'Trung tâm trợ giúp')}</a></li><li><a href="./guide.html">${esc(l === 'en' ? 'User guide' : 'Hướng dẫn sử dụng')}</a></li><li><a href="./account.html">${esc(t.account)}</a></li><li><a href="./ultimate.html#v3-feedback">${esc(l === 'en' ? 'Feedback' : 'Góp ý & báo lỗi')}</a></li></ul></div>` +
      `</div><div class="wrap footer-bottom"><span>© ${new Date().getFullYear()} TRAFFIC USAGE LAB STUDIO</span><span>${esc(t.disclaimer)}</span></div>`;
  }

  // 1) Header: inserted synchronously where this script tag sits.
  const here = document.currentScript;
  here.insertAdjacentHTML('beforebegin', headerHtml(lang()));
  const header = here.previousElementSibling;
  const nav = header.querySelector('#site-nav');
  const toggle = header.querySelector('.nav-toggle');

  // 2) Behaviour: one dropdown open at a time, close on outside click / Escape, mobile menu.
  const closeMenus = except => nav.querySelectorAll('details[open]').forEach(d => { if (d !== except) d.open = false; });
  nav.addEventListener('toggle', e => { if (e.target.open) closeMenus(e.target); }, true);
  const setMobile = open => {
    header.classList.toggle('nav-open', open);
    toggle.setAttribute('aria-expanded', String(open));
    toggle.querySelector('.nav-toggle-text').textContent = TEXT[lang()][open ? 'close' : 'menu'];
  };
  toggle.addEventListener('click', () => setMobile(!header.classList.contains('nav-open')));
  document.addEventListener('click', e => { if (!nav.contains(e.target)) closeMenus(); });
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape') return;
    const open = nav.querySelector('details[open]');
    if (open) { open.open = false; open.querySelector('summary').focus(); }
    else if (header.classList.contains('nav-open')) { setMobile(false); toggle.focus(); }
  });
  matchMedia('(min-width: 741px)').addEventListener('change', e => { if (e.matches) setMobile(false); });

  // 3) Language: re-render labels when the selector (created by ultimate-shell.js) changes.
  const relabel = () => {
    const l = lang(), t = TEXT[l];
    const openId = nav.querySelector('details[open]')?.dataset.group;
    const adminHidden = nav.querySelector('#admin-nav')?.hidden ?? true;
    nav.innerHTML = navHtml(l);
    nav.setAttribute('aria-label', t.nav);
    nav.querySelector('#admin-nav').hidden = adminHidden;
    if (openId) nav.querySelector(`[data-group="${openId}"]`).open = true;
    header.querySelector('.brand').setAttribute('aria-label', t.home);
    header.querySelector('#theme-toggle').title = t.theme;
    toggle.querySelector('.nav-toggle-text').textContent = t[header.classList.contains('nav-open') ? 'close' : 'menu'];
    const footer = document.querySelector('footer.footer[data-layout="v4"]');
    if (footer) footer.innerHTML = footerHtml(l);
    eyebrow();
  };
  document.addEventListener('change', e => { if (e.target?.id === 'language-select' || e.target?.id === 'settings-language') setTimeout(relabel); });

  // 4) Footer + page eyebrow: filled as soon as the document is parsed (before the deferred scripts run).
  const group = GROUPS.find(g => (g.items || []).some(([f]) => f === page));
  const eyebrow = () => {
    const heading = document.querySelector('main .tool-heading');
    if (!group || !heading) return;
    let el = heading.querySelector('[data-layout-eyebrow]');
    if (!el && heading.querySelector('.eyebrow')) return; // page has its own
    if (!el) { el = document.createElement('p'); el.className = 'eyebrow'; el.dataset.layoutEyebrow = ''; heading.prepend(el); }
    el.textContent = group[lang()];
  };
  document.addEventListener('DOMContentLoaded', () => {
    const footer = document.querySelector('footer.footer[data-layout="v4"]');
    if (footer && !footer.childElementCount) footer.innerHTML = footerHtml(lang());
    eyebrow();
  });
})();
