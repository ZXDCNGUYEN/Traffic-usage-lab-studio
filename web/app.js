"use strict";

const dateSelect = document.getElementById("date");
const windowSelect = document.getElementById("window");
const scenarioSelect = document.getElementById("scenario");
const playButton = document.getElementById("play");
const seek = document.getElementById("seek");
const status = document.getElementById("data-status");
const chart = document.getElementById("volume-chart");
const signal = document.getElementById("signal");
const number = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 1 });

let days = [];
let scenarioLabels = {};
let dataSource = "";
let frames = [];
let bars = [];
let index = 0;
let timer = null;

function show(id, value) {
  document.getElementById(id).textContent = value;
}

function options(select, values, label) {
  select.replaceChildren(...values.map((value, position) => new Option(label(value), position)));
}

function dateLabel(date) {
  return date.split("-").reverse().join("/");
}

function stopPlayback() {
  clearInterval(timer);
  timer = null;
  playButton.textContent = "Phát lại";
}

function selectDay() {
  options(windowSelect, days[Number(dateSelect.value)].windows, window => window.label);
  selectWindow();
}

function selectWindow() {
  const day = days[Number(dateSelect.value)];
  const window = day.windows[Number(windowSelect.value)];
  const keys = Object.keys(window.scenarios).filter(key => window.scenarios[key].length);
  scenarioSelect.replaceChildren(...keys.map(key => new Option(scenarioLabels[key] || key, key)));
  selectRun();
}

function selectRun() {
  stopPlayback();
  const day = days[Number(dateSelect.value)];
  const window = day.windows[Number(windowSelect.value)];
  frames = window.scenarios[scenarioSelect.value];
  seek.max = frames.length - 1;

  const total = frames.reduce((sum, frame) => sum + frame.vehicleCount, 0);
  const measured = frames.filter(frame => Number.isFinite(frame.avgSpeedKmh));
  const speedSum = measured.reduce((sum, frame) => sum + frame.avgSpeedKmh * frame.vehicleCount, 0);
  const measuredCount = measured.reduce((sum, frame) => sum + frame.vehicleCount, 0);
  const queues = frames.map(frame => frame.queueLengthM).filter(Number.isFinite);
  show("total-count", number.format(total));
  show("avg-speed", measuredCount ? number.format(speedSum / measuredCount) + " km/h" : "—");
  show("peak-queue", queues.length ? number.format(Math.max(...queues)) + " m" : "—");
  show("first-time", frames[0].time);
  show("last-time", frames.at(-1).time);
  show("frame-count", frames.length + " mốc");

  const maxCount = Math.max(1, ...frames.map(frame => frame.vehicleCount));
  bars = frames.map(frame => {
    const bar = document.createElement("div");
    bar.className = "bar";
    bar.style.setProperty("--height", (frame.vehicleCount / maxCount * 100) + "%");
    bar.title = frame.time + " · " + frame.vehicleCount + " xe";
    return bar;
  });
  chart.replaceChildren(...bars);
  seek.disabled = frames.length < 2;
  playButton.disabled = frames.length < 2;
  status.textContent = [dataSource, dateLabel(day.date), window.label].filter(Boolean).join(" · ");
  renderFrame(0);
}

function renderFrame(position) {
  index = position;
  const frame = frames[index];
  seek.value = index;
  seek.setAttribute("aria-valuetext", frame.time + ", " + frame.vehicleCount + " xe qua trong phút");
  bars.forEach((bar, barIndex) => bar.classList.toggle("active", index === barIndex));
  show("current-time", frame.time);
  show("speed-limit", Number.isFinite(frame.speedLimitKmh) ? number.format(frame.speedLimitKmh) + " km/h" : "—");
  show("current-queue", Number.isFinite(frame.queueLengthM) ? number.format(frame.queueLengthM) + " m" : "—");
  signal.dataset.warning = frame.warning ? "on" : "off";
  show("warning-text", frame.warning === true ? (frame.warningText || "Biển cảnh báo đang bật") : frame.warning === false ? "Biển cảnh báo đang tắt" : "Chưa có dữ liệu biển báo");
  show("control-reason", frame.reason || "");
}

function togglePlayback() {
  if (timer !== null) {
    stopPlayback();
    return;
  }
  if (index === frames.length - 1) renderFrame(0);
  playButton.textContent = "Tạm dừng";
  timer = setInterval(() => {
    renderFrame(index + 1);
    if (index === frames.length - 1) stopPlayback();
  }, 750);
}

async function loadDemo() {
  try {
    const response = await fetch("./simulation.json");
    if (!response.ok) throw new Error("HTTP " + response.status);
    const data = await response.json();
    scenarioLabels = data.scenarios || {};
    dataSource = data.source || "";
    days = data.days.map(day => ({
      ...day,
      windows: day.windows.filter(window => Object.values(window.scenarios).some(run => run.length))
    })).filter(day => day.windows.length);
    if (!days.length) {
      status.textContent = "Chưa có dữ liệu phát lại. Thêm kịch bản vào simulation.json khi bạn có số liệu.";
      return;
    }
    options(dateSelect, days, day => dateLabel(day.date));
    selectDay();
    dateSelect.disabled = false;
    windowSelect.disabled = false;
    scenarioSelect.disabled = false;
  } catch (error) {
    status.dataset.error = "";
    status.textContent = "Không đọc được simulation.json (" + error.message + "). Mở index.html qua Live Server để chạy thử.";
  }
}

dateSelect.addEventListener("change", selectDay);
windowSelect.addEventListener("change", selectWindow);
scenarioSelect.addEventListener("change", selectRun);
playButton.addEventListener("click", togglePlayback);
seek.addEventListener("input", () => {
  stopPlayback();
  renderFrame(Number(seek.value));
});

loadDemo();
