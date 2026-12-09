"use strict";

const assistantForm = byId("assistant-form");
const assistantPlace = byId("assistant-location");
const askButton = byId("ask");
const question = byId("question");
const assistantStatus = byId("assistant-status");
const comparePlace = byId("compare-place");
const log = byId("chat-log");
const voiceButton = byId("voice-input");
const voiceStatus = byId("voice-status");
const query = new URLSearchParams(location.search);
const compareStart = query.get("start") || "";
const compareEnd = query.get("end") || "";
const initialComparison = query.get("compare") || placeFromUrl() || "";
const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
let offline = false;
let history = [];
let activeSpeech = null;
comparePlace.value = initialComparison;
if(query.get("chart")==="1")question.value="Giải thích số liệu, số mẫu và chênh lệch trong thư viện của đoạn đã chọn; nêu giới hạn dữ liệu.";

function comparisonPeriod() {
  const period = byId("compare-period");
  period.hidden = !comparePlace.value || comparePlace.value !== initialComparison || (!compareStart && !compareEnd);
  period.textContent = "Khoảng đối chiếu từ thư viện: " + (compareStart || "mọi ngày") + " – " + (compareEnd || "hiện tại");
}
comparisonPeriod();
comparePlace.addEventListener("input",comparisonPeriod);

function message(role, text, source = "") {
  const bubble = document.createElement("div");
  bubble.className = "chat-message " + role;
  const label = document.createElement("strong");
  label.textContent = role === "user" ? "Bạn" : "Trợ lý";
  const body = document.createElement("p");
  body.textContent = text;
  bubble.append(label, body);
  if (source) {
    const detail = document.createElement("small");
    detail.textContent = source;
    bubble.append(detail);
  }
  log.append(bubble);
  log.scrollTop = log.scrollHeight;
}

Promise.all([getJson("./locations.json"),getJson("./api/status"),getJson("./api/account")]).then(([data,state,account]) => {
  offline = state.offline;
  fillLocations(assistantPlace,data.locations,"Câu hỏi chung");
  assistantPlace.disabled = false;
  askButton.disabled = false;
  byId("assistant-login").hidden = Boolean(account.user);
  const active = state.providers || (state.geminiConfigured ? ["Gemini"] : []);
  assistantStatus.textContent = !account.user ? "Chế độ khách: tra cứu số liệu và lệnh điều hướng cục bộ, không gọi AI bên ngoài." : active.length
    ? "AI: " + active.map(name => name === "GLM" ? "GLM · " + state.glmModel : "Gemini · " + state.model).join(" → ") + " · có diễn giải cục bộ khi bận."
    : "Đang dùng diễn giải cục bộ. Có thể cấu hình GLM hoặc Gemini trên máy chủ.";
}).catch(error => { assistantStatus.textContent = error.message; });

assistantForm.addEventListener("submit", async event => {
  event.preventDefault();
  const text = question.value.trim();
  if (!text) return;
  // Only explicit, allow-listed local navigation. No action inferred from model output.
  const cmd = text.toLocaleLowerCase('vi-VN').trim();
  const routes = {'mở bản đồ':'map.html','mở bản đồ đà nẵng':'map.html?place=dn-rong','mở bản đồ hà nội':'map.html?place=hn-nhattan','mở thư viện':'statistics.html','mở thống kê':'analytics.html','mở workspace':'workspace.html','mở trợ giúp':'help.html','chạy thuật toán dijkstra':'route.html','chỉ đường':'route.html','tìm đường':'route.html','mở chỉ đường':'route.html','mở mô phỏng':'twin.html','tạo báo cáo giao thông':'ultimate.html'};
  if (Object.hasOwn(routes,cmd)) {location.href='./'+routes[cmd];return;}
  if (cmd==='đọc kết quả cho tôi'){const last=history.filter(t=>t.role==='model').at(-1);if(last&&'speechSynthesis'in window){const u=new SpeechSynthesisUtterance(last.text);u.lang='vi-VN';speechSynthesis.cancel();speechSynthesis.speak(u);}else assistantStatus.textContent='Chưa có câu trả lời hoặc thiết bị không hỗ trợ đọc.';return;}
  if (askButton.disabled) return;
  askButton.disabled = true;
  question.value = "";
  message("user",text);
  assistantStatus.textContent = "Đang trả lời…";
  try {
    const comparison = comparePlace.value.trim();
    const data = await sendJson("./api/assistant",{
      question:text, location:assistantPlace.value, history:history.slice(-4).map(turn => ({role:turn.role,text:turn.text.slice(0,700)})), comparePlace:comparison,
      start:comparison === initialComparison ? compareStart : "",
      end:comparison === initialComparison ? compareEnd : ""
    });
    message("model", data.answer, [data.model, data.location, data.usedComparison ? "Đối chiếu từ thư viện" : ""].filter(Boolean).join(" · "));
    history = [...history,{role:"user",text},{role:"model",text:data.answer}].slice(-8);
    assistantStatus.textContent = data.notice || "";
  } catch (error) {
    assistantStatus.textContent = error.message;
    question.value = text;
  } finally {
    askButton.disabled = false;
  }
});

if (!Speech) {
  voiceButton.disabled = true;
  voiceStatus.textContent = "Trình duyệt này không hỗ trợ nhập giọng nói. Bạn có thể gõ tin nhắn.";
}
voiceButton.addEventListener("click", () => {
  if (activeSpeech) { activeSpeech.stop(); return; }
  const speech = new Speech();
  speech.lang = "vi-VN";
  if (offline) {
    if (!("processLocally" in speech)) {
      voiceStatus.textContent = "Trình duyệt chưa có nhận dạng giọng nói offline. Hãy nhập tin nhắn bằng bàn phím.";
      return;
    }
    speech.processLocally = true;
  }
  speech.onstart = () => {
    voiceButton.setAttribute("aria-pressed","true");
    voiceButton.textContent = "Dừng mic";
    voiceStatus.textContent = "Đang nghe…";
  };
  speech.onresult = event => {
    const words = event.results[0][0].transcript;
    question.value = [question.value.trim(),words.trim()].filter(Boolean).join(" ").slice(0,1200);
    voiceStatus.textContent = "Bạn có thể sửa nội dung trước khi gửi.";
    question.focus();
  };
  speech.onerror = () => {
    voiceStatus.textContent = "Chưa nhận được giọng nói. Kiểm tra quyền mic hoặc nhập tin nhắn bằng bàn phím.";
  };
  speech.onend = () => {
    activeSpeech = null;
    voiceButton.textContent = "Dùng mic";
    voiceButton.setAttribute("aria-pressed","false");
  };
  try {
    activeSpeech = speech;
    speech.start();
  } catch {
    activeSpeech = null;
    voiceStatus.textContent = "Chưa bật được mic. Bạn có thể nhập tin nhắn bằng bàn phím.";
  }
});
window.addEventListener("pagehide", () => activeSpeech?.abort());
