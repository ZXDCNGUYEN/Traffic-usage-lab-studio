"use strict";

const refresh = byId("admin-refresh");
const status = byId("admin-status");

function adminRow(values) {
  const row = document.createElement("tr");
  row.append(...values.map(tableCell));
  return row;
}

function action(kind, target, blocked, admin) {
  if (admin) return "Quản trị viên";
  const button = document.createElement("button");
  button.className = "button button-outline";
  button.type = "button";
  button.textContent = blocked ? "Bỏ chặn" : kind === "user" ? "Đăng xuất & chặn" : "Chặn trình duyệt";
  button.addEventListener("click", async () => {
    if (!blocked && !confirm(kind === "user" ? "Đăng xuất và chặn tài khoản này?" : "Chặn trình duyệt này?")) return;
    button.disabled = true;
    try {
      await sendJson("./api/admin/moderate", {kind, target:String(target), blocked:!blocked});
      await load();
    } catch (error) {
      status.textContent = error.message;
      button.disabled = false;
    }
  });
  return button;
}

async function load() {
  refresh.disabled = true;
  status.textContent = "Đang tải lượt truy cập…";
  try {
    const result = await getJson("./api/admin/visitors");
    byId("admin-users").replaceChildren(...result.users.map(row => adminRow([
      row.fullName,row.email,row.blocked ? "Đã chặn" : "Hoạt động",
      action("user",row.id,row.blocked,row.admin)
    ])));
    byId("admin-visitors").replaceChildren(...result.visitors.map(row => adminRow([
      row.fullName || "Khách " + row.id.slice(0,8), dateTime(row.lastSeen), row.lastPage,
      formatNumber.format(row.pageViews), action("visitor",row.id,row.blocked,row.admin)
    ])));
    status.textContent = "Tối đa 200 tài khoản và 200 trình duyệt gần nhất.";
  } catch (error) {
    status.textContent = error.message;
  } finally {
    refresh.disabled = false;
  }
}

refresh.addEventListener("click", load);
load();
