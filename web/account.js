"use strict";

const accountStatus = byId("account-status");
const authPanel = byId("auth-panel");
const signedIn = byId("signed-in");
const authForm = byId("auth-form");
const fullName = byId("full-name");
const email = byId("email");
const password = byId("password");
const authSubmit = byId("auth-submit");
const cameraTitle = byId("new-camera-title");
const addCamera = byId("add-camera");
const logout = byId("logout");

let action = "login";
let siteKey = "";
let testing = false;
let offline = false;
let widget = null;
let token = "";
let cameras = [];

function post(url, data) {
  return getJson(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

function loadTurnstile() {
  if (window.turnstile) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
    script.async = true;
    script.onload = resolve;
    script.onerror = () => reject(new Error("Chưa tải được Cloudflare Turnstile. Kiểm tra mạng và tải lại trang."));
    document.head.append(script);
  });
}

function removeWidget() {
  if (widget !== null) window.turnstile.remove(widget);
  widget = null;
  token = "";
  authSubmit.disabled = true;
}

function switchMode(next) {
  action = next;
  const register = action === "register";
  const title = register ? "Tạo tài khoản" : "Đăng nhập";
  byId("auth-title").textContent = title;
  authSubmit.textContent = title;
  byId("full-name-label").hidden = !register;
  fullName.required = register;
  password.autocomplete = register ? "new-password" : "current-password";
  byId("use-login").setAttribute("aria-pressed", String(!register));
  byId("use-register").setAttribute("aria-pressed", String(register));
  removeWidget();
  if (offline) {
    authSubmit.disabled = register;
    return;
  }
  if (!siteKey) return;
  if (testing) accountStatus.textContent = "Turnstile đang dùng khóa kiểm thử trên máy này.";
  if (!window.turnstile) return;
  const invalidate = () => { token = ""; authSubmit.disabled = true; };
  widget = window.turnstile.render("#turnstile-widget", {
    sitekey: siteKey,
    action,
    size: "flexible",
    callback: value => { token = value; authSubmit.disabled = false; },
    "expired-callback": invalidate,
    "error-callback": () => {
      invalidate();
      accountStatus.textContent = "Cloudflare chưa xác minh được. Hãy thử lại hoặc tải lại trang.";
    },
  });
}

function showCameras() {
  byId("no-camera").hidden = cameras.length > 0;
  const items = cameras.map(camera => {
    const item = document.createElement("li");
    const name = document.createElement("strong");
    const code = document.createElement("code");
    const owner = document.createElement("span");
    const link = document.createElement("a");
    name.textContent = camera.title;
    code.textContent = camera.code;
    owner.textContent = "Chủ sở hữu: " + camera.ownerName;
    link.textContent = "Mở camera";
    link.className = "account-link";
    link.href = "./camera.html?camera=" + encodeURIComponent(camera.code);
    item.append(name, code, owner, link);
    return item;
  });
  byId("owned-cameras").replaceChildren(...items);
}

async function showAccount(user) {
  authPanel.hidden = Boolean(user);
  signedIn.hidden = !user;
  accountStatus.textContent = "";
  window.dispatchEvent(new Event("traffic-account-change"));
  if (user) {
    removeWidget();
    showFacts(byId("profile"), [["Họ và tên", user.fullName], ["Email", user.email], ["Quyền", user.isAdmin ? "Quản trị viên" : "Người dùng"]]);
    byId("admin-nav").hidden = !user.isAdmin;
    cameras = (await getJson("./api/cameras")).cameras;
    showCameras();
    return;
  }
  if (offline) {
    switchMode("login");
    accountStatus.textContent = "Chế độ offline. Đăng nhập bằng tài khoản trên máy này.";
    return;
  }
  if (!siteKey) {
    accountStatus.textContent = "Cloudflare Turnstile chưa được cấu hình. Xem cách bật trong README.md.";
    return;
  }
  await loadTurnstile();
  switchMode("login");
}

byId("use-login").addEventListener("click", () => switchMode("login"));
byId("use-register").addEventListener("click", () => switchMode("register"));
authForm.addEventListener("submit", async event => {
  event.preventDefault();
  if ((!offline && !token) || authSubmit.disabled) return;
  authSubmit.disabled = true;
  byId("use-login").disabled = byId("use-register").disabled = true;
  try {
    const data = await post("./api/account/" + action, {
      fullName: fullName.value, email: email.value, password: password.value, token,
    });
    authForm.reset();
    await showAccount(data.user);
  } catch (error) {
    accountStatus.textContent = error.message;
    if (widget !== null) {
      token = "";
      window.turnstile.reset(widget);
    } else if (offline) {
      authSubmit.disabled = false;
    }
  } finally {
    byId("use-login").disabled = byId("use-register").disabled = false;
  }
});

byId("create-camera").addEventListener("submit", async event => {
  event.preventDefault();
  addCamera.disabled = true;
  accountStatus.textContent = "";
  try {
    const data = await post("./api/cameras", { title: cameraTitle.value });
    cameras.unshift(data.camera);
    showCameras();
    cameraTitle.value = "";
    accountStatus.textContent = "Đã tạo mã " + data.camera.code + ".";
  } catch (error) {
    accountStatus.textContent = error.message;
  } finally {
    addCamera.disabled = false;
  }
});

logout.addEventListener("click", async () => {
  logout.disabled = true;
  try {
    await post("./api/account/logout", {});
    cameras = [];
    byId("admin-nav").hidden = true;
    showCameras();
    await showAccount(null);
  } catch (error) {
    accountStatus.textContent = error.message;
  } finally {
    logout.disabled = false;
  }
});

getJson("./api/account").then(data => {
  offline = data.offline;
  byId("use-register").hidden = offline;
  siteKey = data.turnstile.siteKey;
  testing = data.turnstile.testing;
  return showAccount(data.user);
}).catch(error => { authPanel.hidden = false; accountStatus.textContent = error.message; });
