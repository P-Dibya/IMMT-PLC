/* Global Theme, Cookie Consent, Auth Logout & Helper Utilities */
"use strict";

function getCookie(name) {
  const m = document.cookie.match(new RegExp("(^| )" + name + "=([^;]+)"));
  return m ? decodeURIComponent(m[2]) : null;
}

function showToast(msg, type = "ok") {
  let box = document.getElementById("caeToast");
  if (!box) {
    box = document.createElement("div");
    box.id = "caeToast";
    box.style.cssText =
      "position:fixed;top:4.5rem;right:1.25rem;z-index:300;max-width:360px;padding:.75rem 1rem;border-radius:10px;font-weight:600;font-size:.86rem;box-shadow:0 12px 30px rgba(0,0,0,.45);transition:opacity .25s;";
    document.body.appendChild(box);
  }
  box.style.background = type === "err" ? "#3b0d18" : "#072c22";
  box.style.color = type === "err" ? "#ff6b85" : "#00ff88";
  box.style.border = type === "err" ? "1px solid #ff4d6d" : "1px solid #00ff88";
  box.textContent = msg;
  box.style.opacity = "1";
  clearTimeout(box._t);
  box._t = setTimeout(() => { box.style.opacity = "0"; }, 3200);
}

async function saveCookieConsent(functional, analytics) {
  const res = await fetch("/api/privacy/consent", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ functional: !!functional, analytics: !!analytics }),
  });
  if (res.ok) {
    const banner = document.getElementById("cookieBanner");
    const modal = document.getElementById("cookieModal");
    if (banner) banner.setAttribute("hidden", "");
    if (modal) modal.setAttribute("hidden", "");
    showToast("Cookie preferences saved to HTTP cookie & Drive privacy log.");
  }
}

async function toggleTheme() {
  const cur = document.documentElement.getAttribute("data-theme") || "dark";
  const next = cur === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
  const btn = document.getElementById("themeBtn");
  if (btn) btn.textContent = next === "dark" ? "🌙 Dark" : "☀️ Light";
  await fetch("/api/privacy/theme", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ theme: next }),
  });
}

async function logoutScope(scope = "all") {
  await fetch("/api/auth/logout", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ scope }),
  });
  window.location.href = "/";
}

document.addEventListener("DOMContentLoaded", () => {
  const acceptAll = document.getElementById("cookieAcceptAll");
  const essentialOnly = document.getElementById("cookieEssentialOnly");
  const openPrefs = document.getElementById("cookieCustomizeBtn");
  const closePrefs = document.getElementById("cookieModalClose");
  const savePrefs = document.getElementById("cookieSaveCustom");

  if (acceptAll) acceptAll.addEventListener("click", () => saveCookieConsent(true, true));
  if (essentialOnly) essentialOnly.addEventListener("click", () => saveCookieConsent(false, false));
  if (openPrefs) {
    openPrefs.addEventListener("click", () => {
      document.getElementById("cookieModal")?.removeAttribute("hidden");
    });
  }
  if (closePrefs) {
    closePrefs.addEventListener("click", () => {
      document.getElementById("cookieModal")?.setAttribute("hidden", "");
    });
  }
  if (savePrefs) {
    savePrefs.addEventListener("click", () => {
      const func = document.getElementById("prefFunctional")?.checked;
      const ana = document.getElementById("prefAnalytics")?.checked;
      saveCookieConsent(func, ana);
    });
  }
});
