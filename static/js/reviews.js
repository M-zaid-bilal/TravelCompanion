/* ==========================================================================
   Reviews for stays and restaurants (traveller sheet + owner dashboard cards)
   The markup comes from templates/_reviews.html. Every filter change fetches
   a fresh copy of that fragment from /reviews/<kind>/<id>; writing or deleting
   a review reloads the page (so card ratings, filters and Match % update) and
   reopens the sheet.
   Also: "Recommended for you" links scroll to and highlight their stay card.
   ========================================================================== */
(() => {
  "use strict";

  const { api, toast, openModal, reload } = window.OTCApp;
  const $ = (sel, root = document) => root.querySelector(sel);
  const REOPEN_KEY = "otc-reopen-reviews";

  function fragmentUrl(kind, id, params = {}) {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => v && q.set(k, v));
    return `/reviews/${encodeURIComponent(kind)}/${encodeURIComponent(id)}${q.toString() ? "?" + q : ""}`;
  }

  async function fetchFragment(url) {
    const res = await fetch(url);
    if (!res.ok) throw new Error("HTTP " + res.status);
    const tpl = document.createElement("template");
    tpl.innerHTML = (await res.text()).trim();
    return tpl.content.querySelector("[data-rv-root]");
  }

  // Re-render one reviews block, keeping its current filters unless overridden
  async function refresh(root, overrides = {}) {
    const d = root.dataset;
    const params = { sort: d.sort, trip: d.trip, stars: d.stars, limit: d.limit, owner: d.owner, ...overrides };
    try {
      const fresh = await fetchFragment(fragmentUrl(d.kind, d.id, params));
      root.replaceWith(fresh);
      return fresh;
    } catch (err) {
      toast("Could not load reviews.", { error: true });
      return root;
    }
  }

  async function openReviews(kind, id) {
    const body = $("#reviewsBody");
    if (!body) return;
    body.innerHTML = '<p class="muted">Loading reviews…</p>';
    openModal("reviews");
    try {
      const root = await fetchFragment(fragmentUrl(kind, id));
      body.replaceChildren(root);
      $("#reviewsTitle").textContent = root.dataset.name;
    } catch (err) {
      body.innerHTML = '<p class="form-error">Could not load reviews. Check your connection and try again.</p>';
    }
  }

  // After a change that affects ratings: reload, and reopen the sheet if we were in it
  function reloadKeepingSheet(root, message) {
    if (root.closest("#reviewsBody")) sessionStorage.setItem(REOPEN_KEY, `${root.dataset.kind}:${root.dataset.id}`);
    reload(message);
  }

  function ids(root, el, attr) {
    return { kind: root.dataset.kind, id: root.dataset.id, review_id: el.getAttribute(attr) };
  }

  function setError(form, message) {
    const p = form.querySelector(".form-error");
    if (p) p.textContent = message || "";
  }

  /* ---------------- clicks ---------------- */
  document.addEventListener("click", async (e) => {
    const t = e.target;
    let el;

    if ((el = t.closest("[data-reviews-open]"))) return openReviews(el.dataset.kind, el.dataset.id);

    // "Recommended for you" -> scroll to the stay card and flash it
    if ((el = t.closest("[data-scroll-to]"))) {
      const card = document.getElementById(el.dataset.scrollTo);
      if (!card) return;
      e.preventDefault();
      card.scrollIntoView({ behavior: "smooth", block: "center" });
      card.classList.remove("flash");
      void card.offsetWidth;
      card.classList.add("flash");
      card.focus({ preventScroll: true });
      return;
    }

    const root = t.closest("[data-rv-root]");
    if (!root) return;

    if ((el = t.closest("button[data-rv-param]"))) {
      const fresh = await refresh(root, { [el.dataset.rvParam]: el.dataset.value });
      const same = fresh.querySelector(`button[data-rv-param="${el.dataset.rvParam}"].on`);
      if (same) same.focus();
      return;
    }
    if ((el = t.closest("[data-rv-helpful]"))) {
      const res = await api("/api/reviews/helpful", ids(root, el, "data-rv-helpful"));
      if (res.ok) {
        await refresh(root);
        toast(res.message);
      }
      return;
    }
    if ((el = t.closest("[data-rv-remove]"))) {
      if (!confirm("Delete your review? This can't be undone.")) return;
      const res = await api("/api/reviews/remove", ids(root, el, "data-rv-remove"));
      if (res.ok) reloadKeepingSheet(root, res.message);
      return;
    }
    if ((el = t.closest("[data-rv-reply-toggle]"))) {
      const form = root.querySelector(`[data-rv-reply-form="${el.dataset.rvReplyToggle}"]`);
      form.hidden = !form.hidden;
      el.setAttribute("aria-expanded", String(!form.hidden));
      if (!form.hidden) form.querySelector("textarea").focus();
      return;
    }
    if ((el = t.closest("[data-rv-reply-delete]"))) {
      const res = await api("/api/reviews/reply", { ...ids(root, el, "data-rv-reply-delete"), text: "" });
      if (res.ok) {
        await refresh(root);
        toast(res.message);
      }
    }
  });

  /* ---------------- sort select, character counter ---------------- */
  document.addEventListener("change", (e) => {
    const sel = e.target.closest("select[data-rv-param]");
    const root = sel && sel.closest("[data-rv-root]");
    if (root) refresh(root, { [sel.dataset.rvParam]: sel.value }).then((fresh) => {
      const again = fresh.querySelector("select[data-rv-param]");
      if (again) again.focus();
    });
  });

  document.addEventListener("input", (e) => {
    if (!e.target.matches("[data-count]")) return;
    const out = $(e.target.dataset.count);
    if (out) out.textContent = e.target.value.length;
  });

  /* ---------------- write a review, owner reply ---------------- */
  document.addEventListener("submit", async (e) => {
    const form = e.target;
    const root = form.closest("[data-rv-root]");
    if (!root) return;

    if (form.matches("[data-rv-form]")) {
      e.preventDefault();
      const data = Object.fromEntries(new FormData(form).entries());
      if (!data.stars) return setError(form, "Tap 1 to 5 stars to rate your visit.");
      setError(form, "");
      const btn = form.querySelector('[type="submit"]');
      btn.disabled = true;
      const res = await api("/api/reviews", { kind: root.dataset.kind, id: root.dataset.id, ...data }, { quiet: true });
      btn.disabled = false;
      if (!res.ok) return setError(form, res.error);
      reloadKeepingSheet(root, res.message);
      return;
    }

    const reviewId = form.dataset.rvReplyForm;
    if (reviewId) {
      e.preventDefault();
      const text = form.elements.text.value.trim();
      if (!text) return setError(form, "Write a reply first, or use Remove reply.");
      const res = await api("/api/reviews/reply", { kind: root.dataset.kind, id: root.dataset.id, review_id: reviewId, text }, { quiet: true });
      if (!res.ok) return setError(form, res.error);
      await refresh(root);
      toast(res.message);
    }
  });

  /* ---------------- reopen the sheet after a reload ---------------- */
  const reopen = sessionStorage.getItem(REOPEN_KEY);
  if (reopen) {
    sessionStorage.removeItem(REOPEN_KEY);
    const [kind, id] = reopen.split(":");
    setTimeout(() => openReviews(kind, id), 200);
  }
})();
