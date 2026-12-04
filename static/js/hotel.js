/* ==========================================================================
   Hotel Owner Dashboard interactions.
   Uses the shared helpers exposed by app.js as window.OTCApp.
   ========================================================================== */
(() => {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const { api, toast, openModal, reload, announce } = window.OTCApp;
  const dataEl = document.getElementById("hotel-data");
  const H = dataEl ? JSON.parse(dataEl.dataset.json) : { bookings: [], rooms: [] };
  const pkr = (n) => "PKR " + Number(n).toLocaleString("en-US");

  function dl(target, rows) {
    target.innerHTML = "";
    rows.forEach(([k, v]) => {
      const dt = document.createElement("dt");
      dt.textContent = k;
      const dd = document.createElement("dd");
      dd.textContent = v;
      target.append(dt, dd);
    });
  }

  /* ---------------- Booking alerts ---------------- */
  async function decide(btn) {
    const id = btn.dataset.hotelDecide;
    const res = await api("/api/hotel/bookings/decide", { id, accept: btn.dataset.accept === "1" });
    if (res.ok) reload(res.message);
  }

  async function decideCancel(btn) {
    const res = await api("/api/hotel/bookings/cancellation", { id: btn.dataset.hotelCancel, approve: btn.dataset.approve === "1" });
    if (res.ok) reload(res.message);
  }

  function openCancelSheet(id) {
    const b = H.bookings.find((x) => x.id === id);
    if (!b) return;
    const form = $("[data-hotel-cancel-form]");
    form.reset();
    form.booking_id.value = id;
    form.fee.max = b.total;
    $(".hc-fee", form).hidden = true;
    $(".form-error", form).textContent = "";
    $("#hcWho").textContent = `${b.guest} · Rm ${b.room} (${b.type_name}) · ${b.dates}, ${b.nights} night${b.nights === 1 ? "" : "s"}`;
    $("#hcTotal").textContent = pkr(b.total);
    openModal("hotel-cancel");
  }

  async function markPaid(id) {
    const res = await api("/api/hotel/bookings/paid", { id });
    if (res.ok) reload(res.message);
  }

  function viewBooking(id) {
    const b = H.bookings.find((x) => x.id === id);
    if (!b) return;
    dl($("#hbDetails"), [
      ["Guest", b.guest], ["Phone", b.phone], ["Room", `Rm ${b.room} (${b.type_name})`],
      ["Dates", `${b.dates} · ${b.nights} night${b.nights === 1 ? "" : "s"}`],
      ["Total", pkr(b.total)], ["Booked via", b.source], ["Status", b.status],
      ["Payment", b.fee_text || (b.pays_at_desk ? (b.paid_at_desk ? "Paid at desk" : "Pays at the desk") : "Not charged (online pre-booking)")],
    ]);
    $$("#hbActions [data-hotel-decide]").forEach((x) => (x.dataset.hotelDecide = id));
    $("#hbActions").hidden = b.status !== "Pending";
    $$("#hbCancelActions [data-hotel-cancel]").forEach((x) => (x.dataset.hotelCancel = id));
    $("#hbCancelActions").hidden = b.status !== "Cancel requested";
    $$("#hbCancelActions [data-hotel-cancel-open], #hbDeskActions [data-hotel-paid]").forEach((x) => {
      if (x.hasAttribute("data-hotel-cancel-open")) x.dataset.hotelCancelOpen = id;
      else x.dataset.hotelPaid = id;
    });
    $("#hbDeskActions").hidden = !(b.pays_at_desk && b.status === "Confirmed" && !b.paid_at_desk);
    openModal("hotel-booking");
  }

  /* ---------------- Daily rates ---------------- */
  function markDirty() {
    $$(".rate-input").forEach((i) => i.classList.toggle("dirty", i.value !== i.dataset.saved));
  }

  /* ---------------- Rooms ---------------- */
  let openRoom = null;

  function viewRoom(number) {
    const r = H.rooms.find((x) => x.number === number);
    if (!r) return;
    openRoom = r;
    const guest = H.bookings.find((b) => b.room === number && !["Declined", "Cancelled"].includes(b.status));
    $("#ttlRoom").textContent = `Rm ${r.number} · ${r.type_name}`;
    dl($("#roomDetails"), [
      ["Status", r.status_text],
      ["Next booking", guest ? `${guest.guest} · ${guest.dates} (${guest.status})` : "None"],
      ...(r.status === "booked" ? [["Walk-in payment", r.paid_at_desk ? "Paid at desk" : "Not paid yet (pays at the desk)"]] : []),
    ]);
    $("[data-room-paid]").hidden = !(r.status === "booked" && !r.paid_at_desk);
    const occupied = ["booked", "booked_online", "held"].includes(r.status);
    $$("#roomActions [data-room-set]").forEach((b) => {
      const s = b.dataset.roomSet;
      const isCheckout = b.hasAttribute("data-checkout");
      let show;
      if (isCheckout) show = occupied && r.status !== "held";
      else if (s === "available") show = r.status === "closed";
      else if (s === "booked") show = r.status === "available";
      else show = r.status === "available";
      b.hidden = !show;
    });
    openModal("hotel-room");
  }

  async function setRoom(number, status, label) {
    const res = await api("/api/hotel/rooms/status", { number, status });
    if (res.ok) reload(label || res.message);
    return res;
  }

  function filterRooms() {
    const active = $("[data-room-filter].on");
    const filter = active ? active.dataset.roomFilter : "all";
    const type = ($("[data-room-type]") || {}).value || "";
    let shown = 0;
    $$(".room-grid [data-room-card]").forEach((card) => {
      const st = card.dataset.status;
      const okStatus = filter === "all" || (filter === "available" && st === "available") ||
        (filter === "closed" && st === "closed") || (filter === "occupied" && ["booked", "booked_online", "held"].includes(st));
      const show = okStatus && (!type || card.dataset.type === type);
      card.hidden = !show;
      if (show) shown++;
    });
    const out = $("#roomCount");
    if (out) out.textContent = `${shown} room${shown === 1 ? "" : "s"} shown`;
  }

  /* ---------------- Events ---------------- */
  document.addEventListener("click", async (e) => {
    const t = e.target;
    let el;
    if ((el = t.closest("[data-hotel-decide]"))) return decide(el);
    if ((el = t.closest("[data-hotel-cancel]"))) return decideCancel(el);
    if ((el = t.closest("[data-hotel-cancel-open]"))) return openCancelSheet(el.dataset.hotelCancelOpen);
    if ((el = t.closest("[data-hotel-paid]"))) return markPaid(el.dataset.hotelPaid);
    if ((el = t.closest("[data-hotel-view]"))) return viewBooking(el.dataset.hotelView);
    if ((el = t.closest("[data-rate-step]"))) {
      const input = $(`.rate-input[name="${el.dataset.type}"]`);
      input.value = Math.max(1000, Number(input.value) + Number(el.dataset.rateStep));
      markDirty();
      return announce(`${el.dataset.type} rate ${pkr(input.value)}, not applied yet`);
    }
    if (t.closest("[data-rate-reset]")) {
      const form = t.closest("form");
      const res = await api("/api/hotel/rates/reset", { date: form.date.value });
      if (res.ok) reload(res.message);
      return;
    }
    if ((el = t.closest("[data-room-open]"))) return viewRoom(Number(el.dataset.roomOpen));
    if ((el = t.closest("[data-room-set]")) && openRoom) {
      const checkout = el.hasAttribute("data-checkout");
      return setRoom(openRoom.number, el.dataset.roomSet, null);   // server message says if a walk-in hadn't paid
    }
    if (t.closest("[data-room-paid]") && openRoom) {
      const res = await api("/api/hotel/rooms/paid", { number: openRoom.number });
      if (res.ok) reload(res.message);
      return;
    }
    if ((el = t.closest("[data-room-filter]"))) {
      $$("[data-room-filter]").forEach((c) => {
        c.classList.toggle("on", c === el);
        c.setAttribute("aria-pressed", String(c === el));
      });
      return filterRooms();
    }
    if (t.closest("[data-hotel-preview]")) {
      const res = await api("/api/hotel/view-as-traveller");
      if (res.ok) location.href = res.url;
    }
  });

  document.addEventListener("change", async (e) => {
    const t = e.target;
    if (t.matches("[data-rate-date]")) {
      // Load the saved rates for the chosen date (ignore half-typed or out-of-window dates)
      if (!t.value || t.value < t.min || t.value > t.max) {
        OTCApp.toast(`Pick a date between ${OTCApp.fmtDay(t.min)} and ${OTCApp.fmtDay(t.max)}.`, { error: true });
        return;
      }
      const url = new URL(location.href);
      url.searchParams.set("date", t.value);
      url.searchParams.set("tab", "dashboard");
      location.href = url.toString();
      return;
    }
    if (t.matches("[data-room-sale]")) {
      const res = await api("/api/hotel/rooms/sale", { number: Number(t.dataset.roomSale), on: t.checked });
      if (res.ok) reload(res.message);
      else t.checked = !t.checked;
      return;
    }
    if (t.matches("[data-room-toggle]")) {
      const res = await setRoom(Number(t.dataset.roomToggle), t.checked ? "available" : "closed");
      if (!res.ok) t.checked = !t.checked;
      return;
    }
    if (t.matches("[data-room-type]")) return filterRooms();
  });

  document.addEventListener("input", (e) => {
    if (e.target.matches(".rate-input")) markDirty();
  });

  // Cancellation charge: show the PKR box only for "Custom fee"
  document.addEventListener("change", (e) => {
    const form = e.target.closest("[data-hotel-cancel-form]");
    if (!form || e.target.name !== "charge") return;
    const custom = form.charge.value === "custom";
    $(".hc-fee", form).hidden = !custom;
    if (custom) form.fee.focus();
  });

  document.addEventListener("submit", async (e) => {
    const cancelForm = e.target.closest("[data-hotel-cancel-form]");
    if (cancelForm) {
      e.preventDefault();
      const res = await api("/api/hotel/bookings/cancellation", {
        id: cancelForm.booking_id.value, approve: true, charge: cancelForm.charge.value, fee: cancelForm.fee.value,
      }, { quiet: true });
      if (res.ok) return reload(res.message);
      $(".form-error", cancelForm).textContent = res.error;
      return;
    }
    const form = e.target.closest('[data-hotel-form="rates"]');
    if (!form) return;
    e.preventDefault();
    const rates = {};
    $$(".rate-input", form).forEach((i) => (rates[i.name] = i.value));
    const res = await api("/api/hotel/rates", { date: form.date.value, rates }, { quiet: true });
    const err = form.querySelector(".form-error");
    if (!res.ok) {
      err.textContent = res.error;
      return;
    }
    reload(res.message);
  });

  filterRooms();
})();
