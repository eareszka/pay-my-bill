// Moving around (#322). Back steps back through history when that's where you came from, so the page you
// return to keeps its place. A card grows into its post and shrinks home again. Chip in and Chat slide up over
// the post as sheets and down off it. Any other detail screen pushes in from the right and slides back out
// (#411). "…" menus close on a tap outside or Escape. Loaded in <head> without defer, so pageswap and
// pagereveal are heard in time. A block keeps these names to itself.
{
  const POST = /^\/posts\/(\d+)$/;
  const SHEET = /^(\/posts\/\d+)\/(chip-in|chat)$/;
  const calm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const pathOf = (url) => { try { return new URL(url, window.location.href).pathname; } catch { return null; } };
  const plain = (event) => !(event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0);
  // Safari slides the page itself when you swipe back from the edge, so our own move would play on top of it.
  const ios = /iP(hone|ad|od)/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);

  // Short notes from one page to the next, kept in sessionStorage and good for a few seconds.
  const BACK = "nav-back";
  const LINK = "nav-link";
  const MOVE = "nav-move";
  const PAIR = "nav-pair";
  const note = (key, value) => { try { sessionStorage.setItem(key, JSON.stringify({ at: Date.now(), ...value })); } catch {} };
  const take = (key, within) => {
    try {
      const found = JSON.parse(sessionStorage.getItem(key));
      sessionStorage.removeItem(key);
      return found && Date.now() - found.at <= within ? found : null;
    } catch { return null; }
  };

  // A push or a pop follows a tap on a link, never a form that lands back on its own page.
  document.addEventListener("click", (event) => {
    const link = event.target.closest?.("a[href]");
    if (!link || !plain(event)) return;
    note(link.matches("a[data-back], a.sheet-close") ? BACK : LINK, {});
  }, true);
  document.addEventListener("submit", () => { take(LINK, 0); take(BACK, 0); }, true);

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
    // The tap may be a while ago by now: a slow page swaps in long after it.
    const tapped = take(BACK, 30000);
    const linked = take(LINK, 30000);
    if (!event.viewTransition || calm()) return;
    const activation = event.activation;
    const traverse = activation?.navigationType === "traverse";
    // Back with no tap on our Back pill is the browser's own: on an iPhone, the swipe from the edge.
    if (traverse && !tapped && ios) {
      event.viewTransition.skipTransition();
      return;
    }
    const back = Boolean(tapped) || (traverse && activation.entry?.index < activation.from?.index);
    const to = pathOf(activation?.entry?.url);
    const here = window.location.pathname;
    const move = { back, link: Boolean(tapped || linked || traverse), detail: document.body.classList.contains("detail"), pair: false };
    const opening = to && POST.exec(to);
    const leaving = POST.exec(here);
    if (opening) {
      const card = document.getElementById(`post-${opening[1]}`);
      name(card, opening[1]);
      move.pair = Boolean(card);
    } else if (back && leaving && to && !SHEET.test(to) && take(PAIR, Infinity)?.id === leaving[1]) {
      // Going back from a post that grew out of a card: it shrinks back into the card.
      name(document.querySelector(".post-detail"), leaving[1]);
      move.pair = true;
    }
    note(MOVE, move);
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
    const move = take(MOVE, 5000);
    const post = POST.exec(here);
    // The post grows only out of a card the page before had; any other way in, it pushes like the rest.
    if (post && from && !SHEET.test(from) && move?.pair) {
      name(document.querySelector(".post-detail"), post[1]);
      note(PAIR, { id: post[1] });
    }
    const back = from && POST.exec(from);
    if (back && move?.pair) name(document.getElementById(`post-${back[1]}`), back[1]);
    // Detail screens push in from the right and slide back out; sections and forms just cut.
    if (!named.size && move?.link && from !== here) {
      if (move.back && move.detail) event.viewTransition.types.add("pop");
      else if (!move.back && document.body.classList.contains("detail")) event.viewTransition.types.add("push");
    }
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

  // Pull a sheet (Chip in, Chat) down from its top to slide it back to the post.
  document.addEventListener("DOMContentLoaded", () => {
    if (!SHEET.test(window.location.pathname)) return;
    const page = document.querySelector("main");
    const close = document.querySelector("a.sheet-close");
    if (!page || !close) return;
    const top = () => Math.max(document.body.scrollTop, document.documentElement.scrollTop) <= 0;
    let pull = null;

    document.addEventListener("touchstart", (event) => {
      const [touch] = event.touches;
      pull = event.touches.length === 1 && top() ? { x: touch.clientX, y: touch.clientY, dy: 0 } : null;
    }, { passive: true });

    document.addEventListener("touchmove", (event) => {
      if (!pull) return;
      const [touch] = event.touches;
      const dy = touch.clientY - pull.y;
      if (dy < 0 || !top() || Math.abs(touch.clientX - pull.x) > dy) {
        pull.dy = 0;
        page.style.transform = "";
        return;
      }
      pull.dy = dy;
      if (!calm()) page.style.transform = `translateY(${dy / 2}px)`;
    }, { passive: true });

    const release = () => {
      if (!pull) return;
      const { dy } = pull;
      pull = null;
      if (dy > 100) {
        close.click();
        return;
      }
      if (!dy || calm()) return;
      const from = page.style.transform;
      page.style.transform = "";
      page.animate?.([{ transform: from }, { transform: "none" }], { duration: 200, easing: "cubic-bezier(0.16, 1, 0.3, 1)" });
    };
    document.addEventListener("touchend", release);
    document.addEventListener("touchcancel", release);
  });
}
