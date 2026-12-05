// Print button on the registration letters page (kept out of inline handlers
// so the page works under a strict Content Security Policy).
document.querySelectorAll("[data-print]").forEach((button) =>
  button.addEventListener("click", () => window.print()),
);
