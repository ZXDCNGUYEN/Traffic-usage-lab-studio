"use strict";

const byId = id => document.getElementById(id);
const formatNumber = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 1 });
const formatPercent = new Intl.NumberFormat("vi-VN", { style: "percent", maximumFractionDigits: 1 });

async function getJson(url, options) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) {
    if (url.startsWith("./api/") && !data) {
      throw new Error("Hãy chạy server.py và mở trang ở địa chỉ mà terminal hiển thị.");
    }
    throw new Error(data?.error || "Không tải được dữ liệu (HTTP " + response.status + ").");
  }
  return data;
}

function placeFromUrl() {
  return new URLSearchParams(location.search).get("place");
}

function fillLocations(select, locations, includeEmpty = "") {
  const list = locations.map(place => new Option(place.name, place.id));
  if (includeEmpty) list.unshift(new Option(includeEmpty, ""));
  select.replaceChildren(...list);
  const requested = placeFromUrl();
  if (locations.some(place => place.id === requested)) select.value = requested;
}

function showFacts(element, pairs) {
  const rows = pairs.map(([label, value]) => {
    const row = document.createElement("div");
    const term = document.createElement("dt");
    const detail = document.createElement("dd");
    term.textContent = label;
    detail.append(value);
    row.append(term, detail);
    return row;
  });
  element.replaceChildren(...rows);
}

function sendJson(url, data) {
  return getJson(url, {
    method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(data)
  });
}

function tableCell(value) {
  const cell = document.createElement("td");
  if (value instanceof Node) cell.append(value);
  else cell.textContent = value;
  return cell;
}

function dateTime(seconds) {
  return new Intl.DateTimeFormat("vi-VN",{ dateStyle:"short", timeStyle:"short", timeZone:"Asia/Ho_Chi_Minh" })
    .format(new Date(seconds * 1000));
}
