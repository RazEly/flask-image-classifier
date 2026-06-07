"use strict";

// Already logged in? Skip straight to classify page.
if (sessionStorage.getItem("token")) {
  window.location.replace("/classify");
}

const authMsg = document.getElementById("auth-msg");

function msg(text, ok) {
  authMsg.textContent = text;
  authMsg.className = "msg " + (ok ? "ok" : "err");
}

async function call(path, form) {
  const fd = new FormData(form);
  try {
    const res = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: fd.get("username"), password: fd.get("password") }),
    });
    let body;
    try { body = await res.json(); } catch { body = null; }
    return { res, body };
  } catch (err) {
    return { res: null, body: { error: { message: "Network error: " + err.message } } };
  }
}

function errText(body, fallback) {
  return (body && body.error && body.error.message) || fallback;
}

// --- Register ---
document.getElementById("register-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const { res, body } = await call("/register", e.target);
  if (res && res.ok) {
    msg("Account created. You can log in now.", true);
    e.target.reset();
  } else {
    msg(errText(body, "Registration failed."), false);
  }
});

// --- Login ---
document.getElementById("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const username = new FormData(e.target).get("username");
  const { res, body } = await call("/login", e.target);
  if (res && res.ok && body && body.token) {
    sessionStorage.setItem("token", body.token);
    sessionStorage.setItem("username", username);
    window.location.href = "/classify";
  } else {
    msg(errText(body, "Login failed."), false);
  }
});
