/* ==========================================================================
   Trip plan sheet (templates/_modals.html -> #modal-plan)
   Change the start city, add / remove / reorder stops and change nights. Each change calls
   /api/plan, which also syncs the itinerary, then reloads the page so the
   home form, the Search switcher and the itinerary all show the new plan.
   ========================================================================== */
(() => {
  "use strict";

  const { api, reload, openModal } = window.OTCApp;
  const REOPEN_KEY = "otc-reopen-plan";

  function showError(message) {
    const p = document.querySelector("#modal-plan .form-error");
    if (p) p.textContent = message || "";
  }

  async function send(data) {
    showError("");
    const res = await api("/api/plan", data, { quiet: true });
    if (!res.ok) return showError(res.error);
    sessionStorage.setItem(REOPEN_KEY, "1");
    reload(res.message);
  }

  document.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-plan]");
    if (!btn || btn.disabled) return;
    send({ action: btn.dataset.plan, index: btn.dataset.index, delta: btn.dataset.delta, nights: btn.dataset.nights });
  });

  document.addEventListener("submit", (e) => {
    const form = e.target.closest("[data-plan-add]");
    if (!form) return;
    e.preventDefault();
    const data = Object.fromEntries(new FormData(form).entries());
    if (!data.city) return showError("Choose a city to add.");
    send({ action: "add", city: data.city, nights: data.nights });
  });

  // Changing the start city applies straight away
  document.addEventListener("change", (e) => {
    const select = e.target.closest("[data-plan-from] select");
    if (select) send({ action: "from", city: select.value });
  });

  // Keep the sheet open after the reload so several edits feel like one task
  if (sessionStorage.getItem(REOPEN_KEY)) {
    sessionStorage.removeItem(REOPEN_KEY);
    setTimeout(() => openModal("plan"), 150);
  }
})();
