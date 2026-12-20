(function () {
  "use strict";

  var MAX = 5000;
  var $ = function (id) { return document.getElementById(id); };
  var input = $("note-input"), saveBtn = $("save-btn"), clearBtn = $("clear-btn");
  var counter = $("char-counter"), grid = $("notes-grid"), empty = $("empty-state");
  var loading = $("loading"), searchInput = $("search-input"), totalEl = $("total-count");
  var confirmModal = $("confirm"), confirmOk = $("confirm-ok"), confirmCancel = $("confirm-cancel");

  var currentSearch = "";
  var pendingDeleteId = null;
  var lastFocus = null;

  /* ---------- helpers ---------- */
  function toast(message, type) {
    var el = document.createElement("div");
    el.className = "toast " + (type || "");
    el.textContent = message; // textContent: never render user data as HTML
    $("toasts").appendChild(el);
    setTimeout(function () {
      el.classList.add("out");
      setTimeout(function () { el.remove(); }, 300);
    }, 3200);
  }

  function api(path, options) {
    return fetch(path, options).then(function (res) {
      return res.json().catch(function () { return null; }).then(function (body) {
        if (!res.ok || !body || body.success === false) {
          var msg = (body && body.error) || "Something went wrong (" + res.status + ").";
          throw new Error(msg);
        }
        return body;
      });
    });
  }

  function formatDate(iso) {
    var d = new Date(iso);
    if (isNaN(d)) return iso;
    return d.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }) +
      " · " + d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  }

  function svg(pathD, extra) {
    var ns = "http://www.w3.org/2000/svg";
    var s = document.createElementNS(ns, "svg");
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("width", "17"); s.setAttribute("height", "17");
    s.setAttribute("fill", extra && extra.fill ? "currentColor" : "none");
    s.setAttribute("stroke", "currentColor"); s.setAttribute("stroke-width", "2");
    s.setAttribute("stroke-linecap", "round"); s.setAttribute("stroke-linejoin", "round");
    pathD.forEach(function (d) {
      var p = document.createElementNS(ns, "path");
      p.setAttribute("d", d);
      s.appendChild(p);
    });
    return s;
  }

  function actionButton(label, icon, cls, handler, fill) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = "act " + (cls || "");
    b.title = label;
    b.setAttribute("aria-label", label);
    b.appendChild(svg(icon, { fill: fill }));
    b.addEventListener("click", handler);
    return b;
  }

  // Append text to a node, wrapping case-insensitive matches in <mark> (safe DOM only).
  function appendHighlighted(node, text, term) {
    if (!term) { node.textContent = text; return; }
    var lower = text.toLowerCase(), t = term.toLowerCase(), i = 0, idx;
    while ((idx = lower.indexOf(t, i)) !== -1) {
      if (idx > i) node.appendChild(document.createTextNode(text.slice(i, idx)));
      var m = document.createElement("mark");
      m.textContent = text.slice(idx, idx + t.length);
      node.appendChild(m);
      i = idx + t.length;
    }
    if (i < text.length) node.appendChild(document.createTextNode(text.slice(i)));
  }

  /* ---------- rendering ---------- */
  function buildCard(note) {
    var card = document.createElement("article");
    card.className = "note-card" + (note.pinned ? " pinned" : "");
    card.dataset.id = note.id;

    var body = document.createElement("p");
    body.className = "note-text";
    appendHighlighted(body, note.text, currentSearch);

    var foot = document.createElement("div");
    foot.className = "note-foot";

    var date = document.createElement("span");
    date.className = "note-date";
    if (note.pinned) {
      var pb = document.createElement("span");
      pb.className = "pin-badge";
      pb.textContent = "Pinned";
      date.appendChild(pb);
    }
    var dt = document.createElement("span");
    dt.textContent = formatDate(note.created_at);
    date.appendChild(dt);

    var actions = document.createElement("div");
    actions.className = "note-actions";
    actions.appendChild(actionButton(note.pinned ? "Unpin note" : "Pin note",
      ["M12 17v5", "M9 3h6l-1 7 3 3v2H7v-2l3-3z"], note.pinned ? "on" : "",
      function () { togglePin(note); }, note.pinned));
    actions.appendChild(actionButton("Copy note",
      ["M9 9h11v11H9z", "M5 15H4V4h11v1"], "", function () { copyNote(note); }));
    actions.appendChild(actionButton("Delete note",
      ["M3 6h18", "M8 6V4h8v2", "M6 6l1 14h10l1-14", "M10 11v6", "M14 11v6"], "act-del",
      function () { askDelete(note.id); }));

    foot.appendChild(date);
    foot.appendChild(actions);
    card.appendChild(body);
    card.appendChild(foot);
    return card;
  }

  function render(notes, total) {
    grid.replaceChildren();
    notes.forEach(function (n) { grid.appendChild(buildCard(n)); });
    totalEl.textContent = total;
    var isEmpty = notes.length === 0;
    empty.hidden = !isEmpty;
    if (isEmpty) {
      var searching = !!currentSearch;
      $("empty-title").textContent = searching ? "No matching notes" : "No notes yet";
      $("empty-text").textContent = searching
        ? "Nothing matched your search. Try a different keyword."
        : "Your first thought is waiting. Type something above and hit Save.";
    }
  }

  /* ---------- data ---------- */
  function loadNotes(showSpinner) {
    if (showSpinner) { loading.hidden = false; empty.hidden = true; grid.replaceChildren(); }
    var url = "/notes" + (currentSearch ? "?search=" + encodeURIComponent(currentSearch) : "");
    return api(url).then(function (body) {
      render(body.data, body.total);
    }).catch(function (err) {
      toast("Could not load notes: " + err.message, "error");
    }).then(function () { loading.hidden = true; });
  }

  function saveNote() {
    var text = input.value;
    if (!text.trim()) {
      toast("Write something first. Empty notes can't be saved.", "error");
      input.focus();
      return;
    }
    saveBtn.disabled = true;
    saveBtn.classList.add("is-loading");
    api("/notes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: text })
    }).then(function () {
      input.value = "";
      updateCounter();
      toast("Note saved.", "success");
      // Reset search so the new note is visible immediately.
      if (currentSearch) { currentSearch = ""; searchInput.value = ""; }
      return loadNotes(false);
    }).catch(function (err) {
      toast(err.message, "error");
    }).then(function () {
      saveBtn.disabled = false;
      saveBtn.classList.remove("is-loading");
    });
  }

  function copyNote(note) {
    function fallback() {
      var ta = document.createElement("textarea");
      ta.value = note.text;
      ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      var done = false;
      try { done = document.execCommand("copy"); } catch (e) {}
      ta.remove();
      toast(done ? "Copied to clipboard." : "Copy failed.", done ? "success" : "error");
    }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(note.text)
        .then(function () { toast("Copied to clipboard.", "success"); }, fallback);
    } else { fallback(); }
  }

  function togglePin(note) {
    api("/notes/" + note.id + "/pin", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pinned: !note.pinned })
    }).then(function () {
      toast(note.pinned ? "Note unpinned." : "Note pinned.", "success");
      return loadNotes(false);
    }).catch(function (err) { toast(err.message, "error"); });
  }

  /* ---------- delete with confirmation ---------- */
  function askDelete(id) {
    pendingDeleteId = id;
    lastFocus = document.activeElement;
    confirmModal.hidden = false;
    confirmCancel.focus();
  }
  function closeConfirm() {
    confirmModal.hidden = true;
    pendingDeleteId = null;
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }
  confirmCancel.addEventListener("click", closeConfirm);
  confirmModal.addEventListener("click", function (e) { if (e.target === confirmModal) closeConfirm(); });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !confirmModal.hidden) closeConfirm();
  });
  confirmOk.addEventListener("click", function () {
    var id = pendingDeleteId;
    if (id == null) return;
    confirmOk.disabled = true;
    api("/notes/" + id, { method: "DELETE" }).then(function () {
      closeConfirm();
      var card = grid.querySelector('[data-id="' + id + '"]');
      if (card) card.classList.add("removing");
      toast("Note deleted.", "success");
      setTimeout(function () { loadNotes(false); }, 250);
    }).catch(function (err) {
      closeConfirm();
      toast(err.message, "error");
      loadNotes(false);
    }).then(function () { confirmOk.disabled = false; });
  });

  /* ---------- editor ---------- */
  function updateCounter() {
    var n = input.value.length;
    counter.textContent = n + " / " + MAX;
    counter.classList.toggle("warn", n > MAX * 0.95);
  }
  input.addEventListener("input", updateCounter);
  input.addEventListener("keydown", function (e) {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); saveNote(); }
  });
  saveBtn.addEventListener("click", saveNote);
  clearBtn.addEventListener("click", function () { input.value = ""; updateCounter(); input.focus(); });

  /* ---------- search (debounced, server-side) ---------- */
  var searchTimer;
  searchInput.addEventListener("input", function () {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(function () {
      currentSearch = searchInput.value.trim();
      loadNotes(false);
    }, 250);
  });

  /* ---------- theme ---------- */
  $("theme-toggle").addEventListener("click", function () {
    var next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    try { localStorage.setItem("quicknote-theme", next); } catch (e) {}
  });

  /* ---------- init ---------- */
  $("current-date").textContent = new Date().toLocaleDateString(undefined,
    { weekday: "short", month: "short", day: "numeric", year: "numeric" });
  updateCounter();
  loadNotes(true);
})();
