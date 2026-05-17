// src/examen/static/theme-bootstrap.js
// Runs synchronously in <head> before stylesheet parses. No FOUC.
(function () {
  function resolve(stored) {
    if (stored === "light" || stored === "dark") return stored;
    return (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches)
      ? "dark" : "light";
  }

  var stored = null;
  try { stored = localStorage.getItem("examen-theme"); } catch (e) { /* private mode */ }
  var resolved = resolve(stored);
  document.documentElement.setAttribute("data-theme", resolved);

  function syncToggleTitle(state, resolvedNow) {
    var btn = document.querySelector(".theme-toggle");
    if (!btn) return;
    btn.title = "Theme: " + state + (state === "auto" ? " (currently " + resolvedNow + ")" : "");
  }
  document.addEventListener("DOMContentLoaded", function () {
    syncToggleTitle(stored || "auto", resolved);
  });

  window.examenCycleTheme = function (btn) {
    var current = null;
    try { current = localStorage.getItem("examen-theme"); } catch (e) {}
    var next = current === "auto" || !current ? "light"
             : current === "light" ? "dark"
             : "auto";
    try { localStorage.setItem("examen-theme", next); } catch (e) {}
    var resolved = resolve(next === "auto" ? null : next);
    document.documentElement.setAttribute("data-theme", resolved);
    if (btn) btn.title = "Theme: " + next + (next === "auto" ? " (currently " + resolved + ")" : "");
  };
})();
