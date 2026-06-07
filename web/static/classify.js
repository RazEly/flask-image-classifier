"use strict";

// Guard: no token -> back to sign-in page.
const token = sessionStorage.getItem("token");
if (!token) {
  window.location.replace("/");
}

const classifyMsg = document.getElementById("classify-msg");
const results = document.getElementById("results");
const userLabel = document.getElementById("user-label");

userLabel.textContent = "Logged in as " + (sessionStorage.getItem("username") || "");

function msg(text, ok) {
  classifyMsg.textContent = text;
  classifyMsg.className = "msg " + (ok ? "ok" : "err");
}

function clearSession() {
  sessionStorage.removeItem("token");
  sessionStorage.removeItem("username");
}

// --- Classify ---
document.getElementById("classify-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const file = e.target.querySelector('input[type="file"]').files[0];
  if (!file) { msg("Pick a file first.", false); return; }

  const fd = new FormData();
  fd.append("image", file);
  msg("Classifying…", true);
  results.innerHTML = "";

  let res, body;
  try {
    res = await fetch("/classifier", {
      method: "POST",
      headers: { Authorization: "Bearer " + token },
      body: fd, // browser sets multipart boundary
    });
    try { body = await res.json(); } catch { body = null; }
  } catch (err) {
    msg("Network error: " + err.message, false);
    return;
  }

  if (res.ok && body && Array.isArray(body.matches)) {
    classifyMsg.textContent = "";
    for (const m of body.matches) {
      const li = document.createElement("li");
      const pct = (m.score * 100).toFixed(1) + "%";
      li.innerHTML = `<span class="name">${m.name}</span><span class="score">${pct}</span>`;
      results.appendChild(li);
    }
    if (body.matches.length === 0) msg("No matches.", false);
  } else if (res.status === 401) {
    clearSession();
    window.location.replace("/");
  } else {
    msg((body && body.error && body.error.message) || "Classification failed.", false);
  }
});

// --- Logout ---
document.getElementById("logout-btn").addEventListener("click", async () => {
  try {
    await fetch("/logout", { method: "POST", headers: { Authorization: "Bearer " + token } });
  } catch (_) { /* ignore network error on logout */ }
  clearSession();
  window.location.href = "/";
});
