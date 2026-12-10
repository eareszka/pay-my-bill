// Push notifications in the iOS app (#261, ADR 0025). The shell's Capacitor bridge is
// injected into this page; on the web, or on Android, this does nothing.
(() => {
  const script = document.currentScript;
  const cap = window.Capacitor;
  const push = cap?.Plugins?.PushNotifications;
  if (!script || !push || cap.getPlatform?.() !== "ios") return;

  const ASKED = "yearnly-push-asked";
  const TOKEN = "yearnly-push-token";

  const saveToken = async (token) => {
    localStorage.setItem(TOKEN, token);
    const body = new URLSearchParams({ token, csrf_token: script.dataset.csrf || "" });
    try {
      await fetch("/push/devices", { method: "POST", body, credentials: "same-origin" });
    } catch {
      // Best effort: the next page load posts it again.
    }
  };

  push.addListener("registration", ({ value }) => saveToken(value));
  push.addListener("pushNotificationActionPerformed", ({ notification }) => {
    const url = notification?.data?.url;
    if (typeof url !== "string") return;
    const target = new URL(url, window.location.origin);
    if (target.origin === window.location.origin) window.location.assign(target.href);
  });

  const fillLogout = () => {
    const token = localStorage.getItem(TOKEN) || "";
    document.querySelectorAll("[data-push-token]").forEach((input) => { input.value = token; });
  };

  const ask = () => {
    const card = document.createElement("dialog");
    card.className = "group push-ask";
    card.setAttribute("aria-labelledby", "push-ask-title");
    card.innerHTML =
      '<h2 class="section-title" id="push-ask-title">Get a ping?</h2>' +
      '<p class="hint">We can tell you when someone sends you a gift, when a gift needs you to confirm it, and when a results update is due.</p>' +
      '<div class="actions"><button type="button" class="btn" data-yes>Turn on</button>' +
      '<button type="button" class="btn btn-secondary" data-no>Not now</button></div>';
    document.body.append(card);
    card.showModal();
    localStorage.setItem(ASKED, "1");
    card.querySelector("[data-no]").addEventListener("click", () => card.close());
    card.querySelector("[data-yes]").addEventListener("click", async () => {
      card.close();
      const { receive } = await push.requestPermissions();
      if (receive === "granted") await push.register();
    });
    card.addEventListener("close", () => card.remove());
  };

  const start = async () => {
    fillLogout();
    const { receive } = await push.checkPermissions();
    if (receive === "granted") {
      // Refreshes the token on every visit, and moves it to whoever is logged in now.
      await push.register();
    } else if (receive === "prompt" && script.dataset.ask === "1" && !localStorage.getItem(ASKED)) {
      ask();
    }
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
