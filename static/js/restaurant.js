/* ==========================================================================
   Restaurant Owner (Vendor) interactions + the traveller "Book table" sheet.
   Uses the shared helpers exposed by app.js as window.OTCApp.
   ========================================================================== */
(() => {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const { api, toast, openModal, closeModal, reload, announce } = window.OTCApp;
  const dataEl = document.getElementById("owner-data");
  const OWNER = dataEl ? JSON.parse(dataEl.dataset.json) : { menu: [], hours: [] };

  const allItems = () => OWNER.menu.flatMap((sec) => sec.items.map((it) => ({ ...it, section: sec.name })));
  const findItem = (id) => allItems().find((it) => it.id === id);
  const ticked = () => $$("[data-select-item]:checked").map((c) => c.dataset.selectItem);
  const round10 = (n) => Math.round(n / 10) * 10;
  const pkr = (n) => "PKR " + Number(n).toLocaleString("en-US");

  function formError(form, msg) {
    const el = form.querySelector(".form-error");
    if (el) el.textContent = msg || "";
  }

  /* ---------------- Selection (row tick boxes) ---------------- */
  function updateSelection() {
    const n = ticked().length;
    const out = $("#selCount");
    if (out) out.textContent = n;
    $$("[data-select-item]").forEach((c) => c.closest("tr").classList.toggle("selected", c.checked));
  }

  /* ---------------- Inline price editing (expanded dialog) ---------------- */
  async function saveInlinePrice(input) {
    const old = input.dataset.value;
    if (input.value === old) return;
    const res = await api("/api/restaurant/menu/price", {
      item_id: input.dataset.priceItem, tier: Number(input.dataset.tier), price: input.value,
    }, { quiet: true });
    input.classList.remove("saved", "bad");
    void input.offsetWidth;
    if (!res.ok) {
      input.classList.add("bad");
      input.value = old;
      toast(res.error, { error: true });
      return;
    }
    input.value = res.price;
    input.dataset.value = res.price;
    input.classList.add("saved");
    const item = findItem(input.dataset.priceItem);
    if (item) item.tiers[Number(input.dataset.tier)].price = res.price;
    toast(res.message);
  }

  /* ---------------- Promote ---------------- */
  function openPromote(preset) {
    let ids = [];
    if (preset === "selected") {
      ids = ticked();
      if (!ids.length) return toast("Tick the dishes you want to promote first.", { error: true });
    } else if (preset) ids = preset.split(",");
    $$("#promoteItems input").forEach((c) => (c.checked = ids.includes(c.value) && !c.disabled));
    formError($('[data-owner-form="promote"]'), "");
    openModal("promote");
  }

  /* ---------------- Menu-level change price ---------------- */
  function bulkPreview() {
    const form = $('[data-owner-form="bulk"]');
    if (!form) return;
    const scope = form.scope.value;
    const ids = scope === "all" ? allItems().map((i) => i.id) : ticked();
    const mode = form.mode.value;
    const value = Number(form.value.value) || 0;
    const sample = ids.map(findItem).filter(Boolean).slice(0, 3).map((it) => {
      const p = it.tiers[0].price;
      const next = Math.max(10, round10(mode === "percent" ? p * (1 + value / 100) : p + value));
      return `${it.name} ${pkr(p)} → ${pkr(next)}`;
    });
    $("#bulkPreview").textContent = ids.length ? `${ids.length} item(s). e.g. ${sample.join(" · ")}` : "No items ticked yet.";
  }

  function openBulk() {
    const n = ticked().length;
    $("#bulkCount").textContent = n;
    const form = $('[data-owner-form="bulk"]');
    form.scope.value = n ? "selected" : "all";
    formError(form, "");
    bulkPreview();
    openModal("bulk");
  }

  /* ---------------- Per-item change price ---------------- */
  function openItemPrice(id) {
    const item = findItem(id);
    if (!item) return;
    const form = $('[data-owner-form="itemprice"]');
    form.item_id.value = id;
    $("#ttlItemPrice").textContent = "Change price · " + item.name;
    const box = $("#itemPriceFields");
    box.innerHTML = "";
    item.tiers.forEach((t, i) => {
      const label = document.createElement("label");
      label.textContent = `${t.label} (PKR)`;
      const input = document.createElement("input");
      input.type = "number";
      input.min = 10;
      input.step = 10;
      input.name = "price" + i;
      input.value = t.price;
      label.append(input);
      box.append(label);
    });
    formError(form, "");
    openModal("itemprice");
  }

  /* ---------------- Release offer ---------------- */
  function offerPreview() {
    const form = $('[data-owner-form="offer"]');
    if (!form) return;
    const pct = Number(form.percent.value);
    $("#offerPctOut").textContent = pct + "%";
    const ids = $$("#offerItems input:checked").map((c) => c.value);
    const lines = ids.map(findItem).filter(Boolean).slice(0, 3)
      .map((it) => `${it.name}: ${pkr(it.tiers[0].price)} → ${pkr(round10((it.tiers[0].price * (100 - pct)) / 100))}`);
    $("#offerPreview").textContent = ids.length ? lines.join(" · ") + (ids.length > 3 ? ` +${ids.length - 3} more` : "") : "Tick at least one item.";
  }

  function openOffer() {
    const ids = ticked();
    $$("#offerItems input").forEach((c) => (c.checked = ids.includes(c.value)));
    formError($('[data-owner-form="offer"]'), "");
    offerPreview();
    openModal("offer");
  }

  /* ---------------- Hours editor ---------------- */
  function collectHours(form) {
    return $$(".hours-table tbody tr", form).map((tr) => ({
      day: tr.dataset.day,
      open: tr.querySelector('[name="open"]').value,
      close: tr.querySelector('[name="close"]').value,
      closed: tr.querySelector('[name="closed"]').checked,
    }));
  }

  function applyHoursRange(form) {
    const from = Number(form.rangeFrom.value);
    const to = Number(form.rangeTo.value);
    if (to < from) return formError(form, "The end day must come after the start day.");
    const rows = $$(".hours-table tbody tr", form);
    for (let i = from; i <= to; i++) {
      rows[i].querySelector('[name="open"]').value = form.rangeOpen.value;
      rows[i].querySelector('[name="close"]').value = form.rangeClose.value;
      rows[i].querySelector('[name="closed"]').checked = false;
      rows[i].querySelectorAll('input[type="time"]').forEach((t) => (t.disabled = false));
      rows[i].classList.add("flash-row");
    }
    formError(form, "");
    announce(`Applied to ${rows[from].dataset.day} to ${rows[to].dataset.day}. Press Save hours to keep it.`);
  }

  /* ---------------- Form submissions ---------------- */
  const handlers = {
    async hours(form) {
      const res = await api("/api/restaurant/hours", { hours: collectHours(form) }, { quiet: true });
      if (!res.ok) return formError(form, res.error);
      reload(res.message);
    },
    async promote(form) {
      const item_ids = $$("#promoteItems input:checked").map((c) => c.value);
      const res = await api("/api/restaurant/promote", { item_ids, days: Number(form.days.value), audience: form.audience.value }, { quiet: true });
      if (!res.ok) return formError(form, res.error);
      reload(res.message);
    },
    async bulk(form) {
      const res = await api("/api/restaurant/menu/bulk-price", {
        scope: form.scope.value, item_ids: ticked(), mode: form.mode.value, value: form.value.value,
      }, { quiet: true });
      if (!res.ok) return formError(form, res.error);
      reload(res.message);
    },
    async itemprice(form) {
      const prices = $$("#itemPriceFields input").map((i) => i.value);
      const res = await api("/api/restaurant/menu/item-prices", { item_id: form.item_id.value, prices }, { quiet: true });
      if (!res.ok) return formError(form, res.error);
      reload(res.message);
    },
    async offer(form) {
      const item_ids = $$("#offerItems input:checked").map((c) => c.value);
      const res = await api("/api/restaurant/offers", {
        title: form.title.value, percent: Number(form.percent.value), days: Number(form.days.value), item_ids,
      }, { quiet: true });
      if (!res.ok) return formError(form, res.error);
      reload(res.message);
    },
    async book(form) {
      // Traveller side: Book table on Ali's Kitchen
      const data = Object.fromEntries(new FormData(form).entries());
      const res = await api("/api/restaurant/book", data, { quiet: true });
      if (!res.ok) return formError(form, res.error);
      closeModal();
      form.reset();
      toast(res.message, { link: "/restaurant#bookings", linkText: "Owner view" });
    },
  };

  document.addEventListener("submit", async (e) => {
    const form = e.target.closest("[data-owner-form]");
    if (!form) return;
    e.preventDefault();
    formError(form, "");
    const btn = form.querySelector('[type="submit"]');
    if (btn) btn.disabled = true;
    await handlers[form.dataset.ownerForm](form);
    if (btn) btn.disabled = false;
  });

  /* ---------------- Change events ---------------- */
  document.addEventListener("change", async (e) => {
    const t = e.target;
    if (t.matches("[data-price-item]")) return saveInlinePrice(t);
    if (t.matches("[data-select-item]")) return updateSelection();
    if (t.matches("[data-available]")) {
      const res = await api("/api/restaurant/menu/availability", { item_id: t.dataset.available, available: t.checked });
      if (!res.ok) {
        t.checked = !t.checked;
        return;
      }
      t.nextElementSibling.textContent = res.available ? "Available" : "Sold out";
      t.closest("tr").classList.toggle("sold-out", !res.available);
      const item = findItem(t.dataset.available);
      if (item) item.available = res.available;
      return toast(res.message);
    }
    if (t.closest('[data-owner-form="bulk"]')) return bulkPreview();
    if (t.closest('[data-owner-form="offer"]')) return offerPreview();
    if (t.matches('.hours-table [name="closed"]')) {
      t.closest("tr").querySelectorAll('input[type="time"]').forEach((i) => (i.disabled = t.checked));
    }
  });

  document.addEventListener("input", (e) => {
    if (e.target.closest('[data-owner-form="bulk"]')) bulkPreview();
    if (e.target.closest('[data-owner-form="offer"]')) offerPreview();
  });

  // Enter inside an inline price saves it without submitting anything
  document.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && e.target.matches("[data-price-item]")) {
      e.preventDefault();
      e.target.blur();
    }
  });

  /* ---------------- Clicks ---------------- */
  document.addEventListener("click", async (e) => {
    const t = e.target;
    let el;
    if ((el = t.closest("[data-promote-open]"))) return openPromote(el.dataset.promoteOpen);
    if (t.closest("[data-bulk-open]")) return openBulk();
    if ((el = t.closest("[data-item-price-open]"))) return openItemPrice(el.dataset.itemPriceOpen);
    if (t.closest("[data-offer-open]")) return openOffer();
    if (t.closest("[data-hours-range]")) return applyHoursRange(t.closest("form"));
    if ((el = t.closest("[data-nudge]"))) {
      const pct = Number(el.dataset.nudge);
      $$("#itemPriceFields input").forEach((i) => (i.value = Math.max(10, round10(Number(i.value) * (1 + pct / 100)))));
      return announce(`Prices changed by ${pct}%. Press Save prices to keep them.`);
    }
    if (t.closest("[data-select-all]")) {
      $$("[data-select-item]").forEach((c) => {
        if (!c.closest("[hidden]")) c.checked = true;
      });
      return updateSelection();
    }
    if (t.closest("[data-select-none]")) {
      $$("[data-select-item]").forEach((c) => (c.checked = false));
      return updateSelection();
    }
    if ((el = t.closest("[data-more-sections]"))) {
      const open = el.getAttribute("aria-expanded") !== "true";
      $$(".more-section").forEach((s) => (s.hidden = !open));
      el.setAttribute("aria-expanded", String(open));
      el.querySelector("span").textContent = open ? "Less" : "More";
      return announce(open ? "More menu sections shown" : "Extra sections hidden");
    }
    if (t.closest("[data-alert-toggle]")) {
      const res = await api("/api/restaurant/notification", {});
      if (!res.ok) return;
      const box = $("#bookingAlert");
      box.querySelector(".ba-card").hidden = !res.visible;
      box.querySelector(".alert-pill").hidden = res.visible;
      box.classList.toggle("is-hidden", !res.visible);
      return toast(res.message);
    }
    if (t.closest("[data-confirm-all]")) {
      const res = await api("/api/restaurant/bookings/confirm-all");
      if (res.ok) reload(res.message);
      return;
    }
    if ((el = t.closest("[data-booking-cancel]"))) {
      const res = await api("/api/restaurant/bookings/cancellation", { id: el.dataset.bookingCancel, approve: el.dataset.approve === "1" });
      if (res.ok) reload(res.message);
      return;
    }
    if ((el = t.closest("[data-booking-status]"))) {
      const res = await api("/api/restaurant/bookings/status", { id: el.dataset.id, status: el.dataset.bookingStatus });
      if (res.ok) reload(res.message);
      return;
    }
    if ((el = t.closest("[data-end-promo]"))) {
      const res = await api("/api/restaurant/promote/end", { id: el.dataset.endPromo });
      if (res.ok) reload(res.message);
      return;
    }
    if ((el = t.closest("[data-end-offer]"))) {
      const res = await api("/api/restaurant/offers/end", { id: el.dataset.endOffer });
      if (res.ok) reload(res.message);
      return;
    }
    if ((el = t.closest("[data-scroll-to]"))) {
      e.preventDefault();
      const target = document.getElementById(el.dataset.scrollTo);
      target.scrollIntoView({ block: "start" });
      target.focus({ preventScroll: true });
      return;
    }
    if (t.closest("[data-view-as-traveller]")) {
      const res = await api("/api/restaurant/view-as-traveller");
      if (res.ok) location.href = res.url;
      return;
    }
    if ((el = t.closest("[data-book-open]"))) {
      const form = $('[data-owner-form="book"]');
      formError(form, "");
      return openModal("book");
    }
  });

  // Jump to #bookings etc. inside the phone's scroll area after navigation
  if (location.hash) {
    const target = document.getElementById(location.hash.slice(1));
    if (target) setTimeout(() => target.scrollIntoView({ block: "start" }), 120);
  }
})();
