// The photo viewer (#322): tap a post's photo and it opens full screen over the page, with every photo of
// that post one swipe apart. Back, ×, or Escape closes it, and the page under it hasn't moved. Without this
// script a photo opens on its own. A block keeps these names to itself.
{
  let viewer = null;
  let track = null;
  let count = null;
  let opener = null;

  const build = () => {
    viewer = document.createElement("dialog");
    viewer.className = "viewer";
    viewer.setAttribute("aria-label", "Photos");
    const close = document.createElement("button");
    close.type = "button";
    close.className = "icon-btn viewer-close";
    close.setAttribute("aria-label", "Close photos");
    close.innerHTML = '<svg class="icon" aria-hidden="true"><use href="#i-close"/></svg>';
    count = document.createElement("p");
    count.className = "viewer-count";
    count.setAttribute("aria-live", "polite");
    track = document.createElement("div");
    track.className = "viewer-track";
    const step = (by) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = `icon-btn viewer-step viewer-${by < 0 ? "back" : "next"}`;
      button.setAttribute("aria-label", by < 0 ? "Previous photo" : "Next photo");
      button.innerHTML = `<svg class="icon" aria-hidden="true"><use href="#i-${by < 0 ? "back" : "next"}"/></svg>`;
      button.addEventListener("click", () => go(at() + by));
      return button;
    };
    viewer.append(close, count, track, step(-1), step(1));
    document.body.append(viewer);
    close.addEventListener("click", () => leave());
    // Escape asks to close; Back is what closes, so history stays in step.
    viewer.addEventListener("cancel", (event) => {
      event.preventDefault();
      leave();
    });
    viewer.addEventListener("keydown", (event) => {
      if (event.key === "ArrowRight") go(at() + 1);
      if (event.key === "ArrowLeft") go(at() - 1);
    });
    track.addEventListener("scroll", () => { requestAnimationFrame(tally); }, { passive: true });
    viewer.addEventListener("close", () => { opener?.focus(); });
  };

  const slides = () => track.querySelectorAll(".viewer-slide");
  const at = () => Math.round(track.scrollLeft / Math.max(track.clientWidth, 1));
  const tally = () => {
    const total = slides().length;
    count.textContent = `${Math.min(at() + 1, total)} / ${total}`;
  };
  const go = (index) => {
    const total = slides().length;
    const to = Math.max(0, Math.min(total - 1, index));
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    track.scrollTo({ left: to * track.clientWidth, behavior: calm ? "auto" : "smooth" });
  };

  const open = (tile) => {
    if (!viewer) build();
    const group = tile.closest("[data-viewer-group]");
    const tiles = group ? [...group.querySelectorAll("a[data-viewer]")] : [tile];
    track.replaceChildren(...tiles.map((each, index) => {
      const slide = document.createElement("figure");
      slide.className = "viewer-slide";
      const image = document.createElement("img");
      image.src = each.href;
      image.alt = each.getAttribute("aria-label") || `Photo ${index + 1}`;
      image.decoding = "async";
      slide.append(image);
      return slide;
    }));
    opener = tile;
    viewer.classList.toggle("viewer-single", tiles.length < 2);
    viewer.showModal();
    track.scrollLeft = tiles.indexOf(tile) * track.clientWidth;
    tally();
    window.history.pushState({ viewer: true }, "");
  };

  const leave = () => {
    if (window.history.state?.viewer) window.history.back();
    else viewer?.close();
  };

  window.addEventListener("popstate", () => {
    if (viewer?.open) viewer.close();
  });
  // A reload never reopens the viewer, so its history entry is spent.
  if (window.history.state?.viewer) window.history.replaceState(null, "");

  document.addEventListener("click", (event) => {
    const tile = event.target.closest?.("a[data-viewer]");
    if (!tile || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return;
    event.preventDefault();
    open(tile);
  });
}
