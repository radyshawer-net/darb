/*
 * Darb - copy button: <button data-copy="input-id" data-done="Copied">.
 * Works on http too (falls back to execCommand when the Clipboard API is not available).
 */
(function () {
  "use strict";

  document.addEventListener("click", function (event) {
    var button = event.target.closest("[data-copy]");
    if (!button) return;
    var field = document.getElementById(button.getAttribute("data-copy"));
    if (!field) return;

    function done() {
      var text = button.getAttribute("data-done");
      if (!text) return;
      var original = button.textContent;
      button.textContent = text;
      setTimeout(function () { button.textContent = original; }, 1500);
    }

    function fallback() {
      field.focus();
      field.select();
      try {
        if (document.execCommand("copy")) done();
      } catch (e) { /* the text stays selected, the user can copy it by hand */ }
    }

    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(field.value).then(done, fallback);
    } else {
      fallback();
    }
  });
})();
