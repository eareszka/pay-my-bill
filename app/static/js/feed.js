// The feed (#322, ADR 0021): the next page of cards loads as you near the end, and the address keeps up
// (?through=), so a reload or a Back that misses the page cache rebuilds the same cards. Show less works in
// place, with Undo. Without this script, "More posts" is a plain link and Show less reloads the feed.
{
  const feed = document.querySelector("[data-feed]");
  const status = document.querySelector("[data-feed-status]");
  const LOAD_AHEAD = "900px 0px";
  // Show less and Undo tell the server they're kept in place, so it answers 204, not a redirect.
  const INLINE = { "X-Requested-With": "fetch" };
  let loading = false;

  const say = (words) => { if (status) status.textContent = words; };

  // The address names the last card loaded, so the server can rebuild everything up to it.
  const remember = () => {
    const cards = feed.querySelectorAll(".post-card[data-cursor]");
    const last = cards[cards.length - 1];
    if (!last) return;
    const url = new URL(window.location.href);
    url.pathname = "/feed";
    ["after", "t", "undo", "fragment"].forEach((key) => url.searchParams.delete(key));
    url.searchParams.set("through", last.dataset.cursor);
    window.history.replaceState(window.history.state, "", url);
  };

  const load = async (more) => {
    if (loading) return;
    loading = true;
    more.classList.remove("is-error");
    more.classList.add("is-loading");
    more.setAttribute("aria-busy", "true");
    more.textContent = "Loading more posts";
    try {
      const url = new URL(more.href);
      url.searchParams.set("fragment", "1");
      const response = await fetch(url, { credentials: "same-origin", headers: { Accept: "text/html" } });
      if (!response.ok) throw new Error(String(response.status));
      const page = document.createRange().createContextualFragment(await response.text());
      // A card folded by Show less comes back further down, where the feed now puts it; the
      // hidden copy higher up gives way to it.
      page.querySelectorAll(".post-card").forEach((card) => {
        const earlier = document.getElementById(card.id);
        if (earlier?.hidden) earlier.remove();
      });
      const count = page.querySelectorAll(".post-card").length;
      more.replaceWith(page);
      remember();
      say(count ? `${count} more ${count === 1 ? "post" : "posts"} loaded.` : "That's every open post.");
      watch();
    } catch {
      more.classList.remove("is-loading");
      more.classList.add("is-error");
      more.removeAttribute("aria-busy");
      more.textContent = "Couldn't load more. Try again";
    } finally {
      loading = false;
    }
  };

  const seen = "IntersectionObserver" in window
    ? new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting || entry.target.classList.contains("is-error")) return;
        seen.unobserve(entry.target);
        load(entry.target);
      });
    }, { rootMargin: LOAD_AHEAD })
    : null;
  const watch = () => {
    const more = feed.querySelector("[data-feed-more]");
    if (more && seen) seen.observe(more);
  };

  // Show less in place: the card folds to a note with Undo, and that category's other cards step aside.
  const fold = (form) => {
    const card = form.closest(".post-card");
    const category = card?.dataset.category;
    if (!card || !category) return null;
    const label = form.querySelector("button")?.textContent.trim().replace(/^Show less\s*/, "") || "these";
    const note = document.createElement("div");
    note.className = "feed-note";
    note.setAttribute("role", "status");
    const words = document.createElement("p");
    words.textContent = `You'll see ${label} posts later in your feed. None are hidden.`;
    const undo = document.createElement("button");
    undo.type = "button";
    undo.className = "btn btn-secondary";
    undo.textContent = "Undo";
    note.append(words, undo);
    const hidden = [...feed.querySelectorAll(`.post-card[data-category="${CSS.escape(category)}"]:not([data-top])`)];
    hidden.forEach((each) => { each.hidden = true; });
    card.before(note);
    undo.addEventListener("click", async () => {
      const body = new FormData();
      body.set("csrf_token", form.querySelector('input[name="csrf_token"]')?.value ?? "");
      undo.disabled = true;
      try {
        const response = await fetch(`/feed/more/${encodeURIComponent(category)}`, { method: "POST", body, credentials: "same-origin", headers: INLINE });
        if (!response.ok) throw new Error(String(response.status));
        hidden.forEach((each) => { each.hidden = false; });
        note.remove();
        card.querySelector(".post-title a")?.focus();
      } catch {
        undo.disabled = false;
      }
    });
    undo.focus();
    return note;
  };

  if (feed) {
    watch();
    feed.addEventListener("click", (event) => {
      const more = event.target.closest?.("[data-feed-more]");
      if (!more || event.metaKey || event.ctrlKey || event.shiftKey) return;
      event.preventDefault();
      load(more);
    });
    feed.addEventListener("submit", async (event) => {
      const form = event.target;
      if (!form.matches?.('form[action*="/feed/less/"]')) return;
      event.preventDefault();
      form.closest("details")?.removeAttribute("open");
      try {
        const response = await fetch(form.action, { method: "POST", body: new FormData(form), credentials: "same-origin", headers: INLINE });
        if (!response.ok) throw new Error(String(response.status));
        fold(form);
      } catch {
        form.submit();
      }
    });
  }
}
