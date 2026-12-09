"use strict";

const area = byId("area");
const placeList = byId("location-list");
const previous = byId("previous-location");
const next = byId("next-location");
const playlist = byId("play-locations");
const message = byId("map-message");
let catalog;
let locations = [];
let buttons = [];
let markers = [];
let active = 0;
let loop = null;
let map;
let overlays;

function stopPlaylist() {
  clearInterval(loop);
  loop = null;
  playlist.textContent = "Phát danh sách";
  playlist.setAttribute("aria-pressed", "false");
}

function move(offset) {
  if (locations.length) showPlace((active + offset + locations.length) % locations.length);
}

async function loadMapAssets() {
  const styles = document.createElement("link");
  styles.rel = "stylesheet";
  styles.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
  styles.integrity = "sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=";
  styles.crossOrigin = "anonymous";
  document.head.append(styles);

  await new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
    script.integrity = "sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=";
    script.crossOrigin = "anonymous";
    script.onload = resolve;
    script.onerror = () => reject(new Error("Bản đồ nền chưa tải được. Bạn vẫn có thể xem hồ sơ trong danh sách."));
    document.head.append(script);
  });
}

function openMap() {
  if (!window.L) {
    message.textContent = "Không tải được bản đồ nền. Bạn vẫn có thể chọn vị trí từ danh sách bên cạnh.";
    return;
  }
  delete byId("geo-map").dataset.empty;
  map = L.map("geo-map", { scrollWheelZoom: false });
  overlays = L.layerGroup().addTo(map);
  const tiles = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  }).addTo(map);
  tiles.on("tileload", () => { message.hidden = true; });
  tiles.on("tileerror", () => {
    message.hidden = false;
    message.textContent = "Một phần bản đồ nền chưa tải được.";
  });
}

function showArea(id, requestedPlace) {
  stopPlaylist();
  const region = catalog.areas.find(item => item.id === id);
  locations = catalog.locations.filter(place => place.area === id);
  byId("coverage").textContent = region.description || "";
  byId("location-count").textContent = locations.length + " điểm";
  buttons = locations.map((place, index) => {
    const button = document.createElement("button");
    const name = document.createElement("strong");
    const kind = document.createElement("small");
    button.type = "button";
    button.className = "location-choice";
    name.textContent = place.name;
    kind.textContent = place.kind;
    button.append(name, kind);
    button.addEventListener("click", () => { stopPlaylist(); showPlace(index); });
    return button;
  });
  placeList.replaceChildren(...buttons);
  previous.disabled = next.disabled = playlist.disabled = locations.length < 2;
  if (map) {
    overlays.clearLayers();
    L.rectangle(region.bounds, { color: "#1846be", weight: 1.5, fillOpacity: 0.04, interactive: false }).addTo(overlays);
    markers = locations.map((place, index) => {
      const marker = L.circleMarker([place.latitude, place.longitude], {
        radius: 8, fillColor: "#1846be", color: "#fff", weight: 2, fillOpacity: 1,
      }).addTo(overlays);
      marker.on("click", () => { stopPlaylist(); showPlace(index); });
      return marker;
    });
    map.fitBounds(region.bounds, { padding: [18, 18] });
  }
  byId("location-detail").hidden = locations.length === 0;
  if (locations.length) showPlace(Math.max(0, locations.findIndex(place => place.id === requestedPlace)));
}

function showPlace(index) {
  active = index;
  const place = locations[index];
  buttons.forEach((button, position) => button.setAttribute("aria-pressed", String(position === index)));
  markers.forEach((marker, position) => {
    marker.setStyle({ fillColor: position === index ? "#e47819" : "#1846be" });
    marker.setRadius(position === index ? 11 : 8);
  });
  byId("location-title").textContent = place.name;
  byId("location-kind").textContent = place.kind;
  byId("location-summary").textContent = place.summary;
  const coord = document.createElement("a");
  coord.href = "https://www.openstreetmap.org/?mlat=" + place.latitude + "&mlon=" + place.longitude + "#map=17/" + place.latitude + "/" + place.longitude;
  coord.textContent = place.latitude.toFixed(4) + ", " + place.longitude.toFixed(4);
  coord.target = "_blank";
  coord.rel = "noopener";
  const source = document.createElement("a");
  if (place.source) { source.href=place.source; source.textContent="Xem tài liệu tham khảo"; source.target="_blank"; source.rel="noopener noreferrer"; }
  showFacts(byId("location-facts"), [
    ["Vị trí tham chiếu (gần đúng)", coord],
    ["Nguồn hồ sơ", place.source ? source : "Chưa có nguồn chi tiết"],
    ["Hướng theo dõi", place.directions],
    ["Chỉ số cần quan sát", place.watch],
    ["Yếu tố môi trường", place.environment]
  ].filter(([, value]) => value));
  for (const [id, page] of [["route", "route"], ["forecast", "forecast"], ["camera", "camera"], ["assistant", "assistant"]]) {
    byId("location-" + id).href = "./" + page + ".html?place=" + encodeURIComponent(place.id);
  }
}

area.addEventListener("change", () => showArea(area.value));
previous.addEventListener("click", () => { stopPlaylist(); move(-1); });
next.addEventListener("click", () => { stopPlaylist(); move(1); });
playlist.addEventListener("click", () => {
  if (loop !== null) { stopPlaylist(); return; }
  playlist.textContent = "Dừng danh sách";
  playlist.setAttribute("aria-pressed", "true");
  loop = setInterval(() => move(1), 5500);
});
window.addEventListener("pagehide", stopPlaylist);

getJson("./locations.json").then(data => {
  catalog = data;
  if (!data.areas.length) {
    area.replaceChildren(new Option("Chưa có khu vực", ""));
    byId("location-count").textContent = "0 điểm";
    message.textContent = "Chưa có khu vực. Danh sách sẽ xuất hiện khi bạn thêm dữ liệu vị trí.";
    return;
  }
  area.replaceChildren(...data.areas.map(region => new Option(region.name, region.id)));
  area.disabled = false;
  const requested = placeFromUrl();
  const place = data.locations.find(item => item.id === requested);
  if (place) area.value = place.area;
  showArea(area.value, requested);
  return getJson("./api/status").then(state => {
    if (state.offline || navigator.onLine === false) {
      message.textContent = "Bản đồ nền cần Internet. Chọn vị trí trong danh sách để xem tọa độ và hồ sơ.";
      return;
    }
    return loadMapAssets().then(() => {
    openMap();
      showArea(area.value, locations[active]?.id);
    });
  }).catch(error => { message.textContent = error.message; });
}).catch(error => {
  byId("map-status").textContent = error.message;
  message.hidden = true;
});
