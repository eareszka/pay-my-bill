// A signed-in page that Back brings out of the browser's page cache reloads if its login has
// ended or another has started since it was shown, so the site decides what it shows (#344).
window.addEventListener("pageshow", (event) => {
  if (!event.persisted) return;
  const mark = document.querySelector('meta[name="signed-in-as"]')?.content;
  if (mark && !document.cookie.split("; ").includes(`signed_in_as=${mark}`)) {
    document.documentElement.style.visibility = "hidden";
    location.reload();
  }
});
