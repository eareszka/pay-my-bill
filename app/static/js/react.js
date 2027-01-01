// Reactions in place (#413): Kudos, 👍 and 🤨 flip and count the moment you tap, and the page stays where
// it is. The server answers with the buttons and counts as it now has them, and those replace the guess.
// If anything goes wrong the button goes back and the form posts the ordinary way.
{
  const box = document.querySelector("[data-reactions]");
  const status = document.querySelector("[data-reactions-status]");
  let busy = false;

  const show = (button, on, count) => {
    button.setAttribute("aria-pressed", on ? "true" : "false");
    if (count !== null) button.textContent = count > 0 ? `${button.dataset.label} ${count}` : button.dataset.label;
  };

  box?.addEventListener("submit", async (event) => {
    const form = event.target;
    const button = form.querySelector?.("button.react");
    if (!button || !form.matches('form[action*="/react/"]')) return;
    event.preventDefault();
    if (busy) return;
    busy = true;
    const on = form.elements.on.value === "1";
    const was = { on: button.getAttribute("aria-pressed") === "true", count: "count" in button.dataset ? Number(button.dataset.count) : null };
    show(button, on, was.count === null ? null : Math.max(0, was.count + (on ? 1 : -1)));
    button.classList.add("is-sent");
    try {
      const response = await fetch(form.action, { method: "POST", body: new FormData(form), credentials: "same-origin", headers: { "X-Requested-With": "fetch", Accept: "text/html" } });
      // A redirect means the login ran out or the post changed; let the ordinary form find out.
      if (!response.ok || response.redirected) throw new Error(String(response.status));
      const fresh = document.createRange().createContextualFragment(await response.text());
      const held = document.activeElement === button;
      box.replaceChildren(fresh);
      if (held) box.querySelector(`form[action="${CSS.escape(form.getAttribute("action"))}"] button`)?.focus();
      if (status) status.textContent = on ? "Reaction added." : "Reaction removed.";
    } catch {
      show(button, was.on, was.count);
      button.classList.remove("is-sent");
      form.submit();
    } finally {
      busy = false;
    }
  });
}
