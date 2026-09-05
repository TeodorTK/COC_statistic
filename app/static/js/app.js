/* COC Stats — interacțiuni UI: sidebar, tabele sortabile/filtrabile, countdown war */
(() => {
  "use strict";

  const root = document.documentElement;

  /* ---------- Sidebar: restrângere (desktop) + sertar (mobil) ---------- */
  const initSidebar = () => {
    const collapseBtn = document.getElementById("collapse-btn");
    const menuToggle = document.getElementById("menu-toggle");
    const scrim = document.getElementById("scrim");
    const icon = collapseBtn && collapseBtn.querySelector("use");

    const paintCollapseIcon = () => {
      if (!icon) return;
      const collapsed = root.dataset.sidebar === "collapsed";
      icon.setAttribute("href", collapsed ? "#i-chevrons-right" : "#i-chevrons-left");
      collapseBtn.setAttribute("aria-label", collapsed ? "Extinde meniul" : "Restrânge meniul");
    };
    paintCollapseIcon();

    if (collapseBtn) {
      collapseBtn.addEventListener("click", () => {
        const collapsed = root.dataset.sidebar === "collapsed";
        if (collapsed) delete root.dataset.sidebar;
        else root.dataset.sidebar = "collapsed";
        try { localStorage.setItem("coc:sidebar", collapsed ? "expanded" : "collapsed"); } catch (e) {}
        paintCollapseIcon();
      });
    }

    const setDrawer = (open) => {
      document.body.classList.toggle("nav-open", open);
      if (menuToggle) menuToggle.setAttribute("aria-expanded", open ? "true" : "false");
    };
    if (menuToggle) menuToggle.addEventListener("click", () => setDrawer(!document.body.classList.contains("nav-open")));
    if (scrim) scrim.addEventListener("click", () => setDrawer(false));
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") setDrawer(false); });
    document.querySelectorAll(".side-link").forEach((a) => a.addEventListener("click", () => setDrawer(false)));
  };

  /* ---------- Buton sync: feedback imediat ---------- */
  const initSyncForms = () => {
    document.querySelectorAll(".sync-form").forEach((form) => {
      form.addEventListener("submit", () => {
        const btn = form.querySelector("button");
        if (!btn) return;
        btn.disabled = true;
        const label = btn.querySelector("span");
        if (label) label.textContent = "Se sincronizează…";
        const svg = btn.querySelector(".icon");
        if (svg) svg.style.animation = "spin 1s linear infinite";
      });
    });
  };

  /* ---------- Tabele: sortare pe coloană ---------- */
  const cellValue = (row, index, type) => {
    const cell = row.cells[index];
    if (!cell) return type === "text" ? "" : 0;
    const raw = cell.dataset.value !== undefined ? cell.dataset.value : cell.textContent;
    if (type === "text") return raw.trim().toLowerCase();
    const num = parseFloat(String(raw).replace(",", ".").replace(/[^\d.-]/g, ""));
    return Number.isNaN(num) ? -Infinity : num;
  };

  const initSortableTables = () => {
    document.querySelectorAll("table.table").forEach((table) => {
      const headers = table.querySelectorAll("th.sortable");
      if (!headers.length) return;
      const tbody = table.tBodies[0];
      if (!tbody) return;

      headers.forEach((th) => {
        const button = th.querySelector("button");
        if (!button) return;
        button.addEventListener("click", () => {
          const index = th.cellIndex;
          const type = th.dataset.sort || "num";
          const dir = th.dataset.dir === "asc" ? "desc" : "asc";

          headers.forEach((other) => {
            delete other.dataset.dir;
            const use = other.querySelector(".icon use");
            if (use) use.setAttribute("href", "#i-chevrons-up-down");
          });
          th.dataset.dir = dir;
          const use = th.querySelector(".icon use");
          if (use) use.setAttribute("href", dir === "asc" ? "#i-arrow-up" : "#i-arrow-down");

          const rows = Array.from(tbody.rows);
          rows.sort((a, b) => {
            const x = cellValue(a, index, type);
            const y = cellValue(b, index, type);
            if (x === y) return 0;
            return (x > y ? 1 : -1) * (dir === "asc" ? 1 : -1);
          });
          rows.forEach((row) => tbody.appendChild(row));
          renumber(table);
        });
      });
    });
  };

  // Recalculează coloana "#" (rang vizual) după sortare/filtrare
  const renumber = (table) => {
    const tbody = table.tBodies[0];
    if (!tbody) return;
    let n = 0;
    Array.from(tbody.rows).forEach((row) => {
      const cell = row.querySelector("[data-rank]");
      if (!cell) return;
      if (row.hidden) { cell.textContent = "—"; return; }
      n += 1;
      cell.textContent = String(n).padStart(2, "0");
    });
  };

  /* ---------- Tabele: filtrare text + filtre rapide ---------- */
  const applyFilters = (scope) => {
    const table = scope.querySelector("table.table");
    if (!table || !table.tBodies[0]) return;
    const input = scope.querySelector("[data-filter-input]");
    const activeChip = scope.querySelector(".chip-filter.active");
    const flag = activeChip ? activeChip.dataset.filter : "all";
    const query = input ? input.value.trim().toLowerCase() : "";

    let shown = 0;
    Array.from(table.tBodies[0].rows).forEach((row) => {
      if (row.dataset.empty !== undefined) return;
      const haystack = (row.dataset.search || row.textContent).toLowerCase();
      const matchesText = !query || haystack.includes(query);
      const matchesFlag = flag === "all" || row.dataset[flag] === "1";
      const visible = matchesText && matchesFlag;
      row.hidden = !visible;
      if (visible) shown += 1;
    });

    const counter = scope.querySelector("[data-visible-count]");
    if (counter) counter.textContent = shown;
    const noResults = scope.querySelector("[data-no-results]");
    if (noResults) noResults.hidden = shown !== 0;
    renumber(table);
  };

  const initFilters = () => {
    document.querySelectorAll("[data-filterable]").forEach((scope) => {
      const input = scope.querySelector("[data-filter-input]");
      if (input) input.addEventListener("input", () => applyFilters(scope));

      scope.querySelectorAll(".chip-filter").forEach((chip) => {
        chip.addEventListener("click", () => {
          const wasActive = chip.classList.contains("active");
          scope.querySelectorAll(".chip-filter").forEach((c) => c.classList.remove("active"));
          if (!wasActive || chip.dataset.filter === "all") chip.classList.add("active");
          else scope.querySelector('.chip-filter[data-filter="all"]').classList.add("active");
          applyFilters(scope);
        });
      });

      applyFilters(scope);
    });
  };

  /* ---------- Countdown pentru war-ul în desfășurare ---------- */
  const initCountdown = () => {
    const el = document.querySelector("[data-countdown]");
    if (!el) return;
    const target = new Date(el.dataset.countdown).getTime();
    if (Number.isNaN(target)) return;

    const pad = (n) => String(n).padStart(2, "0");
    const tick = () => {
      const left = Math.floor((target - Date.now()) / 1000);
      if (left <= 0) {
        el.innerHTML = "<u>s-a încheiat</u>";
        clearInterval(timer);
        return;
      }
      const d = Math.floor(left / 86400);
      const h = Math.floor((left % 86400) / 3600);
      const m = Math.floor((left % 3600) / 60);
      const s = left % 60;
      el.innerHTML = (d > 0 ? `${d}<u>z</u> ` : "") + `${pad(h)}<u>h</u> ${pad(m)}<u>m</u> ${pad(s)}<u>s</u>`;
    };
    tick();
    const timer = setInterval(tick, 1000);
  };

  document.addEventListener("DOMContentLoaded", () => {
    initSidebar();
    initSyncForms();
    initSortableTables();
    initFilters();
    initCountdown();
  });
})();
