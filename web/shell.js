"use strict";

(() => {
  const root = document.documentElement;
  const storageKey = "traffic-usage-lab-theme";
  let saved;
  try { saved = localStorage.getItem(storageKey); } catch {}
  root.dataset.theme = saved === "dark" || saved === "light"
    ? saved : matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";

  document.addEventListener("DOMContentLoaded", () => {
    const toggle = document.getElementById("theme-toggle");
    const sync = () => {
      const dark = root.dataset.theme === "dark";
      toggle.textContent = dark ? "Giao diện sáng" : "Giao diện tối";
      toggle.setAttribute("aria-pressed", String(dark));
    };
    sync();
    toggle.addEventListener("click", () => {
      root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
      try { localStorage.setItem(storageKey, root.dataset.theme); } catch {}
      sync();
    });
    fetch("./api/account").then(response => response.json()).then(data => {
      document.getElementById("admin-nav").hidden = !data.user?.isAdmin;
    }).catch(() => {});
  });
})();
