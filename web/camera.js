"use strict";

const cameraForm = byId("camera-form");
const cameraPlace = byId("camera-location");
const cameraRecord = byId("camera-record");
const newPlace = byId("camera-new");
const modelFields = {
  vehicles: byId("model-vehicles"),
  weather: byId("model-weather"),
  obstacles: byId("model-obstacles"),
};
const modelNames = { vehicles: "phương tiện", weather: "thời tiết", obstacles: "chướng ngại" };
const countLights = byId("count-lights");
const measureAudio = byId("measure-audio");
const saveReadings = byId("save-camera-readings");
const deviceButton = byId("make-device-token");
const cameraSaved = byId("camera-saved");
const cameraAudio = byId("camera-audio");
let offline = false;
let latestReadings = [];
let localAssets = false;
let savingReadings = false;
const numeric = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 4 });
const startCamera = byId("camera-start");
const stopCamera = byId("camera-stop");
const video = byId("camera-video");
const cameraStatus = byId("camera-status");
const preview = byId("camera-preview");
const lightsOutput = byId("camera-lights");
const observation = document.createElement("canvas");
const vehicleCrop = document.createElement("canvas");
const classLabels = new Map([
  ["bicycle", "Xe đạp"], ["car", "Ô tô"], ["motorcycle", "Xe máy"],
  ["bus", "Xe buýt"], ["truck", "Xe tải"],
]);
let session = null;
let loadingLibraries = null;
let ownedCameras = [];
const DEMO_CAMERA = "LOCAL-DEMO";

function addScript(url) {
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = url;
    script.crossOrigin = "anonymous";
    script.onload = resolve;
    script.onerror = () => {
      script.remove();
      reject(new Error("Không tải được thư viện camera. Kiểm tra kết nối Internet."));
    };
    document.head.append(script);
  });
}

function loadDetectorLibraries() {
  const vendor = localAssets ? "./vendor/" : "";
  if (!loadingLibraries) {
    loadingLibraries = (async () => {
      if (!window.tf) await addScript(vendor ? vendor + "tf.min.js" : "https://cdn.jsdelivr.net/npm/@tensorflow/tfjs@4.22.0/dist/tf.min.js");
      if (!window.cocoSsd) await addScript(vendor ? vendor + "coco-ssd.min.js" : "https://cdn.jsdelivr.net/npm/@tensorflow-models/coco-ssd@2.2.2/dist/coco-ssd.min.js");
    })().catch(error => { loadingLibraries = null; throw error; });
  }
  return loadingLibraries;
}

function modelBase(input) {
  if (/^\/models\/teachable\/[a-zA-Z0-9_-]+\/?$/.test(input)) {
    return input.replace(/\/?$/, "/");
  }
  const url = new URL(input);
  if (url.origin !== "https://teachablemachine.withgoogle.com" || url.username || url.password ||
      url.search || url.hash || !/^\/models\/[a-zA-Z0-9_-]+\/?$/.test(url.pathname)) {
    throw new Error("Dán link xuất dạng https://teachablemachine.withgoogle.com/models/MODEL_ID/.");
  }
  return url.origin + url.pathname.replace(/\/?$/, "/");
}

function syncPlace() {
  byId("camera-new-label").hidden = Boolean(cameraPlace.value);
  newPlace.required = cameraPlace.value === "";
}

function syncCamera() {
  const selected = ownedCameras.find(camera => camera.code === cameraRecord.value);
  byId("camera-owner").textContent = selected ? "Mã camera: " + selected.code + " · Chủ sở hữu: " + selected.ownerName : "";
  deviceButton.disabled = !selected || selected.code === DEMO_CAMERA || Boolean(session);
  startCamera.disabled = Boolean(session) || !selected;
}

function enableDemoCamera(){
  ownedCameras = [{code:DEMO_CAMERA,title:"Camera thử nghiệm",ownerName:"Chỉ trên thiết bị này"}];
  cameraRecord.replaceChildren(new Option("Camera thử nghiệm · không lưu", DEMO_CAMERA));
  cameraRecord.disabled = false;
  cameraStatus.textContent = "Chế độ thử: chỉ phân tích tại trình duyệt, không lưu lên máy chủ. Đăng nhập và tạo mã để lưu số đo.";
}
async function loadOwnedCameras() {
  try {
    const { cameras } = await getJson("./api/cameras");
    ownedCameras = cameras;
    if (!cameras.length) { enableDemoCamera(); return; }
    cameraRecord.replaceChildren(...cameras.map(camera => new Option(camera.title + " · " + camera.code, camera.code)));
    const requested = new URLSearchParams(location.search).get("camera");
    if (cameras.some(camera => camera.code === requested)) cameraRecord.value = requested;
    cameraRecord.disabled = false;
  } catch (error) {
    enableDemoCamera();
  } finally {
    syncCamera();
  }
}

function disposeModels(current) {
  current.detector?.dispose?.();
  current.detector = null;
  for (const model of Object.values(current.models)) model.dispose?.();
  current.models = {};
}

function setCameraInputs(disabled) {
  cameraRecord.disabled = disabled || ownedCameras.length === 0;
  cameraPlace.disabled = newPlace.disabled = countLights.disabled = measureAudio.disabled = byId("estimate-flow").disabled = disabled;
  Object.values(modelFields).forEach(field => { field.disabled = disabled; });
}

function stopSession(message) {
  const current = session;
  session = null;
  if (current) {
    clearTimeout(current.timer);
    current.stream?.getTracks().forEach(track => track.stop());
    current.audio?.close().catch(() => {});
    if (!current.predicting) disposeModels(current);
  }
  latestReadings = [];
  saveReadings.disabled = true;
  cameraAudio.textContent = "—";
  video.srcObject = null;
  preview.hidden = true;
  byId("camera-empty").hidden = false;
  setCameraInputs(false);
  syncCamera();
  stopCamera.disabled = true;
  if (current) {
    showRows("camera-vehicles", [], "Webcam đang tắt");
    showRows("camera-weather", [], "Webcam đang tắt");
    showRows("camera-obstacles", [], "Webcam đang tắt");
    lightsOutput.textContent = "—";
    byId("flow-output").textContent = "Đã dừng phiên ước tính lưu lượng.";
  }
  cameraStatus.textContent = message;
}

function showRows(id, rows, emptyText) {
  const entries = rows.length ? rows : [[emptyText, ""]];
  const items = entries.map(([name, value]) => {
    const row = document.createElement("li");
    row.textContent = name;
    if (value) {
      const detail = document.createElement("strong");
      detail.textContent = value;
      row.append(detail);
    }
    return row;
  });
  byId(id).replaceChildren(...items);
}

function topPredictions(predictions) {
  return predictions.slice().sort((first, second) => second.probability - first.probability);
}

function cropVehicle(box) {
  const [x, y, width, height] = box;
  const left = Math.max(0, Math.floor(x));
  const top = Math.max(0, Math.floor(y));
  const croppedWidth = Math.min(observation.width, Math.ceil(x + width)) - left;
  const croppedHeight = Math.min(observation.height, Math.ceil(y + height)) - top;
  if (croppedWidth <= 0 || croppedHeight <= 0) return null;

  const sampleScale = Math.min(1, 320 / Math.max(croppedWidth, croppedHeight));
  vehicleCrop.width = Math.max(1, Math.round(croppedWidth * sampleScale));
  vehicleCrop.height = Math.max(1, Math.round(croppedHeight * sampleScale));
  vehicleCrop.getContext("2d").drawImage(
    observation, left, top, croppedWidth, croppedHeight, 0, 0, vehicleCrop.width, vehicleCrop.height
  );
  return vehicleCrop;
}

async function vehicleSummary(objects, model, current) {
  const counts = new Map();
  let processed = 0;

  for (const item of objects) {
    if (session !== current) break;
    let label = classLabels.get(item.class);
    if (model && processed < 8) {
      const crop = cropVehicle(item.bbox);
      if (crop) {
        const match = topPredictions(await model.predict(crop))[0];
        if (match?.probability >= 0.65) label = match.className;
        processed++;
      }
    }
    counts.set(label, (counts.get(label) || 0) + 1);
  }

  return Array.from(counts, ([label, count]) => [label, count + " xe"]);
}

function paintPreview(lights) {
  preview.width = observation.width;
  preview.height = observation.height;
  const context = preview.getContext("2d");
  context.drawImage(observation, 0, 0);
  context.strokeStyle = "#facc15";
  context.lineWidth = 3;
  for (const light of lights) context.strokeRect(...light.bbox);
  byId("camera-empty").hidden = true;
  preview.hidden = false;
}

async function analyze(current) {
  if (session !== current) return;
  if (video.readyState < 2 || !video.videoWidth) {
    current.timer = setTimeout(() => analyze(current), 150);
    return;
  }

  current.predicting = true;
  try {
    const scale = Math.min(1, 640 / Math.max(video.videoWidth, video.videoHeight));
    observation.width = Math.max(1, Math.round(video.videoWidth * scale));
    observation.height = Math.max(1, Math.round(video.videoHeight * scale));
    observation.getContext("2d").drawImage(video, 0, 0, observation.width, observation.height);

    const detections = current.detector ? await current.detector.detect(observation, 50, 0.5) : [];
    if (session !== current) return;
    const vehicles = detections.filter(item => classLabels.has(item.class));
    const lights = current.countLights ? detections.filter(item => item.class === "traffic light") : [];
    const counts = await vehicleSummary(vehicles, current.models.vehicles, current);
    if (session !== current) return;

    showRows("camera-vehicles", counts, current.detector ? "Chưa phát hiện phương tiện" : "Bộ nhận diện đang tắt");
    lightsOutput.textContent = current.detector && current.countLights ? String(lights.length) : "—";
    latestReadings = [];
    if (current.detector) {
      latestReadings.push({metric:"vehicle_count",value:vehicles.length});
      for(const kind of ['car','motorcycle','bus','truck','bicycle']) latestReadings.push({metric:'frame_'+kind,value:vehicles.filter(v=>v.class===kind).length});
      window.dispatchEvent(new CustomEvent('traffic-frame-summary',{detail:{classes:Object.fromEntries(['car','motorcycle','bus','truck','bicycle'].map(k=>[k,vehicles.filter(v=>v.class===k).length])),total:vehicles.length}}));
    }
    if (current.detector && current.flow) {
      const f = current.flow.update(vehicles, observation.width, observation.height, performance.now());
      byId("flow-output").textContent = `Ước tính: ${f.total} lượt qua vạch · ${Math.floor(f.seconds)} giây · ${f.rate===null?"cần đủ 60 giây":numeric.format(f.rate)+" xe/phút"}. Không dùng để xử phạt.`;
      if (f.rate!==null && f.rate<=10000) latestReadings.push({metric:"flow_vehicles_per_min",value:f.rate});
    }
    if (current.detector && current.countLights) latestReadings.push({metric:"traffic_light_count",value:lights.length});
    if (current.analyser) {
      current.analyser.getFloatTimeDomainData(current.sound);
      const level = Math.min(1, Math.sqrt(current.sound.reduce((sum,v)=>sum+v*v,0)/current.sound.length));
      cameraAudio.textContent = numeric.format(level);
      latestReadings.push({metric:"audio_rms",value:Math.round(level * 100000)/100000});
    }
    saveReadings.disabled = current.code === DEMO_CAMERA || savingReadings || latestReadings.length === 0;
    paintPreview(lights);
    if(current.flow){const ctx=preview.getContext("2d");ctx.save();ctx.strokeStyle="#f59e0b";ctx.lineWidth=3;ctx.beginPath();ctx.moveTo(preview.width/2,0);ctx.lineTo(preview.width/2,preview.height);ctx.stroke();ctx.restore();}
    for (const kind of ["weather", "obstacles"]) {
      const model = current.models[kind];
      if (!model) {
        showRows("camera-" + kind, [], "Chưa nạp model");
        continue;
      }
      const predictions = topPredictions(await model.predict(observation)).slice(0, 3);
      if (session !== current) return;
      const rows = predictions.map(item => [item.className, formatPercent.format(item.probability)]);
      showRows("camera-" + kind, rows, "Model chưa trả kết quả");
    }

    current.timer = setTimeout(() => analyze(current), 650);
  } catch (error) {
    if (session === current) stopSession("Không phân tích được khung hình. " + error.message);
  } finally {
    current.predicting = false;
    if (session !== current) disposeModels(current);
  }
}

async function loadModels(current, modelUrls) {
  if (offline) {
    try {
      const status = await getJson("./vendor/offline-assets.json");
      localAssets = status.ready === true;
    } catch { localAssets = false; }
    if (session !== current) return;
    if (!localAssets) {
      current.notice = "Webcam và mic khả dụng. Chạy prepare_offline.py khi có mạng để tải bộ nhận diện.";
      return;
    }
    modelUrls = modelUrls.filter(([,base]) => base.startsWith("/models/"));
  }
  await loadDetectorLibraries();
  if (session !== current) return;
  const detector = await window.cocoSsd.load(localAssets ? {modelUrl:"./models/coco-ssd/model.json"} : {});
  if (session !== current) {
    detector.dispose();
    return;
  }
  current.detector = detector;
  if (!modelUrls.length) return;
  if (!window.tmImage) {
    await addScript(localAssets ? "./vendor/teachablemachine-image.min.js" : "https://cdn.jsdelivr.net/npm/@teachablemachine/image@0.8.5/dist/teachablemachine-image.min.js");
  }

  for (const [kind, base] of modelUrls) {
    if (session !== current) return;
    try {
      const model = await window.tmImage.load(base + "model.json", base + "metadata.json");
      if (session !== current) {
        model.dispose?.();
        return;
      }
      current.models[kind] = model;
    } catch (error) {
      throw new Error("Không nạp được model " + modelNames[kind] + ". " + error.message);
    }
  }
}

cameraForm.addEventListener("submit", async event => {
  event.preventDefault();
  if (session || !cameraRecord.value) return;
  const cameraCode = cameraRecord.value;
  const modelUrls = [];
  try {
    for (const [kind, field] of Object.entries(modelFields)) {
      if (field.value.trim()) modelUrls.push([kind, modelBase(field.value.trim())]);
    }
    if (!cameraPlace.value && !newPlace.value.trim()) throw new Error("Nhập tên địa điểm mới trước khi bật webcam.");
    if (!navigator.mediaDevices?.getUserMedia) throw new Error("Mở bằng localhost hoặc HTTPS để dùng webcam.");
  } catch (error) {
    cameraStatus.textContent = error.message;
    return;
  }

  const name = cameraPlace.value ? cameraPlace.selectedOptions[0].textContent : newPlace.value.trim();
  const current = {
    stream: null, detector: null, models: {}, countLights: countLights.checked,
    code: cameraCode, place: cameraPlace.value || name, notice: "",
    flow: byId("estimate-flow").checked ? new FlowCounter() : null,
    timer: null, predicting: false
  };
  session = current;
  if (measureAudio.checked && window.AudioContext) {
    try {
      current.audio = new AudioContext();
    } catch {
      current.notice = "Trình duyệt chưa cho phép đo âm thanh.";
    }
  }
  cameraSaved.textContent = "";
  setCameraInputs(true);
  startCamera.disabled = deviceButton.disabled = true;
  stopCamera.disabled = false;
  showRows("camera-vehicles", [], "Đang tải model");
  for (const kind of ["weather", "obstacles"]) {
    showRows("camera-" + kind, [], modelFields[kind].value.trim() ? "Đang tải model" : "Chưa nạp model");
  }
  lightsOutput.textContent = "—";
  byId("camera-preview-title").textContent = "Khung hình · " + name;
  cameraStatus.textContent = "Đang kiểm tra quyền camera và tải model…";
  try {
    if (cameraCode !== DEMO_CAMERA) {
      const { cameras } = await getJson("./api/cameras");
      if (session !== current) return;
      if (!cameras.some(camera => camera.code === cameraCode)) throw new Error("Camera chưa thuộc tài khoản đang đăng nhập.");
    }
    const state = await getJson("./api/status");
    if (session !== current) return;
    offline = state.offline || navigator.onLine === false;
    try {
      await loadModels(current, modelUrls);
    } catch (error) {
      current.notice = "Webcam vẫn hoạt động. " + error.message;
    }
    if (session !== current) return;
    cameraStatus.textContent = "Cho phép trình duyệt truy cập webcam.";
    const stream = await navigator.mediaDevices.getUserMedia({
      video: true, audio: current.audio ? {echoCancellation:false,noiseSuppression:false,autoGainControl:false} : false
    });
    if (session !== current) {
      stream.getTracks().forEach(track => track.stop());
      return;
    }
    current.stream = stream;
    video.srcObject = stream;
    if (current.audio && stream.getAudioTracks().length) {
      current.analyser = current.audio.createAnalyser();
      current.analyser.fftSize = 2048;
      current.sound = new Float32Array(current.analyser.fftSize);
      current.audio.createMediaStreamSource(stream).connect(current.analyser);
      current.audio.resume().catch(() => {});
    }
    byId("camera-library").href = "./library.html?" + new URLSearchParams({place:current.place});
    await video.play();
    if (session !== current) return;
    cameraStatus.textContent = ["Đang quan sát tại " + name + ".",current.notice].filter(Boolean).join(" ");
    analyze(current);
  } catch (error) {
    if (session !== current) return;
    const message = error.name === "NotAllowedError"
      ? "Trình duyệt chưa được cấp quyền mở webcam."
      : "Không khởi động được phiên camera. " + error.message;
    stopSession(message);
  }
});
saveReadings.addEventListener("click", async () => {
  if (!session || session.code === DEMO_CAMERA || !latestReadings.length || savingReadings) return;
  savingReadings = true;
  const current = session;
  saveReadings.disabled = true;
  try {
    const result = await sendJson("./api/camera/observations", {
      camera:current.code, location:current.place, readings:latestReadings
    });
    cameraSaved.textContent = "Đã lưu " + result.saved + " số đo tại " + current.place + ".";
  } catch (error) {
    cameraSaved.textContent = error.message;
  } finally {
    savingReadings = false;
    saveReadings.disabled = !session || session.code === DEMO_CAMERA || !latestReadings.length;
  }
});
deviceButton.addEventListener("click", async () => {
  if (!cameraRecord.value || cameraRecord.value === DEMO_CAMERA || !confirm("Tạo token IoT mới sẽ hủy token cũ của camera này. Tiếp tục?")) return;
  deviceButton.disabled = true;
  const output = byId("device-token-output");
  output.hidden = true;
  try {
    const result = await sendJson("./api/camera/device-token", {camera:cameraRecord.value});
    output.textContent = result.token;
    output.hidden = false;
    cameraSaved.textContent = "Sao chép token để cấu hình thiết bị của bạn.";
  } catch (error) {
    cameraSaved.textContent = error.message;
  } finally {
    syncCamera();
  }
});
stopCamera.addEventListener("click", () => stopSession("Đã tắt webcam."));
cameraPlace.addEventListener("change", syncPlace);
cameraRecord.addEventListener("change", () => {
  byId("device-token-output").textContent = "";
  byId("device-token-output").hidden = true;
  syncCamera();
});
window.addEventListener("pagehide", () => stopSession("Đã tắt webcam."));
syncPlace();
loadOwnedCameras();
getJson("./locations.json").then(data => {
  if (session) return;
  fillLocations(cameraPlace, data.locations, "Địa điểm mới");
  syncPlace();
}).catch(() => {});
