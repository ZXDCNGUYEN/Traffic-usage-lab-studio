'use strict';
/* "AI nhận xét" panel for pages with computed results (twin, workspace, route, graph).
   Sends only the numbers the page already shows to /api/ai/insight. The server always returns
   rule-based checks; signed-in users with a configured provider also get a GLM/Gemini note.
   Everything is rendered with textContent. */
(() => {
  const $ = id => document.getElementById(id);
  const en = () => document.documentElement.lang === 'en';
  const t = (vi, eng) => en() ? eng : vi;
  const num = text => {
    const raw = String(text ?? '').replace(/[^\d.,-]/g, '');
    if (!raw || raw === '-') return null;
    const value = Number(raw.includes('.') ? raw.replace(/,/g, '') : raw.replace(',', '.'));
    return Number.isFinite(value) ? value : null;
  };
  const value = id => num($(id)?.value);

  let routes = null;
  window.addEventListener('traffic-route-results', event => {
    routes = (event.detail || []).slice(0, 5).map(r => ({ distance: Number(r.distance), duration: Number(r.duration) }));
  });

  const resultsFromRows = column => {
    const rows = [...($('twin-result')?.rows || [])];
    const keys = ['arrivals', 'served', 'remaining', 'maxQueue', 'delay'];
    const out = {};
    keys.forEach((key, index) => { const cell = rows[index]?.cells[column]; const v = num(cell?.textContent); if (v !== null) out[key] = v; });
    return 'served' in out && 'remaining' in out ? out : null;
  };

  const pages = {
    twin: {
      anchor: () => $('twin-result')?.closest('.v3-grid') || $('twin-result')?.closest('section'),
      payload() {
        const form = $('twin-form');
        if (!form) return null;
        const field = name => form.elements[name];
        const results = resultsFromRows(2);
        if (!results) return null;
        return { task: 'signal', inputs: {
          demand: num(field('demand')?.value), cross: num(field('cross')?.value), cycle: num(field('cycle')?.value),
          green: num(field('green')?.value), weather: field('weather')?.value, closed: field('closed')?.value === '1',
        }, results, baseline: resultsFromRows(1) };
      },
    },
    workspace: {
      anchor: () => $('project-result')?.closest('section, .panel'),
      payload() {
        const numbers = ($('project-result')?.textContent.match(/\d+(?:[.,]\d+)?/g) || []).map(num);
        if (numbers.length < 3) return null;
        return { task: 'signal', inputs: {
          demand: value('project-demand'), cross: value('project-cross'), cycle: value('project-cycle'),
          green: value('project-green'), weather: $('project-weather')?.value, closed: false,
        }, results: { served: numbers[0], remaining: numbers[1], delay: numbers[2] }, baseline: null };
      },
    },
    route: {
      anchor: () => $('route-results'),
      inside: true,
      payload: () => routes && routes.length ? { task: 'route', routes, mode: $('route-mode')?.value } : null,
    },
    graph: {
      anchor: () => $('graph-result')?.closest('section, .panel'),
      payload() {
        const result = $('graph-result')?.textContent.trim();
        return result ? { task: 'graph', algorithm: $('algorithm')?.value, result: result.slice(0, 800) } : null;
      },
    },
  };

  const key = location.pathname.split('/').pop().replace('.html', '');
  const page = pages[key];
  if (!page) return;

  function build() {
    const anchor = page.anchor();
    if (!anchor) return;
    const panel = document.createElement('section');
    panel.className = 'panel ai-note';
    panel.setAttribute('aria-labelledby', 'ai-note-title');
    const head = document.createElement('div');
    head.className = 'ai-note-head';
    const title = document.createElement('h2');
    title.id = 'ai-note-title';
    title.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/></svg>';
    const titleText = document.createElement('span');
    title.append(titleText);
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'button button-primary';
    head.append(title, button);
    const hint = document.createElement('p');
    hint.className = 'ai-note-hint';
    const body = document.createElement('div');
    body.className = 'ai-note-body';
    body.setAttribute('aria-live', 'polite');
    const meta = document.createElement('p');
    meta.className = 'ai-note-meta';
    panel.append(head, hint, body, meta);
    if (page.inside) anchor.append(panel); else anchor.after(panel);

    const label = () => {
      titleText.textContent = t('AI nhận xét', 'AI notes');
      if (!button.disabled) button.textContent = t('Nhận xét kết quả', 'Explain results');
      hint.textContent = t('Đọc các số đang hiển thị, kiểm tra theo công thức và gợi ý thử nghiệm tiếp theo. Khi đã đăng nhập, GLM viết thêm nhận xét. AI có thể sai: luôn đối chiếu với số liệu.',
        'Reads the figures on screen, checks them with formulas and suggests a next experiment. When signed in, GLM adds a written note. AI can be wrong: always check against the numbers.');
    };
    label();
    $('language-select')?.addEventListener('change', label);

    const list = lines => {
      const ul = document.createElement('ul');
      for (const line of lines) { const li = document.createElement('li'); li.textContent = line; ul.append(li); }
      return ul;
    };
    const paragraphs = text => {
      const nodes = [];
      let bullets = [];
      const flush = () => { if (bullets.length) { nodes.push(list(bullets)); bullets = []; } };
      for (const raw of text.split(/\n+/)) {
        const line = raw.trim().replace(/\*\*/g, '');
        if (!line) continue;
        const bullet = line.match(/^(?:[•*-]|\d+[.)])\s+(.*)$/);
        if (bullet) bullets.push(bullet[1]);
        else { flush(); const p = document.createElement('p'); p.textContent = line; nodes.push(p); }
      }
      flush();
      return nodes;
    };

    button.addEventListener('click', async () => {
      const payload = page.payload();
      if (!payload) {
        body.replaceChildren(Object.assign(document.createElement('p'), {
          textContent: t('Chưa có kết quả để nhận xét. Hãy chạy mô phỏng, tìm đường hoặc chạy thuật toán trước.',
            'No results to explain yet. Run a simulation, a route search or an algorithm first.'),
        }));
        return;
      }
      button.disabled = true;
      button.textContent = t('Đang phân tích…', 'Analysing…');
      body.replaceChildren();
      meta.textContent = '';
      try {
        const data = await sendJson('./api/ai/insight', { ...payload, lang: en() ? 'en' : 'vi' });
        const nodes = paragraphs(data.answer || '');
        const local = (data.model || '').includes('cục bộ');
        if (!local && Array.isArray(data.checks) && data.checks.length) {
          const h = document.createElement('h3');
          h.textContent = t('Kiểm tra theo công thức', 'Formula checks');
          nodes.push(h, list(data.checks));
        }
        body.replaceChildren(...nodes);
        meta.textContent = [t('Nguồn: ', 'Source: ') + (data.model || '—'), data.notice].filter(Boolean).join(' · ');
      } catch (error) {
        body.replaceChildren(Object.assign(document.createElement('p'), { textContent: error.message }));
      } finally {
        button.disabled = false;
        button.textContent = t('Nhận xét kết quả', 'Explain results');
      }
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', build); else build();
})();
