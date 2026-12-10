/**
 * CTF box log: track chips + name filter.
 */
(function () {
  "use strict";

  const chips = document.querySelectorAll(".ctf-chip");
  const search = document.getElementById("ctf-q");
  const rows = document.querySelectorAll(".ctf-row");
  const years = document.querySelectorAll(".ctf-year");
  const count = document.getElementById("ctf-count");
  if (!chips.length || !rows.length) return;

  let track = "all";

  function apply() {
    const q = (search && search.value ? search.value : "").trim().toLowerCase();
    let n = 0;
    rows.forEach((row) => {
      const okTrack = track === "all" || row.getAttribute("data-track") === track;
      const name = row.getAttribute("data-name") || "";
      const okName = !q || name.indexOf(q) !== -1;
      const show = okTrack && okName;
      row.hidden = !show;
      if (show) n += 1;
    });
    years.forEach((section) => {
      const visible = section.querySelectorAll(".ctf-row:not([hidden])").length;
      section.hidden = visible === 0;
      const badge = section.querySelector(".ctf-year-label span");
      if (badge) badge.textContent = String(visible);
    });
    if (count) {
      const label = n === 1 ? "box" : "boxes";
      count.textContent = q || track !== "all" ? n + " matching " + label : count.getAttribute("data-base") || count.textContent;
    }
  }

  const base = count ? count.textContent : "";
  if (count) count.setAttribute("data-base", base);

  chips.forEach((chip) => {
    chip.addEventListener("click", () => {
      track = chip.getAttribute("data-filter") || "all";
      chips.forEach((c) => c.classList.toggle("is-on", c === chip));
      apply();
    });
  });

  if (search) {
    search.addEventListener("input", apply);
  }
})();
