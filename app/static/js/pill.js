// A row of pills (the tab bar, the feed filter, Leaders, You) slides its current pill over from the tab
// you just left, Instagram-style (#227). Labels never move. Without this, the pill simply lands.
// A tapped section answers at once (#410): it turns current and the pill sets off before the next page
// arrives, and that page picks the slide up where this one left it.
// Loaded in <head> without defer, so pagereveal is heard before the first frame.
// A block keeps these names out of the global scope the other classic scripts share.
{
  const KEY = "pill-from";
  const ROW = "nav.tabs, .topbar > nav";
  const CURRENT = 'a[aria-current="page"]';

  // The link's edges as distances from its row's edges, so they carry across pages.
  const edges = (row, link) => {
    const r = row.getBoundingClientRect();
    const l = link.getBoundingClientRect();
    return { left: l.left - r.left, right: r.right - l.right, top: l.top - r.top, bottom: r.bottom - l.bottom };
  };

  // The sections and tab rows that answer a tap themselves. Log in and Sign up lead out of the bar.
  const ANSWERS = ".nav-main a, .nav-post a, .nav-bell, .nav-user, nav.tabs a";
  const DURATION = 220;
  const calm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // The pill travels from the edges it had to the row's current link. `elapsed` joins a slide the
  // page before had already started.
  const travel = (row, link, from, elapsed = 0) => {
    if (!link.animate || elapsed >= DURATION) return;
    const to = edges(row, link);
    const near = (a, b) => Math.abs((a ?? b) - b) <= 4;
    // Along a row it slides sideways; down the desktop dock (#322) it slides up or down. A circle
    // on another line and another column (your circle at the top right) just lands (#321).
    const across = near(from.top, to.top) && near(from.bottom, to.bottom);
    const down = near(from.left, to.left) && near(from.right, to.right);
    if (across === down) return;
    const pill = getComputedStyle(link, "::before");
    const [a, b] = across ? ["left", "right"] : ["top", "bottom"];
    const start = parseFloat(pill[a]);
    const end = parseFloat(pill[b]);
    if (!Number.isFinite(start) || !Number.isFinite(end)) return;
    const timing = { duration: DURATION, easing: "cubic-bezier(0.16, 1, 0.3, 1)" };
    const moves = [link.animate(
      [{ [a]: `${start + from[a] - to[a]}px`, [b]: `${end + from[b] - to[b]}px` }, { [a]: `${start}px`, [b]: `${end}px` }],
      { ...timing, pseudoElement: "::before" },
    )];
    // The label turns white as the pill arrives, not before.
    const other = row.querySelector(`a:not(${CURRENT})`);
    if (other) moves.push(link.animate([{ color: getComputedStyle(other).color }, {}], timing));
    moves.forEach((move) => { move.currentTime = elapsed; });
    // The travelling pill rides over the circles it passes, whichever way it goes.
    link.style.zIndex = "1";
    const land = () => { link.style.zIndex = ""; };
    moves[0].finished.then(land, land);
  };

  let went = null;
  document.addEventListener("click", (event) => {
    const link = event.target.closest?.("a[href]");
    const row = link?.closest(ROW);
    const current = row?.querySelector(CURRENT);
    if (!current || current === link) return;
    const plain = !(event.defaultPrevented || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0 || link.target);
    const moved = plain && link.matches(ANSWERS);
    const from = { row: row.getAttribute("aria-label"), at: Date.now(), moved, ...edges(row, current) };
    try {
      sessionStorage.setItem(KEY, JSON.stringify(from));
    } catch {}
    if (!moved) return;
    // A second tap while the first page is still coming takes over from it.
    went?.link.classList.remove("is-going");
    current.removeAttribute("aria-current");
    link.setAttribute("aria-current", "page");
    // The waiting look waits 400ms itself, so a quick page never shows it.
    link.classList.add("is-going");
    went = { current: went?.current ?? current, link };
    if (!calm()) travel(row, link, from);
  });

  // A page brought back from the back/forward cache shows the section it is, not the one tapped on the way out.
  window.addEventListener("pageshow", (event) => {
    if (!event.persisted || !went) return;
    went.link.getAnimations?.({ subtree: true }).forEach((move) => move.cancel());
    document.querySelectorAll(".is-going").forEach((each) => each.classList.remove("is-going"));
    went.link.removeAttribute("aria-current");
    went.current.setAttribute("aria-current", "page");
    went = null;
  });

  const slide = () => {
    let from;
    try {
      from = JSON.parse(sessionStorage.getItem(KEY));
    } catch { return true; }
    if (!from || Date.now() - from.at > 3000 || calm()) return true;
    const row = [...document.querySelectorAll(ROW)].find((each) => each.getAttribute("aria-label") === from.row);
    const link = row?.querySelector(CURRENT);
    if (!link) return false;
    try { sessionStorage.removeItem(KEY); } catch {}
    travel(row, link, from, from.moved ? Date.now() - from.at : 0);
    return true;
  };

  const reveal = () => {
    if (!slide() && document.readyState === "loading") document.addEventListener("DOMContentLoaded", slide, { once: true });
  };
  if ("onpagereveal" in window) window.addEventListener("pagereveal", reveal);
  else document.addEventListener("DOMContentLoaded", slide, { once: true });
}
