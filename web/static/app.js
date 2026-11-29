// Small client-side behaviour. Nothing here saves data: forms and HTMX do that.
//   data-open="<dialog id>" / data-close      open and close dialogs and the drawer
//   data-period / data-period-link            Summit board period toggle
//   #adjust / #log                            open the Adjust plan or Log a hike dialog
//   data-week-panel / data-week-link / data-week-step   selected training Week (#week-<key>)
(() => {
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  // --- Selected training Week ---------------------------------------------
  let selected = null;
  const selectWeek = (key, remember) => {
    const panels = $$("[data-week-panel]");
    if (!panels.length) return;
    let i = panels.findIndex((p) => p.dataset.weekPanel === key);
    if (i < 0) i = Math.max(0, panels.findIndex((p) => p.dataset.weekPanel === "1"));
    selected = panels[i].dataset.weekPanel;
    panels.forEach((p, j) => (p.hidden = j !== i));
    $$("[data-week-link]").forEach((l) => l.classList.toggle("is-selected", l.dataset.weekLink === selected));
    $$("[data-week-step='-1']").forEach((b) => (b.disabled = i === 0));
    $$("[data-week-step='1']").forEach((b) => (b.disabled = i === panels.length - 1));
    if (remember) history.replaceState(null, "", "#week-" + selected);
  };
  const stepWeek = (by) => {
    const keys = $$("[data-week-panel]").map((p) => p.dataset.weekPanel);
    const i = keys.indexOf(selected) + by;
    if (i >= 0 && i < keys.length) selectWeek(keys[i], true);
  };
  const hash = location.hash.slice(1);
  selectWeek(hash.startsWith("week-") ? hash.slice(5) : null, false);
  // Swapped-in cards and dots arrive unselected; reapply the selection.
  document.addEventListener("htmx:afterSettle", () => selectWeek(selected, false));

  if (hash === "adjust") document.getElementById("adjust-plan")?.showModal();
  if (hash === "log") document.getElementById("log-hike")?.showModal();

  // --- Clicks ---------------------------------------------------------------
  document.addEventListener("click", (e) => {
    const t = e.target.closest("[data-week-link],[data-week-step],[data-period-link],[data-open],[data-close]");
    if (!t) return;
    e.preventDefault();
    if (t.dataset.weekLink !== undefined) selectWeek(t.dataset.weekLink, true);
    else if (t.dataset.weekStep) stepWeek(+t.dataset.weekStep);
    else if (t.dataset.periodLink) {
      $$("[data-period]").forEach((p) => (p.hidden = p.dataset.period !== t.dataset.periodLink));
      $$("[data-period-link]").forEach((l) => l.classList.toggle("is-active", l === t));
    } else if (t.dataset.open) document.getElementById(t.dataset.open)?.showModal();
    else t.closest("dialog")?.close();
  });
  // Clicking the backdrop closes a dialog.
  $$("dialog").forEach((d) => d.addEventListener("click", (e) => { if (e.target === d) d.close(); }));
})();
