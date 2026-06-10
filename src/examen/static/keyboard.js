// src/examen/static/keyboard.js
// 1..5 selects the corresponding confidence chip; Enter advances the focused form.
(function () {
  function getActiveForm() {
    return document.querySelector("form.question__form");
  }

  document.addEventListener("keydown", function (e) {
    var form = getActiveForm();
    if (!form) return;

    // Don't hijack keys when the user is genuinely typing or holding a modifier.
    // Radio + checkbox inputs are explicitly INCLUDED in shortcut handling —
    // pressing "5" while focused on the first confidence radio must still
    // jump to chip 5, otherwise the merged-screen autofocus kills the
    // number-key shortcut. Only text-entry inputs short-circuit.
    var ae = document.activeElement;
    var tag = (ae && ae.tagName) || "";
    var type = (ae && ae.type) || "";
    if (tag === "TEXTAREA") return;
    if (tag === "INPUT" && type !== "radio" && type !== "checkbox") return;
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
