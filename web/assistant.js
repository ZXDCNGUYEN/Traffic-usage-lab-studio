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
  askButton.disabled = !account.user;
  byId("assistant-login").hidden = Boolean(account.user);
  assistantStatus.textContent = state.geminiConfigured
    ? "Đã cấu hình Gemini · " + state.model
    : "Đang dùng diễn giải cục bộ. Chạy py server.py --gemini-key để kết nối Gemini khi có Internet.";
}).catch(error => { assistantStatus.textContent = error.message; });

assistantForm.addEventListener("submit", async event => {
  event.preventDefault();
  const text = question.value.trim();
  if (!text || askButton.disabled) return;
  askButton.disabled = true;
  question.value = "";
  message("user",text);
  assistantStatus.textContent = "Đang trả lời…";
  try {
    const comparison = comparePlace.value.trim();
    const data = await sendJson("./api/assistant",{
      question:text, location:assistantPlace.value, history, comparePlace:comparison,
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
