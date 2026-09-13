const elements = {
  form: document.querySelector("#loginForm"),
  username: document.querySelector("#username"),
  password: document.querySelector("#password"),
  passwordToggle: document.querySelector("#passwordToggle"),
  loginButton: document.querySelector("#loginButton"),
  message: document.querySelector("#loginMessage"),
  editionDate: document.querySelector("#editionDate"),
};

const dateFormatter = new Intl.DateTimeFormat("en", {
  weekday: "long",
  month: "long",
  day: "numeric",
});

elements.editionDate.textContent = dateFormatter.format(new Date());

if (new URLSearchParams(window.location.search).has("expired")) {
  setMessage("Your session ended. Sign in again to continue.", "error");
}

function setMessage(message, tone = "") {
  elements.message.textContent = message;
  elements.message.dataset.tone = tone;
}

function setSubmitting(isSubmitting) {
  elements.loginButton.disabled = isSubmitting;
  elements.form.setAttribute("aria-busy", String(isSubmitting));
  elements.loginButton.querySelector("span").textContent = isSubmitting
    ? "Signing in…"
    : "Enter workspace";
}

elements.passwordToggle.addEventListener("click", () => {
  const shouldShow = elements.password.type === "password";
  elements.password.type = shouldShow ? "text" : "password";
  elements.passwordToggle.textContent = shouldShow ? "Hide" : "Show";
  elements.passwordToggle.setAttribute("aria-label", shouldShow ? "Hide password" : "Show password");
});

elements.form.addEventListener("submit", async (event) => {
  event.preventDefault();
  setMessage("");
  if (!elements.form.reportValidity()) return;
  setSubmitting(true);

  try {
    const response = await fetch("/login", {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: elements.username.value.trim(),
        password: elements.password.value,
      }),
    });
    const body = await response.json();
    if (!response.ok) throw new Error(body.detail || "The account details were not accepted.");

    setMessage("Access granted. Opening the operations desk…", "success");
    window.location.assign("/workspace");
  } catch (error) {
    setMessage(error.message || "Unable to sign in. Try again.", "error");
    setSubmitting(false);
    elements.password.focus();
    elements.password.select();
  }
});

async function redirectActiveSession() {
  try {
    const response = await fetch("/session", { credentials: "include" });
    if (response.ok) window.location.replace("/workspace");
  } catch (_error) {
    // The form remains usable if the lightweight session check is unavailable.
  }
}

redirectActiveSession();
