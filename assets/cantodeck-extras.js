/* CantoDeck extras: picture-source settings with saved API keys.
 *
 * The app's React bundle is compiled, so this file adds to it from outside:
 *  - replaces the single "Pixabay key" field in "Voice & images" with a list
 *    of picture sources (on/off, order, API key, key test)
 *  - keeps the keys and choices in this browser's localStorage
 *  - adds the chosen sources to every /api/generate request
 *  - remembers the Google Cloud TTS key typed in the audio section
 */
(function () {
  "use strict";

  var STORE = "cantodeck.imageSources.v1";
  var GKEY = "cantodeck.googleKey.v1";
  var LOCAL = ["localhost", "127.0.0.1", "0.0.0.0"].indexOf(location.hostname) >= 0;
  var API = window.CANTODECK_API || (LOCAL ? "http://localhost:8000" : "port/8000");

  var CATALOG = [
    { id: "pixabay", name: "Pixabay", kind: "Photos and illustrations", note: "free key, no card, 100 searches a minute", url: "https://pixabay.com/api/docs/", recommended: true },
    { id: "serper", name: "Serper", kind: "Google Images", note: "2,500 free searches once, no card", url: "https://serper.dev/api-key" },
    { id: "serpapi", name: "SerpApi", kind: "Google Images", note: "250 free searches a month", url: "https://serpapi.com/manage-api-key" },
    { id: "brave", name: "Brave", kind: "Web image search", note: "about $5 free credit a month, card required", url: "https://api-dashboard.search.brave.com/app/keys" },
    { id: "unsplash", name: "Unsplash", kind: "Stock photos", note: "free, 50 searches an hour", url: "https://unsplash.com/oauth/applications" },
    { id: "pexels", name: "Pexels", kind: "Stock photos", note: "free, 200 searches an hour", url: "https://www.pexels.com/api/" },
    { id: "openverse", name: "Openverse", kind: "Openly licensed photos", note: "no key needed", free: true },
    { id: "wikimedia", name: "Wikimedia Commons", kind: "Encyclopedia photos", note: "no key needed", free: true }
  ];
  var byId = {};
  CATALOG.forEach(function (c) { byId[c.id] = c; });
  var serverKeys = {};

  function read(key, fallback) {
    try { var v = localStorage.getItem(key); return v ? JSON.parse(v) : fallback; } catch (e) { return fallback; }
  }
  function write(key, val) {
    try { localStorage.setItem(key, JSON.stringify(val)); } catch (e) { /* private mode */ }
  }

  function load() {
    var saved = read(STORE, null) || [];
    var out = [], seen = {};
    saved.forEach(function (s) {
      if (byId[s.id] && !seen[s.id]) { seen[s.id] = 1; out.push({ id: s.id, on: !!s.on, key: s.key || "" }); }
    });
    CATALOG.forEach(function (c) {
      if (!seen[c.id]) out.push({ id: c.id, on: !!c.free, key: "" });
    });
    return out;
  }
  var state = load();
  function save() { write(STORE, state); }

  function usable(s) { return s.on && (byId[s.id].free || s.key.trim() || serverKeys[s.id]); }

  /* ---- add chosen sources to deck requests ------------------------------ */
  var origFetch = window.fetch;
  window.fetch = function (input, init) {
    try {
      var url = typeof input === "string" ? input : (input && input.url) || "";
      if (/\/api\/generate$/.test(url) && init && typeof init.body === "string") {
        var body = JSON.parse(init.body);
        body.image_sources = state.filter(usable).map(function (s) { return { id: s.id, key: s.key.trim() || null }; });
        init = Object.assign({}, init, { body: JSON.stringify(body) });
      }
    } catch (e) { /* leave the request as it was */ }
    return origFetch.call(this, input, init);
  };

  /* ---- styles ----------------------------------------------------------- */
  var css = document.createElement("style");
  css.textContent = [
    '.settings-drawer label.field:has(input[data-testid="input-pexelskey"]){display:none}',
    ".sd-sources{display:grid;gap:8px;margin-bottom:var(--space-5,1.25rem)}",
    ".sd-help{color:var(--color-muted);font-size:var(--text-xs);line-height:1.5;margin:0 0 4px}",
    ".sd-row{display:grid;grid-template-columns:auto 1fr;gap:6px 12px;align-items:center;padding:10px 12px;background:var(--color-surface-2);border:1px solid var(--color-border);border-radius:var(--radius-md,10px)}",
    ".sd-row.off{opacity:.62}",
    ".sd-move{display:flex;flex-direction:column;gap:2px;grid-row:span 2}",
    ".sd-move button{width:26px;height:20px;line-height:1;border:1px solid var(--color-border);background:var(--color-surface);color:var(--color-muted);border-radius:5px;cursor:pointer;font-size:11px}",
    ".sd-move button:disabled{opacity:.3;cursor:default}",
    ".sd-head{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap}",
    ".sd-head label{display:flex;align-items:center;gap:8px;cursor:pointer;font-weight:650}",
    ".sd-head small{color:var(--color-faint);font-size:var(--text-xs)}",
    ".sd-key{display:flex;gap:6px;align-items:center;flex-wrap:wrap}",
    ".sd-key input{flex:1 1 180px;min-height:36px;padding:0 10px;font:inherit;font-size:var(--text-sm);color:var(--color-text);background:var(--color-surface);border:1px solid var(--color-border);border-radius:8px}",
    ".sd-key button,.sd-forget{min-height:36px;padding:0 12px;font:inherit;font-size:var(--text-xs);font-weight:650;color:var(--color-primary);background:var(--color-surface);border:1px solid var(--color-border);border-radius:8px;cursor:pointer}",
    ".sd-key a{font-size:var(--text-xs);color:var(--color-primary);white-space:nowrap}",
    ".sd-status{grid-column:2;font-size:var(--text-xs);color:var(--color-faint)}",
    ".sd-status:empty{display:none}",
    ".sd-move{grid-row:span 3}",
    ".sd-status.ok{color:var(--color-success)}.sd-status.err{color:var(--color-error)}",
    ".sd-foot{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}",
    ".sd-forget{color:var(--color-muted)}",
    ".sd-rec{display:inline-block;margin-left:6px;padding:1px 8px;border-radius:999px;font-size:11px;font-weight:700;letter-spacing:.01em;color:var(--color-primary);background:var(--color-primary-soft);border:1px solid var(--color-primary);vertical-align:middle;white-space:nowrap}",
    ".provider-option .sd-rec{margin:4px 0 0;justify-self:start}"
  ].join("\n");
  document.head.appendChild(css);

  /* ---- panel ------------------------------------------------------------ */
  function el(tag, attrs, kids) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === "text") n.textContent = attrs[k];
      else if (k.slice(0, 2) === "on") n.addEventListener(k.slice(2), attrs[k]);
      else n.setAttribute(k, attrs[k]);
    });
    (kids || []).forEach(function (c) { if (c) n.appendChild(c); });
    return n;
  }

  var panel = el("div", { class: "sd-sources", "data-testid": "image-sources" });

  function render() {
    panel.textContent = "";
    panel.appendChild(el("p", { class: "sd-help", text:
      "Tried top to bottom; the first source that finds a picture is used. " +
      "Recommended: a free Pixabay key, with Openverse and Wikimedia (no key) as backups. " +
      "Keys are saved in this browser only and sent with your deck requests." }));
    state.forEach(function (s, i) {
      var c = byId[s.id];
      var status = el("small", { class: "sd-status", "data-testid": "status-" + s.id });
      if (!c.free && !s.key && serverKeys[s.id]) status.textContent = "Key set on the server";
      var toggle = el("input", { type: "checkbox", "data-testid": "toggle-" + s.id, onchange: function (e) {
        s.on = e.target.checked; save(); row.className = "sd-row" + (usable(s) ? "" : " off");
      } });
      toggle.checked = s.on;
      var keyBox = null;
      if (!c.free) {
        var input = el("input", { type: "password", placeholder: "Paste API key", autocomplete: "off",
          spellcheck: "false", "data-testid": "key-" + s.id, oninput: function (e) {
            var had = !!s.key; s.key = e.target.value;
            if (!had && s.key.trim()) { s.on = true; toggle.checked = true; }
            save(); row.className = "sd-row" + (usable(s) ? "" : " off");
            status.textContent = ""; status.className = "sd-status";
          } });
        input.value = s.key;
        var test = el("button", { type: "button", text: "Test", onclick: function () {
          status.className = "sd-status"; status.textContent = "Testing…";
          origFetch(API + "/api/image-test", { method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ provider: s.id, key: s.key.trim() || null }) })
            .then(function (r) { return r.json(); })
            .then(function (r) {
              status.className = "sd-status " + (r.ok ? "ok" : "err");
              status.textContent = r.ok ? "✓ Key works (" + r.results + " results for “umbrella”)" : "✗ " + (r.error || "failed");
            })
            .catch(function () { status.className = "sd-status err"; status.textContent = "✗ Could not reach the deck server"; });
        } });
        keyBox = el("div", { class: "sd-key" }, [input, test,
          el("a", { href: c.url, target: "_blank", rel: "noopener", text: "Get key ↗" })]);
      }
      var up = el("button", { type: "button", title: "Move up", "aria-label": "Move " + c.name + " up", text: "▲",
        onclick: function () { move(i, -1); } });
      var down = el("button", { type: "button", title: "Move down", "aria-label": "Move " + c.name + " down", text: "▼",
        onclick: function () { move(i, 1); } });
      if (i === 0) up.disabled = true;
      if (i === state.length - 1) down.disabled = true;
      var row = el("div", { class: "sd-row" + (usable(s) ? "" : " off"), "data-testid": "source-" + s.id }, [
        el("div", { class: "sd-move" }, [up, down]),
        el("div", { class: "sd-head" }, [
          el("label", {}, [toggle, el("span", { text: c.name }),
            c.recommended ? el("span", { class: "sd-rec", text: "Recommended" }) : null]),
          el("small", { text: c.kind + " · " + c.note })
        ]),
        keyBox,
        status
      ]);
      panel.appendChild(row);
    });
    panel.appendChild(el("div", { class: "sd-foot" }, [
      el("span", { class: "sd-help", text: state.filter(usable).length ? "" : "No source is on, so cards get no picture." }),
      el("button", { type: "button", class: "sd-forget", text: "Forget saved keys", onclick: function () {
        state.forEach(function (s) { s.key = ""; }); save();
        try { localStorage.removeItem(GKEY); } catch (e) {}
        render();
      } })
    ]));
  }

  function move(i, d) {
    var j = i + d;
    if (j < 0 || j >= state.length) return;
    var t = state[i]; state[i] = state[j]; state[j] = t;
    save(); render();
  }

  function setReactValue(input, value) {
    var setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
    setter.call(input, value);
    input.dispatchEvent(new Event("input", { bubbles: true }));
  }

  function ensure() {
    // picture sources panel, right after the (now hidden) old key field
    var old = document.querySelector('input[data-testid="input-pexelskey"]');
    var field = old && old.closest("label");
    if (field && panel.previousElementSibling !== field) {
      field.parentNode.insertBefore(panel, field.nextSibling);
    }
    // "Recommended" on the Microsoft neural audio option
    var edge = document.querySelector('[data-testid="radio-provider-edge"]');
    if (edge && !edge.querySelector(".sd-rec")) {
      var rec = document.createElement("span");
      rec.className = "sd-rec"; rec.textContent = "Recommended";
      edge.appendChild(rec);
    }
    // remember the Google Cloud TTS key
    var g = document.querySelector('input[data-testid="input-googlekey"]');
    if (g && !g.dataset.sdHooked) {
      g.dataset.sdHooked = "1";
      g.addEventListener("input", function () { write(GKEY, g.value); });
      var stored = read(GKEY, "");
      if (stored && !g.value) {
        setReactValue(g, stored);
        setTimeout(function () { g.dispatchEvent(new FocusEvent("focusout", { bubbles: true })); }, 0);
      }
    }
  }

  render();
  var queued = false;
  new MutationObserver(function () {
    if (queued) return;
    queued = true;
    requestAnimationFrame(function () { queued = false; ensure(); });
  }).observe(document.documentElement, { childList: true, subtree: true });

  origFetch(API + "/api/image-providers").then(function (r) { return r.json(); }).then(function (r) {
    (r.providers || []).forEach(function (p) { serverKeys[p.id] = p.server_key; });
    state.forEach(function (s) { if (serverKeys[s.id] && !s.key && read(STORE, null) === null) s.on = true; });
    render();
  }).catch(function () {});
})();
