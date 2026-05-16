// src/examen/static/theme-bootstrap.js
// Runs synchronously in <head> before stylesheet parses. No FOUC.
(function () {
  var stored = null;
  try { stored = localStorage.getItem("examen-theme"); } catch (e) { /* private mode */ }
  var theme = stored;
  if (!theme || theme === "auto") {
    theme = (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches)
      ? "dark" : "light";
  }
  document.documentElement.setAttribute("data-theme", theme);
})();
