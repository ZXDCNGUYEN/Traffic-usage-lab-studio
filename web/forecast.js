"use strict";

const form = byId("forecast-form");
const place = byId("forecast-location");
const time = byId("forecast-time");
const submit = byId("forecast-submit");
const forecastStatus = byId("forecast-status");
const result = byId("forecast-result");
const empty = byId("forecast-empty");
let requestNumber = 0;

function timeLabel(timestamp) {
  const [date, rest] = timestamp.split("T");
  return rest.slice(0, 5) + " · " + date.split("-").reverse().join("/");
}

function hideResult() {
  result.hidden = true;
  empty.hidden = false;
}

async function loadTimes() {
  const request = ++requestNumber;
  hideResult();
  submit.disabled = time.disabled = true;
  time.replaceChildren(new Option("Đang đọc dữ liệu…", ""));
  forecastStatus.textContent = "";
  try {
    const query = new URLSearchParams({ location: place.value });
    const data = await getJson("./api/observations?" + query);
    if (request !== requestNumber) return;
    time.replaceChildren(...data.times.map(value => new Option(timeLabel(value), value)));
    submit.disabled = time.disabled = data.times.length === 0;
  } catch (error) {
    if (request !== requestNumber) return;
    time.replaceChildren(new Option("Chưa có mốc quan sát", ""));
    forecastStatus.textContent = error.message;
  }
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  const request = ++requestNumber;
  const query = new URLSearchParams({ location: place.value, time: time.value });
  const name = place.selectedOptions[0].textContent;
  submit.disabled = true;
  hideResult();
  forecastStatus.textContent = "Đang chạy mô hình…";
  try {
    const data = await getJson("./api/forecast?" + query);
    if (request !== requestNumber) return;
    byId("probability").textContent = formatPercent.format(data.probability);
    byId("forecast-context").textContent = [name, timeLabel(data.timestamp), data.source].filter(Boolean).join(" · ");
    const { observation, evaluation } = data;
    const { target } = data;
    byId("forecast-target").textContent = (target.label || target.column) + " " + target.operator + " "
      + formatNumber.format(target.threshold) + (target.unit ? " " + target.unit : "")
      + " trong " + target.horizonMinutes + " phút kế tiếp.";
    showFacts(byId("forecast-metrics"), Object.entries(observation)
      .map(([field, value]) => [field, formatNumber.format(value)]));
    byId("forecast-evaluation").textContent = evaluation.algorithm + " · " + evaluation.trainSamples + " mẫu học và " + evaluation.testSamples
      + " mẫu kiểm tra theo ngày · Balanced accuracy " + formatPercent.format(evaluation.balancedAccuracy)
      + " · Mốc so sánh theo giá trị hiện tại " + formatPercent.format(evaluation.baseline) + ".";
    result.hidden = false;
    empty.hidden = true;
    forecastStatus.textContent = "";
  } catch (error) {
    if (request === requestNumber) forecastStatus.textContent = error.message;
  } finally {
    if (request === requestNumber) submit.disabled = false;
  }
});
place.addEventListener("change", loadTimes);
time.addEventListener("change", () => {
  requestNumber++;
  hideResult();
  submit.disabled = false;
  forecastStatus.textContent = "";
});
getJson("./locations.json").then(({ locations }) => {
  if (!locations.length) {
    place.replaceChildren(new Option("Chưa có vị trí", ""));
    time.replaceChildren(new Option("Chưa có mốc quan sát", ""));
    forecastStatus.textContent = "Trang dự báo sẽ hoạt động khi có vị trí, dữ liệu quan sát và cấu hình mục tiêu.";
    return;
  }
  fillLocations(place, locations);
  place.disabled = false;
  return loadTimes();
}).catch(error => { forecastStatus.textContent = error.message; });
