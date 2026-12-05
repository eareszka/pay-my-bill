// Block asks first, in place (#257): the first tap shows the question, Cancel puts the button back.
// Delegated from the document, so a card the feed adds later asks too. A block keeps its names to itself.
{
  const asking = (form, on) => {
    const ask = form.querySelector(".block-ask");
    const question = form.querySelector(".block-confirm");
    if (!ask || !question) return;
    ask.hidden = on;
    question.hidden = !on;
    (on ? question.querySelector(".btn-danger") : ask).focus();
  };

  document.addEventListener("click", (event) => {
    const ask = event.target.closest?.(".block-form .block-ask");
    if (ask) {
      event.preventDefault();
      asking(ask.closest(".block-form"), true);
      return;
    }
    const cancel = event.target.closest?.(".block-form .block-cancel");
    if (cancel) asking(cancel.closest(".block-form"), false);
  });
}
