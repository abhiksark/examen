// src/examen/static/keyboard.js
// 1..5 selects the corresponding confidence chip; Enter advances the focused form.
(function () {
  function getActiveForm() {
    return document.querySelector("form.question__form");
  }

  document.addEventListener("keydown", function (e) {
    var form = getActiveForm();
    if (!form) return;

    // Don't hijack keys when the user is typing in an input or has a modifier
    var tag = (document.activeElement && document.activeElement.tagName) || "";
    if (tag === "INPUT" || tag === "TEXTAREA") return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;

    if (e.key >= "1" && e.key <= "5") {
      var input = form.querySelector('input[name="confidence"][value="' + e.key + '"]');
      if (input) {
        input.checked = true;
        input.dispatchEvent(new Event("change", { bubbles: true }));
        e.preventDefault();
      }
    } else if (e.key === "Enter") {
      var btn = form.querySelector("button[type=submit]");
      if (btn && !btn.disabled) {
        btn.click();
        e.preventDefault();
      }
    }
  });
})();
