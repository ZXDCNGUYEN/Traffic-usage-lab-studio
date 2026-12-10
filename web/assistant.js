"use strict";
/* Traffic Copilot — chat UI (conversations, settings, voice). Talks to /api/assistant.
   Model text is rendered with DOM nodes/textContent only; nothing from the model becomes HTML. */
(() => {
  const $ = id => document.getElementById(id);
  const en = () => document.documentElement.lang === "en";
  const t = (vi, eng) => en() ? eng : vi;
  // Inline paths (same as brand/icons.svg) so icons never depend on loading the sprite.
  const ICONS = {
    check: "<path d=\"M5 12.5l4.5 4.5L19 7.5\"/>",
    close: "<path d=\"M6 6l12 12M18 6L6 18\"/>",
    copy: "<rect x=\"9\" y=\"9\" width=\"11\" height=\"11\" rx=\"2\"/><path d=\"M5 15V6a2 2 0 0 1 2-2h8\"/>",
    spark: "<path d=\"M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z\"/><path d=\"M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z\"/>",
    trash: "<path d=\"M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3\"/>",
    speaker: "<path d=\"M4 9v6h4l5 4V5L8 9z\"/><path d=\"M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12\"/>",
    refresh: "<path d=\"M20 11a8 8 0 1 0-2.3 5.7\"/><path d=\"M20 4v7h-7\"/>",
  };
  const icon = name => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${ICONS[name]}</svg>`;
  const CHATS = "traffic-copilot-chats", SETTINGS = "traffic-copilot-settings";
  const store = {
    get(key, fallback) { try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; } },
    set(key, value) { try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* storage full or blocked */ } },
    drop(key) { try { localStorage.removeItem(key); } catch { /* ignore */ } },
  };

  const form = $("assistant-form"), question = $("question"), ask = $("ask"), log = $("chat-log");
  const scroller = $("chat-scroll"), empty = $("chat-empty"), list = $("chat-list"), status = $("assistant-status");
  const place = $("assistant-location"), comparePlace = $("compare-place"), dialog = $("settings-dialog");
  const query = new URLSearchParams(location.search);
  const compareStart = query.get("start") || "", compareEnd = query.get("end") || "";
  const initialComparison = query.get("compare") || placeFromUrl() || "";
  const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;

  const settings = Object.assign({ style: "balanced", lang: "auto", size: "md", enter: true, speak: false, save: true }, store.get(SETTINGS, {}));
  let chats = settings.save ? store.get(CHATS, []).filter(c => c && Array.isArray(c.messages)).slice(0, 40) : [];
  let active = null, busy = false, offline = false, activeSpeech = null, placeNames = {};

  /* Fit the app to the space under the (variable-height) site header. */
  const header = document.querySelector(".header");
  const fit = () => document.documentElement.style.setProperty("--hdr", (header?.offsetHeight || 66) + "px");
  fit();
  if (header && "ResizeObserver" in window) new ResizeObserver(fit).observe(header);

  /* ---------- conversations ---------- */
  const newId = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
  const current = () => chats.find(c => c.id === active);
  const persist = () => { if (settings.save) store.set(CHATS, chats.slice(0, 40)); };
  function startChat() {
    active = null;
    render();
    question.focus();
  }
  function ensureChat(firstText) {
    let chat = current();
    if (!chat) {
      chat = { id: newId(), title: firstText.slice(0, 60), messages: [], updated: Date.now() };
      chats.unshift(chat);
      active = chat.id;
    }
    return chat;
  }

  function renderList() {
    list.replaceChildren(...chats.map(chat => {
      const li = document.createElement("li");
      const open = document.createElement("button");
      open.type = "button";
      open.className = "side-chat";
      open.textContent = chat.title || t("Cuộc trò chuyện", "Conversation");
      if (chat.id === active) open.setAttribute("aria-current", "true");
      open.addEventListener("click", () => { active = chat.id; render(); closeSide(); });
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "side-remove";
      remove.innerHTML = icon("trash");
      remove.setAttribute("aria-label", t("Xoá: ", "Delete: ") + (chat.title || ""));
      remove.addEventListener("click", () => {
        chats = chats.filter(c => c.id !== chat.id);
        if (active === chat.id) active = null;
        persist();
        render();
      });
      li.append(open, remove);
      return li;
    }));
    $("chat-list-empty").hidden = chats.length > 0;
  }

  /* ---------- message rendering (markdown-lite, DOM only) ---------- */
  function inline(text) {
    const frag = document.createDocumentFragment();
    text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).forEach(part => {
      if (!part) return;
      if (/^\*\*[^*]+\*\*$/.test(part)) { const b = document.createElement("strong"); b.textContent = part.slice(2, -2); frag.append(b); }
      else if (/^`[^`]+`$/.test(part)) { const c = document.createElement("code"); c.textContent = part.slice(1, -1); frag.append(c); }
      else frag.append(part);
    });
    return frag;
  }
  function richText(text) {
    const wrap = document.createElement("div");
    wrap.className = "msg-text";
    let listEl = null, listKind = "";
    for (const raw of String(text).split("\n")) {
      const line = raw.trim();
      const bullet = line.match(/^[•*-]\s+(.*)$/), numbered = line.match(/^\d+[.)]\s+(.*)$/);
      const heading = line.match(/^#{1,4}\s+(.*)$/);
      if (bullet || numbered) {
        const kind = bullet ? "ul" : "ol";
        if (!listEl || listKind !== kind) { listEl = document.createElement(kind); listKind = kind; wrap.append(listEl); }
        const li = document.createElement("li");
        li.append(inline((bullet || numbered)[1]));
        listEl.append(li);
        continue;
      }
      listEl = null;
      if (!line) continue;
      const node = document.createElement(heading ? "h3" : "p");
      node.append(inline(heading ? heading[1] : line));
      wrap.append(node);
    }
    return wrap;
  }

  function speak(text) {
    if (!("speechSynthesis" in window)) { status.textContent = t("Thiết bị không hỗ trợ đọc.", "This device cannot read aloud."); return; }
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = /[ăâđêôơư]/i.test(text) ? "vi-VN" : "en-US";
    speechSynthesis.cancel();
    speechSynthesis.speak(utterance);
  }

  function actionButton(name, label, handler) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "msg-action";
    button.innerHTML = icon(name);
    button.setAttribute("aria-label", label);
    button.title = label;
    button.addEventListener("click", () => handler(button));
    return button;
  }

  function messageNode(message, isLast) {
    const row = document.createElement("article");
    row.className = "msg " + (message.role === "user" ? "msg-user" : "msg-model");
    if (message.role === "user") {
      const bubble = document.createElement("div");
      bubble.className = "msg-bubble";
      bubble.textContent = message.text;
      row.append(bubble);
      return row;
    }
    const avatar = document.createElement("span");
    avatar.className = "msg-avatar";
    avatar.innerHTML = icon("spark");
    const body = document.createElement("div");
    body.className = "msg-body";
    body.append(richText(message.text));
    if (message.meta) {
      const meta = document.createElement("p");
      meta.className = "msg-meta";
      meta.textContent = message.meta;
      body.append(meta);
    }
    const actions = document.createElement("div");
    actions.className = "msg-actions";
    actions.append(
      actionButton("copy", t("Sao chép", "Copy"), async button => {
        try {
          await navigator.clipboard.writeText(message.text);
          button.innerHTML = icon("check");
          setTimeout(() => { button.innerHTML = icon("copy"); }, 1400);
        } catch { status.textContent = t("Không sao chép được.", "Could not copy."); }
      }),
      actionButton("speaker", t("Đọc to", "Read aloud"), () => speak(message.text)),
    );
    if (isLast) actions.append(actionButton("refresh", t("Tạo lại câu trả lời", "Regenerate"), regenerate));
    body.append(actions);
    row.append(avatar, body);
    return row;
  }

  function render() {
    const chat = current();
    const messages = chat ? chat.messages : [];
    log.replaceChildren(...messages.map((m, i) => messageNode(m, i === messages.length - 1 && m.role === "model")));
    empty.hidden = messages.length > 0;
    renderList();
    scroller.scrollTop = messages.length ? scroller.scrollHeight : 0;
  }

  function typing() {
    const row = document.createElement("article");
    row.className = "msg msg-model msg-typing";
    row.innerHTML = `<span class="msg-avatar">${icon("spark")}</span><div class="msg-body"><span class="dots" aria-label="${t("Đang trả lời", "Answering")}"><i></i><i></i><i></i></span></div>`;
    log.append(row);
    empty.hidden = true;
    scroller.scrollTop = scroller.scrollHeight;
    return row;
  }

  /* ---------- sending ---------- */
  const ROUTES = { "mở bản đồ": "map.html", "mở bản đồ đà nẵng": "map.html?place=dn-rong", "mở bản đồ hà nội": "map.html?place=hn-nhattan",
    "mở thư viện": "statistics.html", "mở thống kê": "analytics.html", "mở workspace": "workspace.html", "mở trợ giúp": "help.html",
    "chạy thuật toán dijkstra": "graph.html", "chỉ đường": "route.html", "tìm đường": "route.html", "mở chỉ đường": "route.html",
    "mở mô phỏng": "twin.html", "tạo báo cáo giao thông": "ultimate.html", "open map": "map.html", "open library": "statistics.html",
    "open simulation": "twin.html", "find route": "route.html" };

  function instruction() {
    const parts = [];
    if (settings.style === "short") parts.push(t("Trả lời ngắn gọn, tối đa 5 câu.", "Answer briefly, at most 5 sentences."));
    if (settings.style === "detailed") parts.push(t("Trả lời chi tiết, có tiêu đề và gạch đầu dòng.", "Answer in detail with headings and bullet points."));
    const lang = settings.lang === "auto" ? (en() ? "en" : "vi") : settings.lang;
    if (lang === "en") parts.push("Answer in English.");
    return parts.length ? "(" + parts.join(" ") + ") " : "";
  }

  function apiHistory(chat, uptoIndex) {
    const turns = chat.messages.slice(0, uptoIndex).filter(m => m.role === "user" || m.role === "model");
    const pairs = [];
    for (let i = 0; i + 1 < turns.length; i++) {
      if (turns[i].role === "user" && turns[i + 1].role === "model") { pairs.push(turns[i], turns[i + 1]); i++; }
    }
    return pairs.slice(-4).map(m => ({ role: m.role, text: m.text.slice(0, 700) }));
  }

  async function send(text, { regenerateFrom = null } = {}) {
    const cmd = text.toLocaleLowerCase("vi-VN").trim();
    if (!regenerateFrom && Object.hasOwn(ROUTES, cmd)) { location.href = "./" + ROUTES[cmd]; return; }
    if (!regenerateFrom && (cmd === "đọc kết quả cho tôi" || cmd === "read the answer")) {
      const last = current()?.messages.filter(m => m.role === "model").at(-1);
      if (last) speak(last.text); else status.textContent = t("Chưa có câu trả lời để đọc.", "No answer to read yet.");
      return;
    }
    if (busy) return;
    busy = true;
    ask.disabled = true;
    const chat = ensureChat(text);
    if (!regenerateFrom) chat.messages.push({ role: "user", text });
    chat.updated = Date.now();
    render();
    const pending = typing();
    const userIndex = chat.messages.length - 1;
    try {
      const comparison = comparePlace.value.trim();
      const prefix = instruction();
      const data = await sendJson("./api/assistant", {
        question: (prefix + text).slice(0, 1200),
        location: place.disabled ? "" : place.value,
        history: apiHistory(chat, userIndex),
        comparePlace: comparison,
        start: comparison === initialComparison ? compareStart : "",
        end: comparison === initialComparison ? compareEnd : "",
      });
      const meta = [data.model, data.location ? (placeNames[data.location] || data.location) : "", data.usedComparison ? t("Đối chiếu từ thư viện", "Library comparison") : "", data.notice].filter(Boolean).join(" · ");
      chat.messages.push({ role: "model", text: data.answer || "", meta });
      if (settings.speak) speak(data.answer || "");
    } catch (error) {
      chat.messages.push({ role: "model", text: "⚠ " + error.message, meta: t("Lỗi", "Error") });
    } finally {
      pending.remove();
      busy = false;
      ask.disabled = !question.value.trim();
      chat.updated = Date.now();
      chats = [chat, ...chats.filter(c => c.id !== chat.id)];
      persist();
      render();
    }
  }

  function regenerate() {
    const chat = current();
    if (!chat || busy) return;
    if (chat.messages.at(-1)?.role === "model") chat.messages.pop();
    const lastUser = chat.messages.at(-1);
    if (lastUser?.role === "user") send(lastUser.text, { regenerateFrom: true });
  }

  form.addEventListener("submit", event => {
    event.preventDefault();
    const text = question.value.trim();
    if (!text || busy) return;
    question.value = "";
    autosize();
    send(text);
  });
  question.addEventListener("keydown", event => {
    if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
    if (settings.enter || event.ctrlKey || event.metaKey) { event.preventDefault(); form.requestSubmit(); }
  });
  function autosize() {
    question.style.height = "auto";
    question.style.height = Math.min(question.scrollHeight, 220) + "px";
    ask.disabled = busy || !question.value.trim();
  }
  question.addEventListener("input", autosize);
  for (const card of document.querySelectorAll(".suggest")) {
    card.addEventListener("click", () => { question.value = card.dataset.prompt; autosize(); form.requestSubmit(); });
  }

  /* ---------- context chips ---------- */
  function chips() {
    const box = $("composer-context");
    const items = [];
    if (!place.disabled && place.value) items.push(["place", t("Vị trí: ", "Location: ") + (placeNames[place.value] || place.value)]);
    if (comparePlace.value.trim()) items.push(["compare", t("Đối chiếu: ", "Compare: ") + comparePlace.value.trim()]);
    box.replaceChildren(...items.map(([kind, label]) => {
      const chip = document.createElement("span");
      chip.className = "ctx-chip";
      chip.append(label);
      const x = document.createElement("button");
      x.type = "button";
      x.innerHTML = icon("close");
      x.setAttribute("aria-label", t("Bỏ ", "Remove ") + label);
      x.addEventListener("click", () => { if (kind === "place") place.value = ""; else comparePlace.value = ""; chips(); comparisonPeriod(); });
      chip.append(x);
      return chip;
    }));
    box.hidden = !items.length;
    $("composer-hint").textContent = settings.enter ? t("Enter để gửi · Shift + Enter xuống dòng", "Enter to send · Shift + Enter for a new line")
      : t("Ctrl/⌘ + Enter để gửi", "Ctrl/⌘ + Enter to send");
  }
  function comparisonPeriod() {
    const period = $("compare-period");
    period.hidden = !comparePlace.value || comparePlace.value !== initialComparison || (!compareStart && !compareEnd);
    period.textContent = t("Khoảng đối chiếu từ thư viện: ", "Library comparison period: ") + (compareStart || t("mọi ngày", "any date")) + " – " + (compareEnd || t("hiện tại", "now"));
  }
  comparePlace.value = initialComparison;
  comparePlace.addEventListener("input", () => { chips(); comparisonPeriod(); });
  place.addEventListener("change", chips);
  if (query.get("chart") === "1") question.value = "Giải thích số liệu, số mẫu và chênh lệch trong thư viện của đoạn đã chọn; nêu giới hạn dữ liệu.";

  /* ---------- settings dialog ---------- */
  const tabs = [...document.querySelectorAll('.settings-tabs [role="tab"]')];
  function selectTab(tab) {
    for (const other of tabs) {
      const on = other === tab;
      other.setAttribute("aria-selected", String(on));
      other.tabIndex = on ? 0 : -1;
      $(other.getAttribute("aria-controls")).hidden = !on;
    }
  }
  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => selectTab(tab));
    tab.addEventListener("keydown", event => {
      const step = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[event.key];
      if (!step) return;
      event.preventDefault();
      const next = tabs[(index + step + tabs.length) % tabs.length];
      selectTab(next);
      next.focus();
    });
  });
  function openSettings(tabId) {
    if (tabId) selectTab($(tabId));
    dialog.showModal();
  }
  $("open-settings").addEventListener("click", () => openSettings());
  $("open-settings-top").addEventListener("click", () => openSettings());
  $("context-button").addEventListener("click", () => openSettings("tab-context"));
  $("settings-close").addEventListener("click", () => dialog.close());
  dialog.addEventListener("click", event => { if (event.target === dialog) dialog.close(); });

  const controls = { style: $("set-style"), lang: $("set-lang"), size: $("set-size"), enter: $("set-enter"), speak: $("set-speak"), save: $("set-save") };
  function applySettings() {
    $("copilot").dataset.size = settings.size;
    for (const [key, control] of Object.entries(controls)) {
      if (control.type === "checkbox") control.checked = Boolean(settings[key]); else control.value = settings[key];
    }
    chips();
  }
  for (const [key, control] of Object.entries(controls)) {
    control.addEventListener("change", () => {
      settings[key] = control.type === "checkbox" ? control.checked : control.value;
      store.set(SETTINGS, settings);
      if (key === "save") { if (settings.save) persist(); else store.drop(CHATS); }
      applySettings();
    });
  }
  $("chat-clear").addEventListener("click", () => {
    if (!confirm(t("Xoá tất cả cuộc trò chuyện trên thiết bị này?", "Delete all conversations on this device?"))) return;
    chats = [];
    active = null;
    store.drop(CHATS);
    render();
  });
  $("chat-export").addEventListener("click", () => {
    const chat = current();
    if (!chat) { status.textContent = t("Chưa có cuộc trò chuyện để xuất.", "No conversation to export."); return; }
    const text = chat.messages.map(m => (m.role === "user" ? t("Bạn", "You") : "Copilot") + ":\n" + m.text + (m.meta ? "\n[" + m.meta + "]" : "")).join("\n\n");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([text], { type: "text/plain;charset=utf-8" }));
    link.download = "traffic-copilot-" + new Date().toISOString().slice(0, 10) + ".txt";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  });

  /* ---------- sidebar (mobile drawer) ---------- */
  const side = $("copilot-side"), scrim = $("side-scrim"), toggle = $("side-toggle");
  function closeSide() { side.classList.remove("is-open"); scrim.hidden = true; toggle.setAttribute("aria-expanded", "false"); }
  toggle.addEventListener("click", () => {
    const open = !side.classList.contains("is-open");
    side.classList.toggle("is-open", open);
    scrim.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
  });
  scrim.addEventListener("click", closeSide);
  $("chat-new").addEventListener("click", () => { startChat(); closeSide(); });
  $("chat-new-top").addEventListener("click", startChat);

  /* ---------- status ---------- */
  let statusInfo = null;
  function statusLabels() {
    if (!statusInfo) return;
    const { state, account } = statusInfo;
    const active = state.providers || (state.geminiConfigured ? ["Gemini"] : []);
    const label = !account.user ? t("Khách · diễn giải cục bộ", "Guest · local answers")
      : active.length ? active.map(name => name === "GLM" ? "GLM · " + state.glmModel : "Gemini · " + state.model).join(" → ")
      : t("Diễn giải cục bộ", "Local answers");
    $("model-pill").textContent = label;
    $("settings-model").textContent = !account.user
      ? t("Chế độ khách: tra cứu số liệu và lệnh điều hướng cục bộ, không gọi AI bên ngoài.", "Guest mode: local figures and navigation only, no external AI.")
      : active.length ? label + t(" · tự dùng diễn giải cục bộ khi AI bận.", " · falls back to local answers when busy.")
      : t("Chưa cấu hình GLM hoặc Gemini trên máy chủ.", "GLM or Gemini is not configured on the server.");
  }
  Promise.all([getJson("./locations.json"), getJson("./api/status"), getJson("./api/account")]).then(([data, state, account]) => {
    offline = state.offline;
    fillLocations(place, data.locations, t("Câu hỏi chung", "General question"));
    for (const loc of data.locations) placeNames[loc.id] = loc.name;
    place.disabled = false;
    ask.disabled = !question.value.trim();
    $("assistant-login").hidden = Boolean(account.user);
    statusInfo = { state, account };
    statusLabels();
    chips();
  }).catch(error => { $("model-pill").textContent = t("Lỗi kết nối", "Connection error"); status.textContent = error.message; });

  /* ---------- voice input ---------- */
  const voice = $("voice-input"), voiceStatus = $("voice-status");
  if (!Speech) { voice.disabled = true; voice.title = t("Trình duyệt không hỗ trợ nhập giọng nói", "Voice input is not supported"); }
  voice.addEventListener("click", () => {
    if (activeSpeech) { activeSpeech.stop(); return; }
    const speech = new Speech();
    speech.lang = en() ? "en-US" : "vi-VN";
    if (offline) {
      if (!("processLocally" in speech)) { voiceStatus.textContent = t("Trình duyệt chưa có nhận dạng giọng nói offline.", "No offline speech recognition in this browser."); return; }
      speech.processLocally = true;
    }
    speech.onstart = () => { voice.setAttribute("aria-pressed", "true"); voice.classList.add("is-live"); voiceStatus.textContent = t("Đang nghe…", "Listening…"); };
    speech.onresult = event => {
      question.value = [question.value.trim(), event.results[0][0].transcript.trim()].filter(Boolean).join(" ").slice(0, 1200);
      autosize();
      question.focus();
    };
    speech.onerror = () => { voiceStatus.textContent = t("Chưa nhận được giọng nói. Kiểm tra quyền mic.", "No speech received. Check microphone permission."); };
    speech.onend = () => { activeSpeech = null; voice.classList.remove("is-live"); voice.setAttribute("aria-pressed", "false"); };
    try { activeSpeech = speech; speech.start(); } catch { activeSpeech = null; }
  });
  window.addEventListener("pagehide", () => activeSpeech?.abort());

  let shownLang = document.documentElement.lang;
  // The shell re-sets <html lang> after every DOM change: relabel only on a real switch.
  new MutationObserver(() => {
    if (document.documentElement.lang === shownLang) return;
    shownLang = document.documentElement.lang;
    render(); chips(); comparisonPeriod(); statusLabels();
  })
    .observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });
  applySettings();
  comparisonPeriod();
  render();
  autosize();
})();
