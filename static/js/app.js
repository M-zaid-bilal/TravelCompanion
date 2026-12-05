/* ==========================================================================
   Our Travel Companion v1.0.0 — Customer prototype interactions
   Plain JavaScript. Every control talks to a JSON endpoint in app.py and
   then updates the page in place (or reloads when the layout changes a lot).
   ========================================================================== */
(() => {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const OTC = window.OTC || {};
  const screen = $("#screen");

  /* ------------------------------------------------------------------------
     Small helpers: API calls, toast, reload that keeps scroll position
     ------------------------------------------------------------------------ */
  async function api(url, data = {}, { quiet = false } = {}) {
    try {
      const res = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      });
      const json = await res.json();
      if (json.messages && json.messages.length) queueMessages(json.messages);
      if (!json.ok && !quiet) toast(json.error || "Something went wrong", { error: true });
      if (json.needs_signin) openModal("profile");
      return json;
    } catch (err) {
      toast("Could not reach the server.", { error: true });
      return { ok: false, error: "network" };
    }
  }

  /* WhatsApp / email messages for a booking, cancellation or invite (notifier.py).
     Kept in sessionStorage so they survive the reload most actions do, then shown in the
     "Send updates" sheet: each button opens WhatsApp (wa.me) or the email app, ready to send. */
  function queueMessages(messages) {
    const queued = JSON.parse(sessionStorage.getItem("otc-messages") || "[]");
    sessionStorage.setItem("otc-messages", JSON.stringify(queued.concat(messages)));
    setTimeout(showMessages, 500);
  }

  function showMessages() {
    const list = $("#messageList");
    const messages = JSON.parse(sessionStorage.getItem("otc-messages") || "[]");
    if (!list || !messages.length) return;
    sessionStorage.removeItem("otc-messages");
    list.innerHTML = "";
    const who = { customer: "customer", restaurant: "restaurant", hotel: "hotel", member: "family member" };
    for (const msg of messages) {
      const li = document.createElement("li");
      li.innerHTML = `<div class="grow"><b></b><small class="muted"></small></div>
        <a class="btn small primary" target="_blank" rel="noopener"></a>`;
      li.querySelector("b").textContent = msg.subject;
      li.querySelector("small").textContent = `To ${msg.name} (${who[msg.audience] || msg.audience}) · ${msg.to}`;
      const a = li.querySelector("a");
      a.href = msg.link;
      a.dataset.messageSent = msg.id;
      a.textContent = msg.channel === "whatsapp" ? "WhatsApp" : "Email";
      list.append(li);
    }
    openModal("messages");
  }

  let toastTimer;
  function toast(message, { error = false, link = null, linkText = "View" } = {}) {
    const el = $("#toast");
    if (!el) return;
    el.innerHTML = "";
    el.append(document.createTextNode(message));
    if (link) {
      const a = document.createElement("a");
      a.href = link;
      a.textContent = linkText;
      el.append(a);
    }
    el.classList.toggle("error", error);
    el.classList.add("show");
    announce(message);
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 3200);
  }

  function reload(message) {
    if (screen) sessionStorage.setItem("otc-scroll:" + location.pathname, String(screen.scrollTop));
    if (message) sessionStorage.setItem("otc-toast", message);
    location.reload();
  }

  function restoreAfterReload() {
    const key = "otc-scroll:" + location.pathname;
    const pos = sessionStorage.getItem(key);
    if (pos && screen) {
      screen.style.scrollBehavior = "auto";
      screen.scrollTop = Number(pos);
      screen.style.scrollBehavior = "";
      sessionStorage.removeItem(key);
    }
    const msg = sessionStorage.getItem("otc-toast");
    if (msg) {
      sessionStorage.removeItem("otc-toast");
      setTimeout(() => toast(msg), 150);
    }
    setTimeout(showMessages, 300);
  }

  function setBadge(count) {
    const badge = $("#itinBadge");
    if (!badge || count === undefined) return;
    badge.textContent = count;
    badge.setAttribute("aria-label", count + " plans");
    badge.classList.remove("bump");
    void badge.offsetWidth; // restart the animation
    badge.classList.add("bump");
  }

  const cityById = (id) => (OTC.cities || []).find((c) => c.id === id);
  const cityByName = (name) =>
    (OTC.cities || []).find((c) => c.name.toLowerCase() === String(name).trim().toLowerCase());

  const fmtDay = (iso, opts = { weekday: "short", day: "numeric", month: "short" }) =>
    new Date(iso + "T00:00:00").toLocaleDateString("en-GB", opts);

  /* ------------------------------------------------------------------------
     Simulated screen reader (Accessibility mode)
     ------------------------------------------------------------------------ */
  function describe(el) {
    const t = el.closest("button, a, input, select, textarea, summary, [role=gridcell], [tabindex]") || el;
    let label = t.getAttribute("aria-label") || "";
    if (!label && t.labels && t.labels.length) label = t.labels[0].innerText;
    if (!label) label = t.innerText || t.value || t.placeholder || "";
    label = label.replace(/\s+/g, " ").trim().slice(0, 110);

    let role = "";
    if (t.tagName === "A") role = "link";
    else if (t.tagName === "BUTTON") role = "button";
    else if (t.tagName === "SELECT") role = "drop-down, " + (t.selectedOptions[0] ? t.selectedOptions[0].text : "");
    else if (t.tagName === "INPUT") {
      role = { date: "date field", checkbox: "checkbox", range: "slider", number: "number field" }[t.type] || "edit field";
      if (t.type === "checkbox") role += t.checked ? ", checked" : ", not checked";
      else if (t.value && !label.includes(t.value)) role += ", " + t.value;
    } else if (t.getAttribute("role")) role = t.getAttribute("role");

    const pressed = t.getAttribute("aria-pressed");
    const expanded = t.getAttribute("aria-expanded");
    const selected = t.getAttribute("aria-selected");
    let stateText = "";
    if (pressed) stateText = pressed === "true" ? ", on" : ", off";
    if (expanded) stateText += expanded === "true" ? ", expanded" : ", collapsed";
    if (selected === "true") stateText += ", selected";
    return `${label}${role ? ", " + role : ""}${stateText}`;
  }

  function announce(text) {
    if (!document.body.classList.contains("a11y")) return;
    const out = $("#srText");
    if (out) out.textContent = text;
    if (OTC.speak && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(new SpeechSynthesisUtterance(text));
    }
  }

  document.addEventListener("focusin", (e) => {
    if (e.target.closest("#phone")) announce(describe(e.target));
  });

  /* ------------------------------------------------------------------------
     Bottom-sheet modals
     ------------------------------------------------------------------------ */
  let lastFocus = null;

  function openModal(name) {
    const sheet = $("#modal-" + name);
    if (!sheet) return;
    $$(".sheet").forEach((s) => (s.hidden = true));
    lastFocus = document.activeElement;
    sheet.hidden = false;
    $("#scrim").hidden = false;
    $("#phone").classList.add("has-sheet");
    if (modalHooks[name]) modalHooks[name](sheet);
    const first = sheet.querySelector("input:not([type=hidden]):not([disabled]), select, textarea, button:not([data-close])");
    setTimeout(() => (first || sheet).focus(), 60);
    announce(sheet.querySelector("h2").innerText + " dialog opened");
  }

  function closeModal() {
    $$(".sheet").forEach((s) => (s.hidden = true));
    const scrim = $("#scrim");
    if (scrim) scrim.hidden = true;
    const phone = $("#phone");
    if (phone) phone.classList.remove("has-sheet");
    if (lastFocus && document.contains(lastFocus)) lastFocus.focus();
  }

  const modalHooks = {
    calendar: () => {
      if (!$("#calSynced").hidden) loadCalendarEvents();
    },
    city: () => renderCityList(""),
  };

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeModal();
  });

  /* ------------------------------------------------------------------------
     Trip inputs: dates, From / To, number of people
     ------------------------------------------------------------------------ */
  function showTripError(message, field) {
    const err = $("#tripError");
    if (err) err.textContent = message || "";
    $$(".city-field, .date-field, .budget-field").forEach((f) => f.classList.remove("invalid"));
    if (field) {
      const input = $(`[data-trip-field="${field}"], [data-city-field="${field}"]`);
      if (input) (input.closest(".city-field, .date-field, .budget-field") || input).classList.add("invalid");
    }
  }

  async function updateTrip(changes) {
    const res = await api("/api/trip", changes, { quiet: true });
    if (!res.ok) {
      const field = res.errors ? Object.keys(res.errors)[0] : null;
      showTripError(res.error, field);
      announce("Error: " + res.error);
      return null;
    }
    showTripError("");
    const t = res.trip;
    const start = $('[data-trip-field="start_date"]');
    const end = $('[data-trip-field="end_date"]');
    if (start) start.value = t.start_date;
    if (end) {
      end.value = t.end_date;
      end.min = t.start_date;
    }
    ["adults", "children_under_10"].forEach((k) => {
      const inp = $(`[data-trip-field="${k}"]`);
      if (inp) inp.value = t[k];
    });
    ["from_city", "to_city"].forEach((k) => {
      const wrap = $(`[data-city-wrap="${k}"]`);
      if (wrap) wrap.classList.toggle("needs-value", !t[k]);
    });
    const summary = $("#tripSummary");
    if (summary) summary.textContent = res.summary;
    const cta = $("#searchCta");
    if (cta) cta.classList.toggle("ready", Boolean(t.to_city));
    $$(".dest-card").forEach((c) => c.classList.toggle("is-selected", c.dataset.city === t.to_city));
    rerank();
    return res;
  }

  /* ------------------------------------------------------------------------
     Recommender: re-rank the Trending Destinations cards in place
     ------------------------------------------------------------------------ */
  async function rerank() {
    if (!$(".dest-grid")) return;
    let data;
    try {
      data = await fetch("/api/recommendations").then((r) => r.json());
    } catch (err) {
      return;
    }
    let moved = false;
    ["international", "local"].forEach((region) => {
      const grid = $(`.dest-grid[data-region="${region}"]`);
      if (!grid) return;
      const before = $$(".dest-card", grid).map((c) => c.dataset.dest).join(",");
      data[region].forEach((rec, i) => {
        const card = grid.querySelector(`.dest-card[data-dest="${rec.id}"]`);
        if (!card) return;
        grid.append(card);
        // Minimalist view: only the top 3 are visible until "More" is tapped
        if (grid.classList.contains("min-grid")) card.classList.toggle("extra", i >= 3);
        const pill = card.querySelector(".dest-reason");
        if (pill) {
          pill.textContent = rec.reason;
          pill.classList.toggle("warn", rec.over_budget || rec.reason === "Your departure city");
        }
      });
      if ($$(".dest-card", grid).map((c) => c.dataset.dest).join(",") !== before) {
        moved = true;
        grid.classList.remove("reranked");
        void grid.offsetWidth;
        grid.classList.add("reranked");
      }
    });
    renderWhy(data);
    if (moved) announce("Trending destinations re-ranked for your trip");
  }

  function renderWhy(data) {
    const body = $("#whyBody");
    if (!body) return;
    const f = (n) => Number(n).toFixed(2);
    body.innerHTML = "";
    ["international", "local"].forEach((region) => {
      const head = document.createElement("tr");
      head.className = "why-group";
      head.innerHTML = `<td colspan="6">${region[0].toUpperCase() + region.slice(1)}</td>`;
      body.append(head);
      data[region].forEach((r, i) => {
        const tr = document.createElement("tr");
        tr.innerHTML = `<td>${i + 1}</td><td></td><td>${f(r.trend)}</td><td>${f(r.context)}</td><td>${f(r.user)}</td><td><b>${f(r.score)}</b></td>`;
        tr.children[1].textContent = r.label;
        body.append(tr);
      });
    });
    $("#whyMode").innerHTML = data.cold_start
      ? "<b>Cold start</b>: no history yet, so Trend and Context decide (50/50)."
      : "<b>Personalised</b>: Trend 35%, Context 35%, your history 30%.";
  }

  document.addEventListener("change", (e) => {
    const el = e.target;
    if (el.matches("[data-trip-field]")) {
      const key = el.dataset.tripField;
      // The budget may be left blank (no limit), so it is sent as typed
      const value = key === "max_budget_pkr" ? el.value : el.type === "number" ? Number(el.value) : el.value;
      updateTrip({ [key]: value });
    } else if (el.matches("[data-city-field]")) {
      const key = el.dataset.cityField;
      if (!el.value.trim()) {
        if (key === "to_city") updateTrip({ to_city: "" });
        else showTripError("Please choose where you are travelling from.", key);
        return;
      }
      const city = cityByName(el.value);
      if (!city) {
        showTripError(`"${el.value}" is not in our list yet. Use the search icon to pick a city.`, key);
        return;
      }
      updateTrip({ [key]: city.id });
    }
  });

  /* City picker (Q icon) */
  let pickerField = null;

  function renderCityList(query) {
    const list = $("#cityResults");
    if (!list) return;
    const q = query.trim().toLowerCase();
    const hits = (OTC.cities || []).filter(
      (c) => !q || c.name.toLowerCase().includes(q) || c.country.toLowerCase().includes(q) || c.code.toLowerCase().includes(q)
    );
    list.innerHTML = "";
    [["local", "Pakistan"], ["international", "International"]].forEach(([region, title]) => {
      const group = hits.filter((c) => c.region === region);
      if (!group.length) return;
      const head = document.createElement("li");
      head.className = "group";
      head.textContent = title;
      list.append(head);
      group.forEach((c) => {
        const li = document.createElement("li");
        const b = document.createElement("button");
        b.type = "button";
        b.dataset.pickCity = c.id;
        b.setAttribute("role", "option");
        b.innerHTML = `<span><b></b><br><small class="muted"></small></span><span class="tag"></span>`;
        b.querySelector("b").textContent = c.name;
        b.querySelector("small").textContent = c.country;
        b.querySelector(".tag").textContent = c.code;
        li.append(b);
        list.append(li);
      });
    });
    if (!hits.length) list.innerHTML = '<li class="group">No match. Try another spelling.</li>';
  }

  document.addEventListener("input", (e) => {
    if (e.target.id === "citySearch") renderCityList(e.target.value);
    if (e.target.matches("[data-output]")) {
      $(e.target.dataset.output).textContent = "PKR " + Number(e.target.value).toLocaleString("en-US");
    }
    if (e.target.matches("[data-strength]")) updateStrength(e.target.value, e.target.closest("form"));
  });

  async function pickCity(field, id) {
    const city = cityById(id);
    const input = $(`[data-city-field="${field}"]`);
    const res = await updateTrip({ [field]: id });
    if (res && input) {
      input.value = city.name;
      toast(`${field === "from_city" ? "From" : "To"}: ${city.name}`);
    }
    return res;
  }

  /* Google Maps preview (pin icon) */
  let mapField = null;

  function openMap(field) {
    mapField = field;
    const input = $(`[data-city-field="${field}"]`);
    const city = input ? cityByName(input.value) : null;
    const frame = $("#mapFrame");
    const ext = $("#mapExternal");
    $("#ttlMap").textContent = city ? `${city.name}, ${city.country}` : "Location preview";
    if (city) {
      const q = encodeURIComponent(`${city.name}, ${city.country}`);
      frame.innerHTML = `<iframe title="Google Maps preview of ${city.name}" loading="lazy" referrerpolicy="no-referrer-when-downgrade"
        src="https://maps.google.com/maps?q=${q}&z=11&output=embed"></iframe>`;
      ext.href = `https://www.google.com/maps/search/?api=1&query=${q}`;
      ext.classList.remove("is-disabled");
    } else {
      frame.innerHTML = '<p class="muted">Pick a city first, or use your current location.</p>';
      ext.removeAttribute("href");
      ext.classList.add("is-disabled");
    }
    openModal("map");
  }

  function geolocate() {
    if (!navigator.geolocation) {
      toast("Location is not available on this device.", { error: true });
      return;
    }
    toast("Finding your location…");
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const res = await fetch(`/api/nearest?lat=${pos.coords.latitude}&lng=${pos.coords.longitude}`).then((r) => r.json());
        if (res.ok) {
          const ok = await pickCity(mapField || "from_city", res.id);
          if (ok) openMap(mapField || "from_city");
        }
      },
      () => toast("Location permission denied. Pick the city from the list instead.", { error: true }),
      { timeout: 8000 }
    );
  }

  /* People steppers */
  function step(key, delta) {
    const input = $(`[data-trip-field="${key}"]`);
    if (!input) return;
    const next = Math.min(Number(input.max), Math.max(Number(input.min), Number(input.value) + delta));
    if (next === Number(input.value)) {
      toast(delta > 0 ? "That's the maximum for one booking." : "That's the minimum.", { error: true });
      return;
    }
    input.value = next;
    updateTrip({ [key]: next }).then((res) => res && announce(`${input.getAttribute("aria-label")}: ${next}`));
  }

  /* ------------------------------------------------------------------------
     Destination cards: select (auto-fill To) and quick-add (+)
     ------------------------------------------------------------------------ */
  async function selectDestination(btn) {
    const res = await api("/api/destination/select", { id: btn.dataset.selectDest });
    if (!res.ok) return;
    if (btn.dataset.then === "reload") return reload(`Destination set to ${res.to_name}`);
    const input = $('[data-city-field="to_city"]');
    if (input) input.value = res.to_name;
    $$(".dest-card").forEach((c) => c.classList.toggle("is-selected", c.dataset.city === res.to_city));
    const wrap = $('[data-city-wrap="to_city"]');
    if (wrap) wrap.classList.remove("needs-value", "invalid");
    showTripError("");
    const summary = $("#tripSummary");
    if (summary) summary.textContent = res.summary;
    const cta = $("#searchCta");
    if (cta) {
      cta.classList.add("ready");
      cta.classList.remove("flash");
      void cta.offsetWidth;
      cta.classList.add("flash");
    }
    toast(`To: ${res.to_name} (dates & people kept)`, { link: res.results_url, linkText: "See results" });
  }

  // "+" adds the destination; tapping the ✓ again (un-ticking) removes it.
  function setQuickAdded(btn, added) {
    btn.classList.toggle("added", added);
    btn.setAttribute("aria-pressed", added ? "true" : "false");
    const label = btn.getAttribute("aria-label").replace(/^(Add to itinerary|In itinerary, tap to remove): /, "");
    btn.setAttribute("aria-label", (added ? "In itinerary, tap to remove: " : "Add to itinerary: ") + label);
  }

  // While the "Remove destination?" sheet is open: the card button and where Edit booking goes.
  let pendingRemoval = null;

  async function quickAdd(btn, { confirm = false } = {}) {
    const id = btn.dataset.quickAdd;
    const removing = btn.classList.contains("added");
    const url = removing ? "/api/itinerary/quick-remove" : "/api/itinerary/quick-add";
    const res = await api(url, removing ? { id, confirm } : { id }, { quiet: true });
    btn.classList.remove("pop");
    void btn.offsetWidth;
    btn.classList.add("pop");
    const sameDest = $$(`[data-quick-add="${id}"]`);
    if (res.ok && res.needs_confirm) return askBeforeRemoving(btn, res);
    if (confirm) {
      pendingRemoval = null;
      closeModal();
    }
    if (!res.ok) {
      // The server answered but disagreed (e.g. itinerary edited in another tab): it was
      // already added / already removed, so show that state.
      if (res.count !== undefined) {
        sameDest.forEach((b) => setQuickAdded(b, !removing));
        setBadge(res.count);
      }
      toast(res.error, { link: OTC.itineraryUrl, linkText: "Open" });
      return;
    }
    sameDest.forEach((b) => setQuickAdded(b, !removing));
    setBadge(res.count);
    toast(res.message, { link: OTC.itineraryUrl });
    rerank();
  }

  /* Un-ticking a destination that has more in it than the + added (stays, bookings,
     sights, notes...): list it all and let the traveller choose
     Remove / Edit booking instead / Keep <city>. Nothing changes until they choose. */
  function askBeforeRemoving(btn, res, { blockId = null } = {}) {
    const p = res.preview;
    // From a card: { btn, editUrl }. From the itinerary trash icon: { blockId } (already in Edit mode).
    pendingRemoval = blockId ? { blockId } : { btn, editUrl: res.edit_url };
    const fill = (list, items) => {
      list.innerHTML = "";
      items.forEach((text) => {
        const li = document.createElement("li");
        li.textContent = text;
        list.append(li);
      });
    };
    $("#ttlRemoveDest").textContent = `Remove ${p.title} from your trip?`;
    $("#rdIntro").textContent = p.cancel.length || p.remove.length
      ? `This is what's planned in ${p.title} (${p.dates}).` : `Nothing else is planned in ${p.title} (${p.dates}).`;
    fill($("#rdCancelList"), p.cancel);
    fill($("#rdRemoveList"), p.remove);
    $("#rdCancel").hidden = !p.cancel.length;
    $("#rdRemove").hidden = !p.remove.length;
    $("#rdPlanStop").hidden = !p.plan_stop || Boolean(blockId);
    $("[data-remove-dest-edit]").hidden = Boolean(blockId);
    $("#rdConfirmLabel").textContent = p.cancel.length ? "Remove & request cancellation" : `Remove ${p.title}`;
    $("[data-remove-dest-edit]").lastChild.textContent = p.cancel.length || p.remove.some((t) => t.startsWith("Stay:"))
      ? " Edit booking instead" : " Edit in itinerary instead";
    $("#rdKeep").textContent = `Keep ${p.title}`;
    $("[data-remove-dest-confirm]").disabled = false;
    openModal("remove-dest");
    setTimeout(() => $("#rdKeep").focus(), 80);   // safest choice gets focus, not Remove
  }

  async function confirmRemoval(el) {
    if (!pendingRemoval) return closeModal();
    el.disabled = true;
    if (pendingRemoval.blockId) {
      const res = await api("/api/itinerary/block/remove", { block_id: pendingRemoval.blockId, confirm: true });
      el.disabled = false;
      if (res.ok) {
        pendingRemoval = null;
        reload(res.message);
      }
      return;
    }
    await quickAdd(pendingRemoval.btn, { confirm: true });
    el.disabled = false;
  }

  // Trash icon in Edit mode: same Remove / Keep sheet, so bookings get a cancellation request too.
  async function deleteBlock(el) {
    const res = await api("/api/itinerary/block/remove", { block_id: el.dataset.blockRemove });
    if (res.ok && res.needs_confirm) askBeforeRemoving(null, res, { blockId: el.dataset.blockRemove });
  }

  /* Mock payment for a hotel cancellation fee (no real money, no refunds). */
  function openPay(el) {
    const form = $("[data-pay-form]");
    if (!form) return;
    form.payment_id.value = el.dataset.pay;
    $("#payWhat").textContent = `${el.dataset.payee} · ${el.dataset.what}`;
    $("#payAmount").textContent = "PKR " + Number(el.dataset.amount).toLocaleString("en-US");
    $(".form-error", form).textContent = "";
    openModal("pay");
  }

  async function editInsteadOfRemoving() {
    if (!pendingRemoval) return closeModal();
    const { editUrl } = pendingRemoval;
    pendingRemoval = null;
    await api("/api/ui", { key: "edit_mode", value: true }, { quiet: true });
    location.href = editUrl;
  }

  /* ------------------------------------------------------------------------
     Toggles: accessibility, speak aloud, sidebar, edit mode, offline
     ------------------------------------------------------------------------ */
  async function toggle(el) {
    const key = el.dataset.toggle;
    const value = el.type === "checkbox" ? el.checked : undefined;
    const res = await api("/api/ui", value === undefined ? { key } : { key, value });
    if (!res.ok) return;

    if (key === "accessibility_mode") {
      document.body.classList.toggle("a11y", res.value);
      $("#srBar").hidden = !res.value;
      $$('[data-toggle="accessibility_mode"]').forEach((b) => {
        b.classList.toggle("on", res.value);
        b.setAttribute("aria-pressed", String(res.value));
      });
      OTC.a11y = res.value;
      if (res.value) announce("Accessibility mode on. Large text and high contrast. Screen reader is reading focused controls.");
      else toast("Accessibility mode off");
    } else if (key === "speak_aloud") {
      OTC.speak = res.value;
      if (!res.value && "speechSynthesis" in window) window.speechSynthesis.cancel();
      announce(res.value ? "Speech on" : "Speech off");
    } else if (key === "offline_mode") {
      reload(res.value ? "Offline mode: only saved plans are available" : "Back online");
    } else if (key === "edit_mode") {
      reload(res.value ? "Edit mode on" : "Changes saved");
    }
  }

  async function toggleSidebar() {
    const layout = $("#minLayout");
    if (!layout) return;
    const open = !layout.classList.contains("sidebar-open");
    layout.classList.toggle("sidebar-open", open);
    const sidebar = $("#minSidebar");
    if (open) sidebar.removeAttribute("inert");
    else sidebar.setAttribute("inert", "");
    $$("[data-sidebar].avatar-btn").forEach((b) => b.setAttribute("aria-expanded", String(open)));
    api("/api/ui", { key: "sidebar_open", value: open }, { quiet: true });
    announce(open ? "Profile menu opened. Cards 2 and 3 of each row are hidden to avoid overlap." : "Profile menu closed.");
    if (open) setTimeout(() => sidebar.querySelector("button").focus(), 260);
  }

  /* ------------------------------------------------------------------------
     Utility forms: profile, password, invite, share, calendar
     ------------------------------------------------------------------------ */
  function formError(form, message) {
    const err = form.querySelector(".form-error");
    if (err) err.textContent = message || "";
  }

  function updateStrength(value, form = document) {
    const meter = form.querySelector(".meter span");
    const hint = form.querySelector("#pwdHint, .pwd-hint");
    if (!meter) return;
    let score = 0;
    if (value.length >= 8) score++;
    if (/\d/.test(value)) score++;
    if (/[a-z]/i.test(value)) score++;
    if (/[A-Z]/.test(value) && /[a-z]/.test(value)) score++;
    if (/[^A-Za-z0-9]/.test(value)) score++;
    const colours = ["#b3261e", "#b3261e", "#e67e22", "#f2a541", "#1e7d32", "#1e7d32"];
    meter.style.width = (score / 5) * 100 + "%";
    meter.style.background = colours[score];
    if (hint) hint.textContent = ["Too short", "Weak", "Fair", "Good", "Strong", "Very strong"][score];
  }

  const formHandlers = {
    async profile(form, data) {
      const res = await api("/api/profile", data, { quiet: true });
      if (!res.ok) return formError(form, res.error);
      reload(res.message);
    },
    async password(form, data) {
      const res = await api("/api/password", data, { quiet: true });
      if (!res.ok) {
        if (res.needs_signin) return;
        return formError(form, res.error);
      }
      form.reset();
      updateStrength("", form);
      closeModal();
      toast(res.message);
    },
    async login(form, data) {
      const res = await api("/api/auth/login", data, { quiet: true });
      if (!res.ok) return formError(form, res.error);
      sessionStorage.setItem("otc-toast", res.message);
      location.href = res.next;
    },
    async signup(form, data) {
      const res = await api("/api/auth/signup", data, { quiet: true });
      if (!res.ok) {
        formError(form, res.error);
        const field = res.errors && Object.keys(res.errors)[0];
        if (field && form.elements[field]) form.elements[field].focus();
        return;
      }
      sessionStorage.setItem("otc-toast", res.message);
      location.href = res.next;
    },
    async invite(form, data) {
      const res = await api("/api/invite", data, { quiet: true });
      if (!res.ok) return formError(form, res.error);
      const i = res.invite;
      const li = document.createElement("li");
      li.dataset.invite = i.id;
      li.innerHTML = `<span class="avatar sm"></span> <span class="who"></span> <em></em>
        <button class="icon-btn" data-invite-remove="${i.id}" aria-label="Remove">✕</button>`;
      li.querySelector(".avatar").textContent = i.contact[0].toUpperCase();
      li.querySelector(".who").textContent = i.contact;
      li.querySelector("em").textContent = `${i.role} · ${i.status}`;
      $("#inviteList").append(li);
      form.reset();
      toast(res.message);
    },
    async "day-item"(form, data) {
      const res = await api("/api/itinerary/day-item", data, { quiet: true });
      if (!res.ok) return formError(form, res.error);
      sessionStorage.setItem("otc-reopen-day", data.date);
      reload("Added to " + fmtDay(data.date));
    },
  };

  document.addEventListener("submit", async (e) => {
    const payForm = e.target.closest("[data-pay-form]");
    if (payForm) {
      e.preventDefault();
      const btn = payForm.querySelector("[type=submit]");
      btn.disabled = true;
      const res = await api("/api/payments/pay", { id: payForm.payment_id.value, method: payForm.method.value }, { quiet: true });
      btn.disabled = false;
      if (res.ok) return reload(res.message);
      $(".form-error", payForm).textContent = res.error;
      return;
    }
    const form = e.target;
    if (form.matches("[data-form]")) {
      e.preventDefault();
      formError(form, "");
      const data = Object.fromEntries(new FormData(form).entries());
      const btn = form.querySelector('[type="submit"]');
      if (btn) btn.disabled = true;
      await formHandlers[form.dataset.form](form, data);
      if (btn) btn.disabled = false;
    } else if (form.matches("[data-sight-add]")) {
      e.preventDefault();
      const name = form.elements.name.value;
      const res = await api("/api/itinerary/sight", { block_id: form.dataset.sightAdd, name, action: "add" });
      if (res.ok) reload(`${name} added`);
    } else if (form.matches("[data-notes]")) {
      e.preventDefault();
      const res = await api("/api/itinerary/notes", { block_id: form.dataset.notes, notes: form.elements.notes.value });
      if (res.ok) toast(res.message);
    }
  });

  async function createShare() {
    const res = await api("/api/share");
    if (!res.ok) return;
    $("#shareOut").hidden = false;
    $("#shareUrl").value = res.url;
    const text = encodeURIComponent("Here is my travel itinerary on Our Travel Companion: " + res.url);
    $("#shareWa").href = "https://wa.me/?text=" + text;
    $("#shareMail").href = "mailto:?subject=" + encodeURIComponent("Our trip itinerary") + "&body=" + text;
    $("#shareOpen").href = res.url;
    toast("Share link ready");
  }

  function renderCalendarEvents(events) {
    const list = $("#calList");
    list.innerHTML = "";
    events.forEach((ev) => {
      const li = document.createElement("li");
      li.innerHTML = `<div><b></b><br><small class="muted"></small></div>
        <a class="btn small ghost" target="_blank" rel="noopener">Open</a>`;
      li.querySelector("b").textContent = ev.title;
      li.querySelector("small").textContent = `${fmtDay(ev.start)} – ${fmtDay(ev.end)}`;
      li.querySelector("a").href = ev.link;
      li.querySelector("a").setAttribute("aria-label", "Open " + ev.title + " in Google Calendar");
      list.append(li);
    });
    if (!events.length) list.innerHTML = '<li class="muted">No plans to sync yet.</li>';
  }

  async function loadCalendarEvents() {
    const events = await fetch("/api/calendar/events").then((r) => r.json());
    renderCalendarEvents(events);
  }

  async function syncCalendar() {
    const consent = $("#calConsent").checked;
    const res = await api("/api/calendar/sync", { consent }, { quiet: true });
    if (!res.ok) {
      if (!res.needs_signin) $("#calError").textContent = res.error;
      return;
    }
    $("#calError").textContent = "";
    $("#calConnect").hidden = true;
    $("#calSynced").hidden = false;
    $("#calWhen").textContent = res.synced_at;
    renderCalendarEvents(res.events);
    toast(`${res.events.length} trip events synced to Google Calendar`);
  }

  /* ------------------------------------------------------------------------
     Search results: tabs, filters, add-to-itinerary
     ------------------------------------------------------------------------ */
  function showTab(key) {
    $$("[data-tab]").forEach((t) => t.setAttribute("aria-selected", String(t.dataset.tab === key)));
    $$(".panel").forEach((p) => (p.hidden = p.id !== "panel-" + key));
    const url = new URL(location.href);
    url.searchParams.set("tab", key);
    history.replaceState(null, "", url);
  }

  document.addEventListener("change", (e) => {
    const form = e.target.closest("form[data-autosubmit]");
    if (form) form.submit();
  });

  // The Save / Pre-book button waiting on the "Replace your booking?" sheet
  let pendingReplace = null;

  async function addItem(btn, { replace = false } = {}) {
    const res = await api("/api/itinerary/add", {
      type: btn.dataset.add,
      id: btn.dataset.id,
      prebook: Boolean(btn.dataset.prebook),
      leg: btn.dataset.leg || "",
      replace,
    });
    if (replace) {
      pendingReplace = null;
      closeModal();
    }
    if (!res.ok) return;
    if (res.needs_confirm) return askBeforeReplacing(btn, res.replace);
    btn.classList.add("btn-added");
    // Partner hotels must accept first, so the button says "Requested" until they answer
    const requested = (res.message || "").startsWith("Request sent");
    btn.innerHTML = "✓ " + (requested ? "Requested" : btn.dataset.prebook ? "Pre-booked" : "Added");
    btn.disabled = true;
    setBadge(res.count);
    toast(res.message, { link: OTC.itineraryUrl });
  }

  /* The stop's stay has a live hotel booking: ask before a new stay replaces it.
     Replace -> the hotel gets a cancellation request; Keep -> nothing changes. */
  function askBeforeReplacing(btn, r) {
    pendingReplace = btn;
    const verb = r.prebook ? "Pre-booking" : "Saving";
    $("#ttlReplaceStay").textContent = `Replace your ${r.current.split(" · ")[0]} booking?`;
    $("#rsIntro").textContent = `${verb} ${r.new} replaces the stay for ${r.title}.`;
    $("#rsCurrent").textContent = r.line;
    $("#rsHow").textContent = r.requested
      ? "The hotel is asked to cancel it. It stays in your itinerary as 'Cancellation requested' until they answer; if they keep it, you'll be told."
      : "You've already asked the hotel to cancel this booking; it stays in your itinerary until they answer.";
    $("#rsConfirmLabel").textContent = r.requested ? "Replace & request cancellation" : `Replace with ${r.new}`;
    $("#rsKeep").textContent = `Keep ${r.current.split(" · ")[0]}`;
    $("[data-replace-stay-confirm]").disabled = false;
    openModal("replace-stay");
    setTimeout(() => $("#rsKeep").focus(), 80);   // safest choice gets focus
  }

  async function confirmReplace(el) {
    if (!pendingReplace) return closeModal();
    el.disabled = true;
    await addItem(pendingReplace, { replace: true });
    el.disabled = false;
  }

  /* ------------------------------------------------------------------------
     Itinerary: leg pills, calendar grid, day sheet, edit actions
     ------------------------------------------------------------------------ */
  const PAGE = 24; // 4 rows x 6 columns, matching the sketch
  let gridPage = 0;

  function dayCells() {
    return $$("#calGrid .day");
  }

  function renderGridPage() {
    const cells = dayCells();
    if (!cells.length) return;
    const pages = Math.ceil(cells.length / PAGE);
    gridPage = Math.max(0, Math.min(gridPage, pages - 1));
    const from = gridPage * PAGE;
    const shown = cells.slice(from, from + PAGE);
    cells.forEach((c, i) => c.classList.toggle("page-hidden", i < from || i >= from + PAGE));
    $("#gridLabel").textContent = `${fmtDay(shown[0].dataset.date, { day: "numeric", month: "short" })} – ${fmtDay(
      shown[shown.length - 1].dataset.date, { day: "numeric", month: "short" })}${pages > 1 ? ` (${gridPage + 1}/${pages})` : ""}`;
    $$("[data-grid-page]").forEach((b) => {
      const dir = Number(b.dataset.gridPage);
      b.disabled = (dir < 0 && gridPage === 0) || (dir > 0 && gridPage >= pages - 1);
    });
  }

  function setLeg(leg) {
    const blocks = $("#blocks");
    if (!blocks) return;
    const current = blocks.dataset.activeLeg || "";
    const next = leg === current ? "" : leg;
    blocks.dataset.activeLeg = next;
    $$(".block").forEach((b) => b.classList.toggle("dim", Boolean(next) && b.dataset.leg !== next));
    $$(".leg-pill").forEach((p) => {
      const on = p.dataset.leg === next;
      p.classList.toggle("on", on);
      p.setAttribute("aria-pressed", String(on));
    });
    if (next) {
      const first = $(`.block[data-leg="${CSS.escape(next)}"]`);
      if (first) first.scrollIntoView({ block: "start" });
      announce(`Showing ${next}`);
    } else announce("Showing all locations");
    if (!OTC.readonly) api("/api/itinerary/leg", { leg }, { quiet: true });
  }

  function itemsForDate(date) {
    const items = [];
    (OTC.itinerary.blocks || []).forEach((b) => {
      b.events.filter((e) => e.date === date).forEach((e) => items.push({ block: b, event: e }));
      if (b.stay && b.start <= date && date < b.end) {
        const night = Math.round((new Date(date) - new Date(b.start)) / 86400000) + 1;
        items.push({ block: b, stayNight: `Night ${night} of ${b.stay.nights} at ${b.stay.name}` });
      }
    });
    return items;
  }

  function highlightDay(date, { openSheet = false } = {}) {
    dayCells().forEach((c) => {
      const on = c.dataset.date === date;
      c.classList.toggle("selected", on);
      c.setAttribute("aria-selected", String(on));
    });
    $$(".ev.hl").forEach((e) => e.classList.remove("hl"));
    $$(".block.focus").forEach((b) => b.classList.remove("focus"));
    $$(".day-add-btn").forEach((b) => b.remove());

    const cell = $(`#calGrid .day[data-date="${date}"]`);
    const blockId = cell ? cell.dataset.blockId : "";
    const block = blockId ? $("#block-" + blockId) : null;
    if (!block) {
      if (!OTC.readonly) openDaySheet(date);
      return;
    }
    if (block.classList.contains("dim")) setLeg("");
    block.classList.add("focus");
    $$(`.ev[data-date="${date}"]`, block).forEach((e) => e.classList.add("hl"));
    block.scrollIntoView({ block: "center" });
    block.focus({ preventScroll: true });
    setTimeout(() => block.classList.remove("focus"), 2400);

    if (!OTC.readonly) {
      const add = document.createElement("div");
      add.className = "row gap day-add-btn";
      add.style.marginTop = ".5em";
      add.innerHTML = `<button class="btn small primary" data-open-day="${date}">＋ Add for ${fmtDay(date)}</button>
        <button class="btn small ghost" data-back-to-grid>↓ Calendar</button>`;
      block.append(add);
      if (openSheet) openDaySheet(date);
    }
    announce(`${fmtDay(date)} selected. ${block.getAttribute("aria-label")}`);
  }

  function openDaySheet(date) {
    const items = itemsForDate(date);
    const cell = $(`#calGrid .day[data-date="${date}"]`);
    const blockId = cell ? cell.dataset.blockId : "";
    const block = (OTC.itinerary.blocks || []).find((b) => b.id === blockId);
    $("#ttlDay").textContent = fmtDay(date, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
    $("#dayDate").value = date;
    $("#dayWhere").textContent = block
      ? `${block.title} · ${block.leg} (${fmtDay(block.start, { day: "numeric", month: "short" })} – ${fmtDay(block.end, { day: "numeric", month: "short" })})`
      : "Free day: nothing planned yet. Choose the city for this day.";
    $("#dayCityWrap").hidden = Boolean(block);

    const list = $("#dayItems");
    list.innerHTML = "";
    items.forEach((it) => {
      const li = document.createElement("li");
      if (it.stayNight) {
        li.innerHTML = `<span>🛏</span><span class="grow"></span>`;
        li.querySelector(".grow").textContent = it.stayNight;
      } else {
        li.innerHTML = `<span class="ev-date"></span><span class="grow"></span>
          <button class="icon-btn mini" aria-label="Remove">✕</button>`;
        li.querySelector(".ev-date").textContent = it.event.time || "—";
        li.querySelector(".grow").textContent = it.event.text;
        const rm = li.querySelector("button");
        rm.dataset.eventRemove = it.event.id;
        rm.dataset.blockId = it.block.id;
        rm.setAttribute("aria-label", "Remove " + it.event.text);
      }
      list.append(li);
    });
    if (!items.length) list.innerHTML = '<li class="muted">No items on this day yet.</li>';
    formError($('[data-form="day-item"]'), "");
    openModal("day");
  }

  async function selectDay(cell) {
    const date = cell.dataset.date;
    const wasSelected = cell.classList.contains("selected");
    if (!OTC.readonly) api("/api/itinerary/select-date", { date }, { quiet: true });
    // A second tap on an already-selected day opens the add sheet directly.
    highlightDay(date, { openSheet: wasSelected });
  }

  async function toggleOfflineCache(btn) {
    const res = await api("/api/itinerary/offline-cache", { block_id: btn.dataset.offlineCache });
    if (!res.ok) return;
    btn.classList.toggle("cached", res.cached);
    btn.setAttribute("aria-pressed", String(res.cached));
    btn.lastChild.textContent = res.cached ? " Offline view" : " Save offline";
    const block = (OTC.itinerary.blocks || []).find((b) => b.id === btn.dataset.offlineCache);
    if (block) block.offline = res.cached;
    cacheOffline();
    toast(res.cached ? "Saved for offline viewing" : "Removed from offline storage");
  }

  /* NFR4: keep a copy of offline-enabled blocks in the browser */
  function cacheOffline() {
    if (!OTC.itinerary || OTC.readonly) return;
    const blocks = OTC.itinerary.blocks.filter((b) => b.offline);
    const stamp = new Date().toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
    try {
      localStorage.setItem("otc-offline-cache", JSON.stringify({ savedAt: stamp, blocks }));
    } catch (err) {
      /* storage can be unavailable in private mode; the prototype keeps working */
    }
    const note = $("#cacheNote");
    if (note) {
      note.textContent = OTC.offline
        ? `Offline: showing ${blocks.length} saved block${blocks.length === 1 ? "" : "s"} (cached ${stamp}).`
        : `${blocks.length} of ${OTC.itinerary.blocks.length} blocks saved on this phone for offline viewing · ${stamp}`;
    }
  }

  /* ------------------------------------------------------------------------
     One delegated click handler for the whole app
     ------------------------------------------------------------------------ */
  document.addEventListener("click", async (e) => {
    const t = e.target;
    const phone = t.closest("#phone");
    if (phone && document.body.classList.contains("a11y")) announce(describe(t));

    // Account-only features are blocked for guests (FR9)
    const account = t.closest("[data-account]");
    if (account && OTC.guest) {
      e.preventDefault();
      toast("Sign in to use this. Guests can browse only.", { error: true });
      openModal("profile");
      return;
    }

    let el;
    if ((el = t.closest("[data-open]"))) return openModal(el.dataset.open);
    if (t.closest("[data-close]") || t.id === "scrim") return closeModal();
    if ((el = t.closest("[data-select-dest]"))) return selectDestination(el);
    if ((el = t.closest("[data-quick-add]"))) return quickAdd(el);
    if ((el = t.closest("[data-remove-dest-confirm]"))) return confirmRemoval(el);
    if (t.closest("[data-remove-dest-edit]")) return editInsteadOfRemoving();
    if ((el = t.closest("[data-toggle]")) && el.tagName !== "INPUT") return toggle(el);
    if (t.closest("[data-sidebar]")) return toggleSidebar();
    if ((el = t.closest("[data-more]"))) {
      const grid = $("#" + el.dataset.more);
      const open = !grid.classList.contains("expanded");
      grid.classList.toggle("expanded", open);
      el.setAttribute("aria-expanded", String(open));
      el.querySelector("span").textContent = open ? "Less" : "More";
      return announce(open ? "More destinations shown" : "Extra destinations hidden");
    }
    if ((el = t.closest("[data-step]"))) return step(el.dataset.step, Number(el.dataset.delta));
    if ((el = t.closest("[data-city-search]"))) {
      pickerField = el.dataset.citySearch;
      $("#ttlCity").textContent = pickerField === "from_city" ? "Travelling from" : "Travelling to";
      $("#citySearch").value = "";
      return openModal("city");
    }
    if ((el = t.closest("[data-pick-city]"))) {
      const res = await pickCity(pickerField, el.dataset.pickCity);
      if (res) closeModal();
      return;
    }
    if ((el = t.closest("[data-map]"))) return openMap(el.dataset.map);
    if (t.closest("[data-geolocate]")) return geolocate();
    if ((el = t.closest("[data-reveal]"))) {
      const input = el.parentElement.querySelector("input");
      input.type = input.type === "password" ? "text" : "password";
      el.setAttribute("aria-label", input.type === "password" ? "Show password" : "Hide password");
      return;
    }
    if ((el = t.closest("[data-copy]"))) {
      const input = $(el.dataset.copy);
      try {
        await navigator.clipboard.writeText(input.value);
      } catch (err) {
        input.select();
        document.execCommand("copy");
      }
      return toast("Link copied");
    }
    if (t.closest("[data-share-create]")) return createShare();
    if (t.closest("[data-cal-sync]")) return syncCalendar();
    if (t.closest("[data-cal-disconnect]")) {
      const res = await api("/api/calendar/disconnect");
      if (res.ok) {
        $("#calConnect").hidden = false;
        $("#calSynced").hidden = true;
        toast("Google Calendar disconnected");
      }
      return;
    }
    if ((el = t.closest("[data-message-sent]"))) {
      // The link itself opens WhatsApp / email; this only marks the message as sent in the outbox.
      el.closest("li").classList.add("sent");
      api("/api/outbox/sent", { id: el.dataset.messageSent }, { quiet: true });
      return;
    }
    if ((el = t.closest("[data-trip-switch]"))) {
      const owner = el.dataset.tripSwitch === "mine" ? "mine" : Number(el.dataset.tripSwitch);
      const res = await api("/api/trip/switch", { owner });
      if (res.ok) {
        sessionStorage.setItem("otc-toast", res.message);
        location.href = OTC.itineraryUrl;
      }
      return;
    }
    if ((el = t.closest("[data-invite-remove]"))) {
      const res = await api("/api/invite/remove", { id: el.dataset.inviteRemove });
      if (res.ok) el.closest("li").remove();
      return toast("Invite removed");
    }
    if (t.closest("[data-logout]")) {
      const res = await api("/api/auth/logout");
      if (res.ok) {
        sessionStorage.setItem("otc-toast", res.message);
        location.href = res.next;
      }
      return;
    }
    if ((el = t.closest("[data-demo-fill]"))) {
      const form = $('[data-form="login"]');
      if (!form) return;
      form.email.value = el.dataset.demoFill;
      form.password.value = el.dataset.demoPass;
      return form.requestSubmit();
    }
    if ((el = t.closest("[data-reset]"))) {
      const empty = el.dataset.reset === "empty";
      if (!confirm(empty ? "Start a new empty trip? Your current plan will be cleared." : "Reset everything to the sample trip?")) return;
      const res = await api("/api/reset", { empty });
      if (res.ok) reload(empty ? "New empty trip started" : "Sample trip restored");
      return;
    }

    // Owner answers shown to the traveller
    if ((el = t.closest("[data-update-dismiss]"))) {
      const id = el.dataset.updateDismiss;
      const res = await api("/api/updates/read", id ? { id } : {});
      if (!res.ok) return;
      const box = $("#travellerUpdates");
      if (!id) box.remove();
      else {
        el.closest(".update").remove();
        if (!box.querySelector(".update")) box.remove();
      }
      return;
    }

    // Results
    if ((el = t.closest("[data-tab]"))) return showTab(el.dataset.tab);
    if ((el = t.closest("[data-add]"))) return addItem(el);
    if ((el = t.closest("[data-replace-stay-confirm]"))) return confirmReplace(el);

    // Itinerary
    if ((el = t.closest("[data-leg]")) && el.classList.contains("leg-pill")) return setLeg(el.dataset.leg);
    if ((el = t.closest("#calGrid .day"))) return selectDay(el);
    if ((el = t.closest("[data-grid-page]"))) {
      gridPage += Number(el.dataset.gridPage);
      return renderGridPage();
    }
    if ((el = t.closest("[data-open-day]"))) return openDaySheet(el.dataset.openDay);
    if (t.closest("[data-back-to-grid]")) return $(".cal-grid-wrap").scrollIntoView({ block: "end" });
    if ((el = t.closest("[data-offline-cache]"))) return toggleOfflineCache(el);
    if ((el = t.closest("[data-event-remove]"))) {
      const res = await api("/api/itinerary/event/remove", { block_id: el.dataset.blockId, event_id: el.dataset.eventRemove });
      if (res.ok) {
        if (!$("#modal-day").hidden) sessionStorage.setItem("otc-reopen-day", $("#dayDate").value);
        reload(res.message || "Item removed");
      }
      return;
    }
    if ((el = t.closest("[data-sight-remove]"))) {
      const res = await api("/api/itinerary/sight", { block_id: el.dataset.blockId, name: el.dataset.sightRemove, action: "remove" });
      if (res.ok) reload(`${el.dataset.sightRemove} removed`);
      return;
    }
    if ((el = t.closest("[data-dining-remove]"))) {
      const res = await api("/api/itinerary/dining/remove", { block_id: el.dataset.blockId, name: el.dataset.diningRemove });
      if (res.ok) reload(`${el.dataset.diningRemove} removed`);
      return;
    }
    if ((el = t.closest("[data-block-remove]"))) return deleteBlock(el);
    if ((el = t.closest("[data-pay]"))) return openPay(el);
  });

  // Checkbox toggles (offline simulation, speak aloud) fire on change
  document.addEventListener("change", (e) => {
    if (e.target.matches("input[data-toggle]")) toggle(e.target);
  });

  /* ------------------------------------------------------------------------
     Page start-up
     ------------------------------------------------------------------------ */
  function startClock() {
    const clock = $("#clock");
    if (!clock) return;
    const tick = () => (clock.textContent = new Date().toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" }));
    tick();
    setInterval(tick, 30000);
  }

  function initItinerary() {
    const cells = dayCells();
    if (!cells.length) return;
    const idx = cells.findIndex((c) => c.dataset.date === OTC.selectedDate);
    gridPage = idx >= 0 ? Math.floor(idx / PAGE) : 0;
    renderGridPage();
    cacheOffline();
    const reopen = sessionStorage.getItem("otc-reopen-day");
    if (reopen) {
      sessionStorage.removeItem("otc-reopen-day");
      setTimeout(() => openDaySheet(reopen), 200);
    }
  }

  // Shared helpers for the owner-side scripts (restaurant.js, hotel.js)
  window.OTCApp = { api, toast, openModal, closeModal, reload, announce, setBadge, fmtDay };

  startClock();
  restoreAfterReload();
  if (OTC.view === "itinerary" || OTC.view === "shared") initItinerary();
})();
