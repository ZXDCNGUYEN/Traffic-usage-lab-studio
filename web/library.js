"use strict";

const params = new URLSearchParams(location.search);
const place = byId("filter-place");
const start = byId("filter-start");
const end = byId("filter-end");
const libraryStatus = byId("library-status");
const refForm = byId("reference-form");
const referenceKind = byId("ref-kind");
const referenceMetric = byId("ref-metric");
const referenceValue = byId("ref-value");
const refSave = byId("ref-save");
const filterRun = byId("filter-run");
const labels = {background:"Dữ liệu nền", internet:"Nguồn Internet", camera:"Camera", iot:"Thiết bị IoT"};
const metricNumber = new Intl.NumberFormat("vi-VN",{ maximumFractionDigits: 5 });

place.value = params.get("place") || "";

function makeRecord(entry, metrics) {
  const item = document.createElement("li");
  const title = document.createElement("strong");
  title.textContent = entry.title;
  const description = document.createElement("span");
  description.className = "muted";
  const measured = entry.metric ? " · " + metricNumber.format(entry.value) + " " + metrics[entry.metric].unit : "";
  description.textContent = [labels[entry.kind],entry.location,dateTime(entry.observedAt)].join(" · ") + measured;
  item.append(title,description);
  if (entry.note) {
    const note = document.createElement("span");
    note.className = "reference-note";
    note.textContent = entry.note;
    item.append(note);
  }
  if (entry.url) {
    const link = document.createElement("a");
    link.className = "account-link";
    link.href = entry.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = "Mở nguồn";
    item.append(link);
  }
  return item;
}

function renderSummary(averages, filters) {
  const message = byId("comparison-message");
  const table = byId("comparison-table");
  const values = Object.values(averages);
  const link = byId("library-assistant");
  link.hidden = values.length === 0;
  link.href = "./assistant.html?" + new URLSearchParams({
    compare:filters.get("location"),start:filters.get("start"),end:filters.get("end")
  });
  table.hidden = !values.length;
  message.textContent = values.length ? "Trung bình theo từng chỉ số, đơn vị và nhóm nguồn." : filters.get("location")
    ? "Chưa có số đo trong khoảng đã chọn." : "Nhập vị trí để tính trung bình theo chỉ số.";

  const mean = (value, unit) => value
    ? metricNumber.format(value.mean) + " " + unit + " · " + value.samples + " mẫu" : "—";
  const rows = values.map(item => {
    const row = document.createElement("tr");
    const diff = typeof item.difference === "number"
      ? (item.difference > 0 ? "+" : "") + metricNumber.format(item.difference) + " " + item.unit : "—";
    row.append(...[item.label,mean(item.reference,item.unit),mean(item.observed,item.unit),diff].map(tableCell));
    return row;
  });
  byId("comparison-rows").replaceChildren(...rows);
}

async function loadLibrary() {
  filterRun.disabled = true;
  libraryStatus.textContent = "Đang đọc thư viện…";
  try {
    const filters = new URLSearchParams({location:place.value.trim(),start:start.value,end:end.value});
    const data = await getJson("./api/library?" + filters);
    if (!referenceMetric.options.length) {
      referenceMetric.append(new Option("Ghi chú hoặc tài liệu",""),
        ...Object.entries(data.metrics).map(([key,metric])=>new Option(metric.label + " · " + metric.unit,key)));
    }
    byId("library-entries").replaceChildren(...data.entries.map(entry=>makeRecord(entry,data.metrics)));
    renderSummary(data.averages, filters);
    libraryStatus.textContent = data.entries.length ? "" : "Chưa có bản ghi trong phạm vi đang xem.";
  } catch (error) {
    libraryStatus.textContent = error.message;
  } finally {
    filterRun.disabled = false;
  }
}

byId("library-filter").addEventListener("submit", event => { event.preventDefault(); loadLibrary(); });
referenceKind.addEventListener("change", () => { byId("ref-url").required = referenceKind.value === "internet"; });
referenceMetric.addEventListener("change", () => {
  referenceValue.disabled = !referenceMetric.value;
  referenceValue.required = Boolean(referenceMetric.value);
});
byId("ref-import").addEventListener("click", async () => {
  const button = byId("ref-import");
  try {
    const url = new URL(byId("ref-url").value);
    if (url.protocol !== "https:" || url.username || url.password ||
        url.hostname === "localhost" || url.hostname.endsWith(".local")) {
      throw new Error("Nhập URL HTTPS của nguồn JSON công khai.");
    }
    button.disabled = true;
    const response = await fetch(url, {
      credentials:"omit", redirect:"error", mode:"cors", signal:AbortSignal.timeout(10000)
    });
    if (!response.ok || !response.headers.get("content-type")?.includes("json")) {
      throw new Error("URL cần trả về một bản ghi JSON công khai.");
    }
    const entry = await response.json();
    if (!entry || typeof entry.title !== "string" || typeof entry.location !== "string") {
      throw new Error("JSON cần có title và location. Xem mẫu trong README.");
    }
    referenceKind.value = "internet";
    byId("ref-url").required = true;
    byId("ref-place").value = entry.location.slice(0,100);
    byId("ref-title").value = entry.title.slice(0,150);
    byId("ref-note").value = typeof entry.note === "string" ? entry.note.slice(0,1500) : "";
    byId("ref-date").value = /^\d{4}-\d{2}-\d{2}$/.test(entry.date) ? entry.date : "";
    referenceMetric.value = Array.from(referenceMetric.options).some(option=>option.value===entry.metric) ? entry.metric : "";
    referenceValue.disabled = !referenceMetric.value;
    referenceValue.required = Boolean(referenceMetric.value);
    referenceValue.value = Number.isFinite(entry.value) ? entry.value : "";
    libraryStatus.textContent = "Đã đọc JSON. Kiểm tra nội dung rồi bấm Lưu vào thư viện.";
  } catch (error) {
    libraryStatus.textContent = error.message === "Failed to fetch"
      ? "Chưa đọc được nguồn Internet. Máy chủ nguồn cần cho phép CORS. Bạn có thể nhập dữ liệu và giữ URL nguồn."
      : error.message;
  } finally {
    button.disabled = false;
  }
});
refForm.addEventListener("submit", async event => {
  event.preventDefault();
  refSave.disabled = true;
  try {
    const chosenPlace = byId("ref-place").value;
    await sendJson("./api/library", {
      kind:referenceKind.value, location:chosenPlace, title:byId("ref-title").value, url:byId("ref-url").value,
      note:byId("ref-note").value,date:byId("ref-date").value,metric:referenceMetric.value,
      value:referenceMetric.value ? Number(referenceValue.value) : null
    });
    refForm.reset();
    referenceValue.disabled = true;
    referenceValue.required = byId("ref-url").required = false;
    place.value = chosenPlace;
    start.value = end.value = "";
    await loadLibrary();
    libraryStatus.textContent = "Đã lưu vào thư viện.";
  } catch (error) {
    libraryStatus.textContent = error.message;
  } finally {
    refSave.disabled = false;
  }
});

getJson("./api/account").then(data => {
  if (!data.user) {
    byId("library-login").hidden = false;
    libraryStatus.textContent = "Chế độ khách: chỉ xem dữ liệu tham chiếu công khai.";
  }
  byId("library-content").hidden = false;
  byId("reference-panel").hidden = !data.user?.isAdmin;
  byId("ref-place").value = place.value;
  return loadLibrary();
}).catch(error => { libraryStatus.textContent = error.message; });
