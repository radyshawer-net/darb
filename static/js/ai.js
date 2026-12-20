// AI windows (hint for a suggested problem, lesson plan for a group). CSP-safe: no inline JS.
// Answers are shown with textContent (never HTML). POST with the CSRF token from the window's hidden form.
// Opening/closing (data-close, backdrop) is handled by dialogs.js.
document.addEventListener("DOMContentLoaded", () => {
  const post = async (url, dialog) => {
    const token = dialog.querySelector("[data-ai-csrf] input[name=csrfmiddlewaretoken]").value;
    const res = await fetch(url, { method: "POST", headers: { Accept: "application/json", "X-CSRFToken": token } });
    const data = await res.json().catch(() => ({}));
    if (res.ok && data.text) return { text: data.text };
    return { error: data.error || dialog.dataset.error };
  };
  const paragraph = (text, cls) => {
    const p = document.createElement("p");
    p.className = cls;
    p.textContent = text;
    return p;
  };
  const openOnly = (dialog) => {
    document.querySelectorAll("dialog[open]").forEach((d) => d.close());
    dialog.showModal();
  };

  // ---- Hint: steps 1 -> 2 -> 3 in one window ----
  const hint = document.getElementById("hint-dialog");
  if (hint && typeof hint.showModal === "function") {
    const title = hint.querySelector("[data-hint-title]");
    const body = hint.querySelector("[data-hint-body]");
    const loading = hint.querySelector("[data-hint-loading]");
    const next = hint.querySelector("[data-hint-next]");
    const open = hint.querySelector("[data-hint-open]");
    const pills = hint.querySelectorAll("[data-step-pill]");
    let url = "";
    let level = 0;
    let busy = false;

    const paint = () => pills.forEach((p) => {
      const on = Number(p.dataset.stepPill) <= level;
      p.classList.toggle("bg-teal-dark", on);
      p.classList.toggle("text-white", on);
      p.classList.toggle("bg-slate-100", !on);
      p.classList.toggle("text-slate-500", !on);
    });

    const load = async () => {
      if (busy || level >= 3) return;
      busy = true;
      next.disabled = true;
      loading.hidden = false;
      const wanted = level + 1;
      let answer;
      try {
        answer = await post(url.replace(/\/\d+\/$/, `/${wanted}/`), hint);
      } catch (e) {
        answer = { error: hint.dataset.error };
      }
      if (answer.text) {
        level = wanted;
        body.appendChild(paragraph(answer.text, "whitespace-pre-line rounded-xl bg-paper p-3"));
      } else {
        body.appendChild(paragraph(answer.error, "text-red-700"));
      }
      loading.hidden = true;
      paint();
      next.hidden = level >= 3;
      next.disabled = false;
      busy = false;
    };

    document.querySelectorAll("[data-hint-url]").forEach((button) => {
      button.addEventListener("click", () => {
        url = button.dataset.hintUrl;
        level = 0;
        body.replaceChildren();
        title.textContent = `${button.dataset.hintName} · ${button.dataset.hintKey}`;
        open.href = button.dataset.hintHref;
        next.hidden = false;
        paint();
        openOnly(hint);
        load();
      });
    });
    next.addEventListener("click", load);
  }

  // ---- Lesson plan: asked once, then shown again from the page ----
  const plan = document.getElementById("plan-dialog");
  const planButton = document.querySelector("[data-plan-url]");
  if (plan && planButton && typeof plan.showModal === "function") {
    const body = plan.querySelector("[data-plan-body]");
    const loading = plan.querySelector("[data-plan-loading]");
    let done = false;
    planButton.addEventListener("click", async () => {
      openOnly(plan);
      if (done || !loading.hidden) return;
      body.replaceChildren();
      loading.hidden = false;
      let answer;
      try {
        answer = await post(planButton.dataset.planUrl, plan);
      } catch (e) {
        answer = { error: plan.dataset.error };
      }
      loading.hidden = true;
      if (answer.text) {
        done = true;
        answer.text.split("\n").map((l) => l.trim()).filter(Boolean).forEach((line) => {
          const m = line.match(/^([^:：]{2,40}?)\s*[:：]\s*(.+)$/);
          if (!m) return body.appendChild(paragraph(line, ""));
          const card = document.createElement("div");
          card.className = "rounded-xl bg-paper p-3";
          card.appendChild(paragraph(m[1], "font-bold text-ink"));
          card.appendChild(paragraph(m[2], "mt-1"));
          body.appendChild(card);
        });
      } else {
        body.appendChild(paragraph(answer.error, "text-red-700"));
      }
    });
  }
});
