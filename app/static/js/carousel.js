// The post hero's photos (#314): swipe the strip, tap a dot, use the side arrows, or ← → once it has focus.
// The strip scrolls natively with snap points, so a swipe works without this file; it only adds the controls.
{
  const gallery = document.querySelector(".hero-gallery");
  const strip = gallery?.querySelector(".hero-photos");
  const slides = strip ? [...strip.children] : [];
  if (gallery && strip && slides.length > 1) {
    const dots = [...gallery.querySelectorAll(".hero-dots button")];
    const prev = gallery.querySelector(".hero-prev");
    const next = gallery.querySelector(".hero-next");
    const count = gallery.querySelector("[data-hero-count]");
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)");
    let current = 0;

    const show = (index) => {
      if (index === current) return;
      current = index;
      dots.forEach((dot, i) => dot.toggleAttribute("aria-current", i === index));
      prev.disabled = index === 0;
      next.disabled = index === slides.length - 1;
      count.textContent = `Photo ${index + 1} of ${slides.length}`;
    };

    const go = (index) => {
      const target = Math.max(0, Math.min(slides.length - 1, index));
      strip.scrollTo({ left: target * strip.clientWidth, behavior: calm.matches ? "instant" : "smooth" });
      show(target);
    };

    let frame = 0;
    strip.addEventListener("scroll", () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => show(Math.round(strip.scrollLeft / strip.clientWidth)));
    }, { passive: true });

    dots.forEach((dot, i) => dot.addEventListener("click", () => go(i)));
    prev.addEventListener("click", () => go(current - 1));
    next.addEventListener("click", () => go(current + 1));
    strip.addEventListener("keydown", (event) => {
      const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
      const jump = { Home: 0, End: slides.length - 1 }[event.key];
      if (step === undefined && jump === undefined) return;
      event.preventDefault();
      go(jump ?? current + step);
    });

    gallery.querySelector(".hero-dots").hidden = false;
    prev.hidden = false;
    next.hidden = false;
  }
}
