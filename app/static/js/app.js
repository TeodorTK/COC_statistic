document.addEventListener("DOMContentLoaded", () => {
  const toggle = document.getElementById("menu-toggle");
  const menu = document.getElementById("site-menu");
  const header = document.querySelector(".site-header");

  const setMenuOpen = (open) => {
    if (!toggle || !menu || !header) return;
    header.classList.toggle("menu-open", open);
    toggle.setAttribute("aria-expanded", open ? "true" : "false");
    toggle.setAttribute("aria-label", open ? "Închide meniul" : "Deschide meniul");
  };

  if (toggle && menu) {
    toggle.addEventListener("click", () => {
      setMenuOpen(!header.classList.contains("menu-open"));
    });

    menu.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", () => setMenuOpen(false));
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") setMenuOpen(false);
    });
  }

  document.querySelectorAll(".sync-form").forEach((form) => {
    form.addEventListener("submit", () => {
      const btn = form.querySelector("button");
      if (btn) {
        btn.disabled = true;
        btn.textContent = "Se sincronizează…";
      }
    });
  });
});
