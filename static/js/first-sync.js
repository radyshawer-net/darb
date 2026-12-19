// Live "Analysing" page (templates/dashboard/me.html, #sync). CSP-safe: no inline JS or style="".
// Polls /me/status/ every 2.5 s: queued -> fetching -> ready, then opens the dashboard.
// The bar creeps forward between answers so the page never looks frozen.
document.addEventListener("DOMContentLoaded", () => {
  const box = document.getElementById("sync");
  if (!box || !box.dataset.statusUrl) return;
  const bar = box.querySelector("[data-bar]");
  const progress = box.querySelector("[data-progress]");
  const RANGES = { queued: [15, 35], fetching: [50, 92] };  // start, ceiling (%)
  let state = box.dataset.state;
  let width = 0;

  const setWidth = (value) => {
    width = Math.min(100, value);
    bar.style.width = width + "%";
    progress.setAttribute("aria-valuenow", String(Math.round(width)));
  };
  const show = (el, on) => { if (el) el.hidden = !on; };
  const pop = (el) => {            // fade + grow in
    if (!el) return;
    el.classList.add("scale-50", "opacity-0");
    el.hidden = false;
    requestAnimationFrame(() => requestAnimationFrame(() => el.classList.remove("scale-50", "opacity-0")));
  };
  const step = (n) => box.querySelector(`[data-step="${n}"]`);
  const icons = (li, name) => li.querySelectorAll("[data-icon]").forEach((i) => show(i, i.dataset.icon === name));
  const labels = (li, name) => li.querySelectorAll("[data-label]").forEach((l) => show(l, l.dataset.label === name));

  const render = () => {
    const [start] = RANGES[state] || [0];
    if (width < start) setWidth(start);
    if (state === "fetching") labels(step(2), "fetching");
  };

  const finish = () => {
    icons(step(2), "none"); pop(step(2).querySelector('[data-icon="done"]')); labels(step(2), "done");
    setWidth(96);
    icons(step(3), "busy"); labels(step(3), "fetching");
    setTimeout(() => {
      icons(step(3), "none"); pop(step(3).querySelector('[data-icon="done"]')); labels(step(3), "done");
      setWidth(100);
      setTimeout(() => window.location.reload(), 900);
    }, 900);
  };

  // First paint: start from 0 so the bar visibly fills, and pop the first check.
  bar.classList.remove("w-1/3", "w-2/3");
  setWidth(0);
  void bar.offsetWidth;
  pop(step(1).querySelector('[data-icon="done"]'));
  setTimeout(render, 150);

  let failures = 0;
  const poll = async () => {
    try {
      const res = await fetch(box.dataset.statusUrl, { headers: { Accept: "application/json" }, cache: "no-store" });
      if (!res.ok) throw new Error(String(res.status));
      const data = await res.json();
      failures = 0;
      if (data.state === "ready" || data.state === "no_handle") return finish();
      if (data.state !== state) { state = data.state; box.dataset.state = state; }
      render();
      const [, ceiling] = RANGES[state] || [0, 0];
      if (width < ceiling) setWidth(width + (ceiling - width) * 0.12);   // slow down near the ceiling
    } catch (e) {
      failures += 1;               // network hiccup: keep the page as it is and try again later
    }
    setTimeout(poll, failures ? Math.min(15000, 2500 * 2 ** failures) : 2500);
  };
  setTimeout(poll, 1200);
});
