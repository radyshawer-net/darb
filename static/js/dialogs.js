// Group page dialogs (settings, delete, new invite link). CSP-safe: no inline JS.
// Without JavaScript (or without <dialog> support) the buttons are plain links to the fallback pages.
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-dialog]").forEach((opener) => {
    const dialog = document.getElementById(opener.dataset.dialog);
    if (!dialog || typeof dialog.showModal !== "function") return;
    opener.addEventListener("click", (event) => {
      event.preventDefault();
      document.querySelectorAll("dialog[open]").forEach((d) => d.close());
      dialog.showModal();
    });
  });
  document.querySelectorAll("dialog [data-close]").forEach((button) => {
    button.addEventListener("click", () => button.closest("dialog").close());
  });
  document.querySelectorAll("dialog").forEach((dialog) => {
    // A click on the backdrop lands on the <dialog> itself: close it.
    dialog.addEventListener("click", (event) => { if (event.target === dialog) dialog.close(); });
  });
});
