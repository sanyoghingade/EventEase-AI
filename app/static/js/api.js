const TOKEN_KEY = "jdems_access_token";
const USER_KEY = "jdems_user";

function escapeHtml(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function getToken() {
  return localStorage.getItem(TOKEN_KEY) || "";
}

function getStoredUser() {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function setAuthSession(token, user) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
  syncNavbar();
}

function clearAuthSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  syncNavbar();
}

async function apiFetch(url, options = {}) {
  const headers = new Headers(options.headers || {});
  const token = getToken();
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(url, {
    ...options,
    headers,
    credentials: "same-origin",
  });

  let data = {};
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  }

  if (!response.ok) {
    if (response.status === 401 && url !== "/api/auth/login") {
      clearAuthSession();
    }
    const errMsg = data.error || data.message || `Request failed (${response.status})`;
    const error = new Error(errMsg);
    error.status = response.status;
    error.data = data;
    throw error;
  }
  return data;
}

function showToast(message, type = "success") {
  const container = document.getElementById("toastContainer");
  if (!container) return;
  const bgClass =
    type === "danger" ? "text-bg-danger" : type === "warning" ? "text-bg-warning" : "text-bg-success";
  const toastEl = document.createElement("div");
  toastEl.className = `toast align-items-center ${bgClass} border-0`;
  toastEl.setAttribute("role", "alert");
  toastEl.innerHTML = `
    <div class="d-flex">
      <div class="toast-body">${escapeHtml(message)}</div>
      <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
    </div>
  `;
  container.appendChild(toastEl);
  const toast = new bootstrap.Toast(toastEl, { delay: 3800 });
  toast.show();
  toastEl.addEventListener("hidden.bs.toast", () => toastEl.remove());
}

async function logoutUser() {
  try {
    await apiFetch("/api/auth/logout", { method: "POST" });
  } catch {
    // Proceed with local clear even if cookie unset fails
  }
  clearAuthSession();
  showToast("Signed out successfully.");
  window.location.href = "/";
}

function syncNavbar() {
  const user = getStoredUser();
  const guestNav = document.getElementById("navGuestActions");
  const userNav = document.getElementById("navUserActions");
  const adminLink = document.getElementById("navAdminLink");
  const userNameLabel = document.getElementById("navUserName");

  if (!guestNav || !userNav) return;

  if (user && getToken()) {
    guestNav.classList.add("d-none");
    userNav.classList.remove("d-none");
    if (userNameLabel) userNameLabel.textContent = user.full_name || user.email;
    if (adminLink) {
      if (user.role === "admin") {
        adminLink.classList.remove("d-none");
      } else {
        adminLink.classList.add("d-none");
      }
    }
  } else {
    guestNav.classList.remove("d-none");
    userNav.classList.add("d-none");
    if (adminLink) adminLink.classList.add("d-none");
  }
}

document.addEventListener("DOMContentLoaded", () => {
  syncNavbar();
  const logoutBtn = document.getElementById("navLogoutBtn");
  if (logoutBtn) {
    logoutBtn.addEventListener("click", (e) => {
      e.preventDefault();
      logoutUser();
    });
  }
});
