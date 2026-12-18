/*
 * Darb - countdown on the handle verification page.
 * <strong data-countdown="300" data-expired="Time is up">  ->  "4:59", "4:58", ...
 * The server is the real judge of the deadline; this is only a hint for the student.
 */
(function () {
  "use strict";

  var el = document.querySelector("[data-countdown]");
  if (!el) return;
  var left = parseInt(el.getAttribute("data-countdown"), 10) || 0;

  function show() {
    if (left <= 0) {
      el.textContent = el.getAttribute("data-expired") || "0:00";
      return false;
    }
    var m = Math.floor(left / 60);
    var s = left % 60;
    el.textContent = m + ":" + (s < 10 ? "0" : "") + s;
    return true;
  }

  show();
  var timer = setInterval(function () {
    left -= 1;
    if (!show()) clearInterval(timer);
  }, 1000);
})();
