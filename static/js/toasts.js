// Toast messages: close button + auto-hide (errors stay until closed). CSP-safe: no inline JS.
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-toast]").forEach((toast) => {
    const hide = () => {
      toast.classList.add("opacity-0", "translate-y-2");
      setTimeout(() => toast.remove(), 300);
    };
    toast.querySelector("[data-toast-close]")?.addEventListener("click", hide);
    if (toast.dataset.autohide === "1") setTimeout(hide, 5000);
  });
});
