// Mobile side menu: open/close, Esc, backdrop click, focus handling. CSP-safe (no inline JS).
document.addEventListener("DOMContentLoaded", () => {
  const panel = document.getElementById("mobile-nav");
  const openBtn = document.getElementById("nav-open");
  if (!panel || !openBtn) return;

  const close = () => {
    if (panel.hidden) return;
    panel.hidden = true;
    openBtn.setAttribute("aria-expanded", "false");
    document.body.classList.remove("overflow-hidden");
    openBtn.focus();
  };

  openBtn.addEventListener("click", () => {
    panel.hidden = false;
    openBtn.setAttribute("aria-expanded", "true");
    document.body.classList.add("overflow-hidden");
    panel.querySelector("nav a, nav button:not([data-nav-close])")?.focus();
  });

  panel.querySelectorAll("[data-nav-close]").forEach((el) => el.addEventListener("click", close));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
  // Rotating a tablet to desktop width: close the mobile menu.
  window.matchMedia("(min-width: 40rem)").addEventListener("change", (e) => { if (e.matches) close(); });
});
