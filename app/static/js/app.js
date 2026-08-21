document.addEventListener("DOMContentLoaded", () => {
  const form = document.querySelector(".sync-form");
  if (!form) return;
  form.addEventListener("submit", () => {
    const btn = form.querySelector("button");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "Se sincronizează…";
    }
  });
});
