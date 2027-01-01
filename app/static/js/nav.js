// Moving around (#322). Back steps back through history when that's where you came from, so the page you
// return to keeps its place. A card grows into its post and shrinks home again. Chip in and Chat slide up over
// the post as sheets and down off it. "…" menus close on a tap outside or Escape. Loaded in <head> without
// defer, so pageswap and pagereveal are heard in time. A block keeps these names to itself.
{
  const POST = /^\/posts\/(\d+)$/;
  const SHEET = /^(\/posts\/\d+)\/(chip-in|chat)$/;
  const calm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const pathOf = (url) => { try { return new URL(url, window.location.href).pathname; } catch { return null; } };
  const plain = (event) => !(event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0);

  // Back and a sheet's ×: history when the page before is where they lead, else the link itself.
  document.addEventListener("click", (event) => {
    const link = event.target.closest?.("a[data-back], a.sheet-close");
    if (!link || !plain(event)) return;
    let from = null;
    try { from = new URL(document.referrer); } catch {}
    const to = new URL(link.href);
    if (from && from.origin === to.origin && from.pathname === to.pathname && from.search === to.search && window.history.length > 1) {
      event.preventDefault();
      window.history.back();
    }
  });

  // The card you tap and the post it opens share one name, so the card grows into the post and Back
  // shrinks it home. Names go on just before the pages swap and come off once the move is done, so no
  // two cards on a page ever share one.
  const named = new Set();
  const name = (element, id) => {
    if (!element) return;
    element.style.viewTransitionName = `post-${id}`;
    named.add(element);
  };
  const unname = () => {
    named.forEach((element) => { element.style.viewTransitionName = ""; });
    named.clear();
  };

  window.addEventListener("pageswap", (event) => {
    if (!event.viewTransition || calm()) return;
    const to = pathOf(event.activation?.entry?.url);
    const here = window.location.pathname;
    const opening = to && POST.exec(to);
    if (opening) {
      name(document.getElementById(`post-${opening[1]}`), opening[1]);
      return;
    }
    const leaving = POST.exec(here);
    // Leaving a post for anywhere but its own sheets: the post shrinks back into its card.
    if (leaving && to && !SHEET.test(to)) name(document.querySelector(".post-detail"), leaving[1]);
  });

  window.addEventListener("pagereveal", (event) => {
    unname();
    if (!event.viewTransition) return;
    const from = pathOf(window.navigation?.activation?.from?.url ?? document.referrer);
    const here = window.location.pathname;
    const sheetHere = SHEET.exec(here);
    const sheetFrom = from && SHEET.exec(from);
    if (sheetHere && sheetHere[1] === from) {
      event.viewTransition.types.add("sheet-open");
      return;
    }
    if (sheetFrom && sheetFrom[1] === here) {
      event.viewTransition.types.add("sheet-close");
      return;
    }
    if (calm()) return;
    const post = POST.exec(here);
    if (post && from && !SHEET.test(from)) name(document.querySelector(".post-detail"), post[1]);
    const back = from && POST.exec(from);
    if (back) name(document.getElementById(`post-${back[1]}`), back[1]);
    event.viewTransition.finished?.then(unname, unname);
  });

  // A page restored from the back/forward cache comes back clean: no names left on, no sheet half pulled.
  window.addEventListener("pageshow", () => {
    unname();
    const page = document.querySelector("main");
    if (page) page.style.transform = "";
  });

  // "…" menus are details elements: one open at a time, and a tap outside or Escape closes it.
  const openMenus = () => document.querySelectorAll("details.menu[open]");
  document.addEventListener("click", (event) => {
    const inside = event.target.closest?.("details.menu");
    openMenus().forEach((menu) => {
      if (menu !== inside) menu.open = false;
    });
    // A tap on the sheet's dimmed backdrop lands on the details itself.
    if (inside && event.target === inside) inside.open = false;
  });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    openMenus().forEach((menu) => {
      menu.open = false;
      menu.querySelector("summary")?.focus();
    });
  });

  // One finger pulling down from the very top of the page. onMove hears how far (0 when the pull lapses)
  // and onEnd hears where it was let go. The sheet below and pull.js (#412) both ride on it.
  const trackPull = ({ allow = () => true, onMove, onEnd }) => {
    const top = () => Math.max(document.body.scrollTop, document.documentElement.scrollTop) <= 0;
    let pull = null;

    document.addEventListener("touchstart", (event) => {
      const [touch] = event.touches;
      pull = event.touches.length === 1 && top() && allow(event) ? { x: touch.clientX, y: touch.clientY, dy: 0 } : null;
    }, { passive: true });

    document.addEventListener("touchmove", (event) => {
      if (!pull) return;
      const [touch] = event.touches;
      const dy = touch.clientY - pull.y;
      pull.dy = dy < 0 || !top() || Math.abs(touch.clientX - pull.x) > dy ? 0 : dy;
      onMove(pull.dy);
    }, { passive: true });

    const release = () => {
      if (!pull) return;
      const { dy } = pull;
      pull = null;
      onEnd(dy);
    };
    document.addEventListener("touchend", release);
    document.addEventListener("touchcancel", release);
  };
  window.yearnlyTrackPull = trackPull;

  // Pull a sheet (Chip in, Chat) down from its top to slide it back to the post.
  document.addEventListener("DOMContentLoaded", () => {
    if (!SHEET.test(window.location.pathname)) return;
    const page = document.querySelector("main");
    const close = document.querySelector("a.sheet-close");
    if (!page || !close) return;
    trackPull({
      onMove: (dy) => { page.style.transform = dy && !calm() ? `translateY(${dy / 2}px)` : ""; },
      onEnd: (dy) => {
        if (dy > 100) {
          close.click();
          return;
        }
        if (!dy || calm()) return;
        const from = page.style.transform;
        page.style.transform = "";
        page.animate?.([{ transform: from }, { transform: "none" }], { duration: 200, easing: "cubic-bezier(0.16, 1, 0.3, 1)" });
      },
    });
  });
}
