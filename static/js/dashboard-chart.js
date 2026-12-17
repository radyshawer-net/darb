/*
 * Darb - weakness chart on the student dashboard.
 *
 * Reads the JSON that templates/partials/weakness_chart.html writes with
 * {{ chart|json_script:"weakness-chart-data" }}:
 *   { "labels": ["math", ...], "solved": [3, ...], "failed": [5, ...] }
 * and draws a horizontal stacked bar per topic (solved vs failed).
 *
 * No inline script, so it works with a strict Content-Security-Policy.
 * Needs static/js/vendor/chart.umd.js (Chart.js 4, MIT) loaded first.
 */
(function () {
  "use strict";

  function cssVar(name, fallback) {
    var value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return value || fallback;
  }

  function init() {
    var canvas = document.getElementById("weakness-chart");
    var dataEl = document.getElementById("weakness-chart-data");
    if (!canvas || !dataEl || typeof Chart === "undefined") return;

    var data;
    try {
      data = JSON.parse(dataEl.textContent);
    } catch (e) {
      return;
    }
    if (!data || !data.labels || !data.labels.length) return;

    var rtl = (document.documentElement.getAttribute("dir") || "").toLowerCase() === "rtl";
    var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    // Brand colours. Salma's input.css defines these in @theme; fallbacks keep
    // the chart correct even before that file exists.
    var teal = cssVar("--color-teal", "#0D9488");
    var goal = cssVar("--color-goal", "#F59E0B");
    var muted = cssVar("--color-slate-600", "#475569");
    var grid = cssVar("--color-slate-200", "#E2E8F0");

    Chart.defaults.font.family = "'Cairo', 'Space Grotesk', system-ui, sans-serif";
    Chart.defaults.color = muted;

    new Chart(canvas, {
      type: "bar",
      data: {
        labels: data.labels,
        datasets: [
          {
            label: canvas.dataset.labelSolved || "Solved",
            data: data.solved,
            backgroundColor: teal,
            borderRadius: 4,
            stack: "topic"
          },
          {
            label: canvas.dataset.labelFailed || "Failed",
            data: data.failed,
            backgroundColor: goal,
            borderRadius: 4,
            stack: "topic"
          }
        ]
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        animation: reduceMotion ? false : { duration: 400 },
        scales: {
          x: {
            stacked: true,
            beginAtZero: true,
            reverse: rtl, // bars grow from the right in Arabic
            ticks: { precision: 0 },
            grid: { color: grid }
          },
          y: {
            stacked: true,
            position: rtl ? "right" : "left",
            grid: { display: false }
          }
        },
        plugins: {
          legend: {
            position: "bottom",
            rtl: rtl,
            textDirection: rtl ? "rtl" : "ltr",
            labels: { usePointStyle: true, boxWidth: 8 }
          },
          tooltip: {
            rtl: rtl,
            textDirection: rtl ? "rtl" : "ltr"
          }
        }
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
