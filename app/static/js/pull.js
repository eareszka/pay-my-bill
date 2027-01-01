// Pull to refresh on the section screens (#412): pull down from the top of Feed, Discover, Leaders or
// Activity and let go past the mark to reload. The page follows your finger at half speed and a small
// circle rides down on top of it, turning green once letting go will reload. With reduced motion the page
// stays put and the circle simply shows. Touch only; without this script the page reloads the usual way.
{
  const READY = 140; // how far the finger travels before letting go reloads
  const REST = 64; // where the circle waits while the page reloads
  const calm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const track = window.yearnlyTrackPull;
  const page = document.querySelector("main");

  if (track && page && "ontouchstart" in window) {
    // The browser's own rubber band and pull-to-refresh would stack with ours.
    document.documentElement.style.overscrollBehaviorY = "none";

    const mark = document.createElement("div");
    mark.className = "pull-mark";
    mark.setAttribute("aria-hidden", "true");
    mark.innerHTML = '<svg class="icon"><use href="#i-refresh"/></svg>';
    document.body.append(mark);
    const status = document.createElement("p");
    status.className = "sr-only";
    status.setAttribute("role", "status");
    document.body.append(status);
    let reloading = false;

    const place = (dy) => {
      const drop = Math.min(dy / 2, READY / 2 + 14);
      mark.classList.toggle("is-shown", dy > 0);
      mark.classList.toggle("is-ready", dy >= READY);
      if (calm()) return;
      // The circle rides on top of the page as it comes down, and shows once the gap has room for it.
      mark.style.opacity = String(Math.max(0, Math.min(1, (drop - 30) / 14)));
      mark.style.transform = `translateY(${drop}px) rotate(${Math.round(dy * 1.6)}deg)`;
      page.style.transform = dy ? `translateY(${drop}px)` : "";
    };

    const settle = () => {
      mark.classList.remove("is-shown", "is-ready");
      if (calm()) return;
      const timing = { duration: 220, easing: "cubic-bezier(0.16, 1, 0.3, 1)" };
      const [from, markFrom] = [page.style.transform, mark.style.transform];
      const shown = mark.style.opacity;
      page.style.transform = "";
      mark.style.transform = "";
      mark.style.opacity = "";
      if (from) page.animate?.([{ transform: from }, { transform: "none" }], timing);
      if (markFrom) mark.animate?.([{ transform: markFrom, opacity: shown }, { transform: "translateY(0)", opacity: 0 }], timing);
    };

    const reload = () => {
      reloading = true;
      status.textContent = "Refreshing";
      mark.classList.add("is-shown", "is-ready", "is-loading");
      if (!calm()) {
        mark.style.transform = `translateY(${REST}px)`;
        mark.style.opacity = "1";
        page.style.transform = `translateY(${REST}px)`;
      }
      // The feed's address remembers how far you had scrolled (?through=); a refresh starts it over.
      const fresh = new URL(window.location.href);
      ["through", "after", "t", "undo", "fragment"].forEach((key) => fresh.searchParams.delete(key));
      if (fresh.href === window.location.href) window.location.reload();
      else window.location.replace(fresh);
    };

    track({
      // Not while a menu is open, and not from inside something that scrolls or takes typing itself.
      allow: (event) => !reloading && !document.querySelector("details.menu[open]") && !event.target.closest?.("input, textarea, select, .viewer, [data-no-pull]"),
      onMove: (dy) => { if (!reloading) place(dy); },
      onEnd: (dy) => {
        if (reloading) return;
        if (dy >= READY) reload();
        else settle();
      },
    });

    // Back to a page the browser kept: nothing is left pulled.
    window.addEventListener("pageshow", (event) => {
      if (!event.persisted) return;
      reloading = false;
      status.textContent = "";
      mark.classList.remove("is-shown", "is-ready", "is-loading");
      mark.style.transform = "";
      mark.style.opacity = "";
      page.style.transform = "";
    });
  }
}
