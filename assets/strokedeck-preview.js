/* StrokeDeck front-page card preview.
 *
 * Replaces the static 永 "writing sample" with an interactive reviewer showing
 * the real cards a deck contains: the same templates and CSS as the
 * "Stroke-Order Cards (animated, two-way)" note type, stroke SVGs made by the
 * backend's own generator (strokedeck-preview-data.js) and Microsoft voice
 * clips. Plays itself until the visitor touches it.
 */
(function () {
  "use strict";
  var DATA = window.SD_DEMO || [];
  if (!DATA.length) return;
  var REDUCED = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* the deck's new-card queue: both card types, shuffled */
  var QUEUE = [[0, 0], [1, 1], [2, 0], [3, 1], [0, 1], [3, 0], [1, 0], [2, 1]];
  var TYPES = ["Picture → Word", "Characters → Everything"];

  var css = document.createElement("style");
  css.textContent = [
    ".stroke-study{display:none!important}",
    ".sdp{justify-self:end;width:min(100%,440px);display:grid;gap:10px;font-family:var(--font-body)}",
    "@media (width<=850px){.sdp{justify-self:start;width:min(100%,460px)}}",
    "@media (width<=620px){.sdp{width:100%}}",
    ".sdp-top{display:flex;justify-content:space-between;align-items:center;gap:10px;color:var(--color-muted);font-size:var(--text-xs)}",
    ".sdp-live{display:flex;align-items:center;gap:8px}",
    ".sdp-live i{width:7px;height:7px;border-radius:50%;background:var(--color-primary);animation:1.6s ease-in-out infinite pulse}",
    ".sdp-live.paused i{animation:none;background:var(--color-faint)}",
    ".sdp-type{display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:999px;background:var(--color-primary-soft);color:var(--color-ink);font-weight:650;border:0;cursor:pointer;font:inherit;font-size:var(--text-xs)}",
    ".sdp-type:hover{filter:brightness(.97)}",
    ".sdp-win{background:var(--color-surface);border:1px solid var(--color-border);border-radius:14px;box-shadow:var(--shadow-md);overflow:hidden;display:grid;grid-template-rows:auto 1fr auto}",
    ".sdp-bar{display:flex;justify-content:space-between;align-items:center;padding:8px 14px;font-size:12px;color:var(--color-muted);border-bottom:1px solid var(--color-divider);background:var(--color-offset)}",
    ".sdp-dots{display:flex;gap:5px}.sdp-dots i{width:9px;height:9px;border-radius:50%;background:var(--color-border)}",
    ".sdp-count b{color:#1769e0;font-weight:700}",
    ".sdp-scroll{height:370px;overflow:auto;background:#fff;scroll-behavior:smooth;outline:none}",
    ".sdp-card{font-family:arial;font-size:20px;text-align:center;color:#000;background:#fff;padding:14px 16px 24px}",
    ".sdp-card .pic{text-align:center;margin:8px 0}",
    ".sdp-card img{max-width:min(92%,440px);width:auto;height:auto;max-height:150px;border-radius:18px;box-shadow:0 3px 14px rgba(0,0,0,.18);object-fit:contain}",
    ".sdp-card .jyut{color:#1769e0;font-size:22px;margin-top:6px}",
    ".sdp-card .meaning{color:#222;font-size:20px;margin:4px 0 8px}",
    ".sdp-card hr{border:0;border-top:1px solid #ccc;margin:14px 0}",
    ".sdp-card .sdp-answer{animation:sdp-in .45s cubic-bezier(.16,1,.3,1)}",
    "@keyframes sdp-in{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}",
    ".sdp-anim svg{cursor:pointer}",
    ".sdp-anim.playing [class^='hz_']{fill:lightgray}",
    ".sdp-anim.playing [id^='grid_']{stroke:lightgray}",
    ".sdp-answer .sdp-anim.playing [id^='pron_'],.sdp-anim:hover [id^='pron_']{fill:black}",
    /* the note type's own controls */
    ".sdp-card .switch{position:relative;display:inline-block;width:40px;height:22.7px;vertical-align:middle}",
    ".sdp-card .switch input{opacity:0;width:0;height:0}",
    ".sdp-card .slider{position:absolute;cursor:pointer;inset:0;background:#ccc;transition:.1s;border-radius:22.7px}",
    ".sdp-card .slider:before{position:absolute;content:'';height:17.3px;width:17.3px;left:2.7px;bottom:2.7px;background:#fff;transition:.1s;border-radius:50%}",
    ".sdp-card input:checked+.slider{background:#2196F3}",
    ".sdp-card input:checked+.slider:before{transform:translateX(17.3px)}",
    ".sdp-card .pm{overflow:hidden;float:right;word-spacing:-5px}",
    ".sdp-card .pm button{background:#2196F3;border:none;outline:none;color:#fff;font-weight:bold;height:28px;width:28px;cursor:pointer;font-size:16px}",
    ".sdp-card .pm button:active,.sdp-card .copy:active{transform:scale(.9)}",
    ".sdp-card .copy{float:left;background:#2196F3;border:none;color:#fff;height:28px;width:40px;font-weight:bold;border-radius:0 15%;cursor:pointer;font-size:13px}",
    ".sdp-card .ctrl{margin-top:6px;min-height:30px}",
    ".sdp-play{display:inline-grid;place-items:center;width:30px;height:30px;margin:0 6px;border-radius:50%;border:0;background:#eee;color:#1769e0;cursor:pointer;vertical-align:middle;box-shadow:inset 0 0 0 1px #d8d8d8}",
    ".sdp-play svg{width:12px;height:12px;margin-left:2px}",
    ".sdp-play.on{background:#d7eaf7}",
    ".sdp-play[disabled]{opacity:.35;cursor:default}",
    ".sdp-actions{display:flex;justify-content:center;gap:8px;padding:10px 12px 12px;border-top:1px solid var(--color-divider);background:var(--color-offset);min-height:64px;align-items:end}",
    ".sdp-actions button{min-width:72px;padding:6px 10px;border-radius:8px;border:1px solid var(--color-border);background:var(--color-surface-2);font:inherit;font-size:var(--text-sm);font-weight:650;cursor:pointer;color:var(--color-text);display:grid;gap:1px;transition:transform .12s,box-shadow .12s}",
    ".sdp-actions button small{font-size:11px;font-weight:500;color:var(--color-faint)}",
    ".sdp-actions button:hover{box-shadow:var(--shadow-sm);transform:translateY(-1px)}",
    ".sdp-actions .show{min-width:160px;align-self:center}",
    ".sdp-actions .again{color:#c0392b}.sdp-actions .good{color:#1e8449}.sdp-actions .easy{color:#1769e0}",
    "[data-theme=dark] .sdp-actions .again{color:#f08a7e}[data-theme=dark] .sdp-actions .good{color:#6fd39a}[data-theme=dark] .sdp-actions .easy{color:#7fbdf0}",
    "[data-theme=dark] .sdp-count b{color:#7fbdf0}",
    ".sdp-actions .press{transform:scale(.94);box-shadow:0 0 0 3px var(--color-primary-soft)}",
    ".sdp-foot{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}",
    ".sdp-words{display:flex;gap:6px}",
    ".sdp-words button{font-family:var(--font-hanzi);font-size:15px;padding:3px 9px;border-radius:999px;border:1px solid var(--color-border);background:var(--color-surface-2);color:var(--color-text);cursor:pointer}",
    ".sdp-words button.on{border-color:var(--color-primary);color:var(--color-primary);background:var(--color-primary-soft)}",
    ".sdp-auto{border:0;background:none;color:var(--color-primary);font:inherit;font-size:var(--text-xs);font-weight:650;cursor:pointer;padding:4px}",
    ".sdp-note{color:var(--color-faint);font-size:11px;line-height:1.45}"
  ].join("\n");
  document.head.appendChild(css);

  var PLAY_ICON = '<svg viewBox="0 0 10 12"><path d="M0 0l10 6-10 6z" fill="currentColor"/></svg>';

  function animBlock(c, audio) {
    return '<div class="sdp-anim">' + c.svg + "</div>" +
      '<div class="ctrl"><button class="copy" type="button" title="Copy">複製</button>' +
      '<label class="switch" title="Normal / slow stroke speed"><input type="checkbox" checked><span class="slider"></span></label>' +
      (audio ? playBtn(c) : "") +
      '<div class="pm"><button type="button" data-pm="-" style="border-radius:48% 0 0 48%">−</button>' +
      '<button type="button" data-pm="+" style="border-radius:0 48% 48% 0">+</button></div></div>';
  }
  function playBtn(c) { return '<button class="sdp-play" type="button" aria-label="Play ' + c.word + '" data-audio="' + c.audio + '">' + PLAY_ICON + "</button>"; }
  function pic(c) { return '<div class="pic"><img src="' + c.image + '" alt=""><br>' + c.meaning + "</div>"; }
  function reading(c) { return '<div class="jyut">[' + c.jyutping + ']</div><div class="meaning">' + c.meaning + "</div>"; }

  function front(c, t) { return t === 0 ? pic(c) : animBlock(c, false); }
  function back(c, t) {
    return t === 0 ? animBlock(c, true) + "<br>" + reading(c)
                   : reading(c) + pic(c) + "<div>" + playBtn(c) + "</div>";
  }

  /* ---- DOM ---------------------------------------------------------- */
  var root = document.createElement("section");
  root.className = "sdp";
  root.setAttribute("aria-label", "Preview of the cards StrokeDeck makes");
  root.innerHTML =
    '<div class="sdp-top"><span class="sdp-live"><i></i><span>Card preview</span></span>' +
    '<button class="sdp-type" type="button" title="Switch card type">Picture → Word ⇄</button></div>' +
    '<div class="sdp-win" tabindex="0">' +
      '<div class="sdp-bar"><span class="sdp-dots"><i></i><i></i><i></i></span><span>廣東話 · Anki</span>' +
      '<span class="sdp-count">New <b>8</b></span></div>' +
      '<div class="sdp-scroll"><div class="sdp-card"></div></div>' +
      '<div class="sdp-actions"></div>' +
    "</div>" +
    '<div class="sdp-foot"><div class="sdp-words"></div><button class="sdp-auto" type="button"></button></div>' +
    '<div class="sdp-note">Real card layout, stroke data and Microsoft voice from a generated deck. Pictures come from the sources you pick.</div>';

  var $ = function (s) { return root.querySelector(s); };
  var cardEl = $(".sdp-card"), scrollEl = $(".sdp-scroll"), actions = $(".sdp-actions");
  var typeBtn = $(".sdp-type"), live = $(".sdp-live"), autoBtn = $(".sdp-auto"), countEl = $(".sdp-count b");
  var words = $(".sdp-words");
  DATA.forEach(function (c, i) {
    var b = document.createElement("button");
    b.type = "button"; b.textContent = c.word; b.title = c.meaning;
    b.addEventListener("click", function () { user(); show(i, cur.t, false); });
    words.appendChild(b);
  });

  var cur = { q: 0, w: 0, t: 0, answer: false };
  var size = 120, slow = false, timer = null, auto = !REDUCED, audio = null;

  function prepAnim() {
    root.querySelectorAll(".sdp-anim svg").forEach(function (svg) { svg.setAttribute("height", size); });
    root.querySelectorAll(".sdp-anim animate").forEach(function (a) {
      if (!a.dataset.dur) a.dataset.dur = parseFloat(a.getAttribute("dur"));
      a.setAttribute("dur", (a.dataset.dur * (slow ? 2 : 1)).toFixed(1) + "s");
      a.setAttribute("begin", "indefinite");
      a.removeAttribute("end");
    });
  }
  function play(anim) {
    if (REDUCED || !anim) return;
    anim.classList.add("playing");
    anim.querySelectorAll("animate").forEach(function (a) { try { a.beginElement(); } catch (e) {} });
  }
  function playAll() { root.querySelectorAll(".sdp-anim").forEach(play); }
  function strokeTime() {
    var m = 0;
    root.querySelectorAll(".sdp-anim animate").forEach(function (a) { m = Math.max(m, parseFloat(a.getAttribute("dur"))); });
    return m * 1000;
  }

  function renderActions() {
    if (!cur.answer) {
      actions.innerHTML = '<button class="show" type="button">Show answer</button>';
    } else {
      actions.innerHTML = [["again", "Again", "<1m"], ["hard", "Hard", "<6m"], ["good", "Good", "<10m"], ["easy", "Easy", "4d"]]
        .map(function (b) { return '<button class="' + b[0] + '" type="button"><small>' + b[2] + "</small>" + b[1] + "</button>"; }).join("");
    }
  }

  function show(w, t, answer) {
    cur.w = w; cur.t = t; cur.answer = !!answer;
    var c = DATA[w];
    cardEl.innerHTML = front(c, t) + (answer ? '<div class="sdp-answer"><hr id="answer">' + back(c, t) + "</div>" : "");
    prepAnim();
    typeBtn.textContent = TYPES[t] + " ⇄";
    words.querySelectorAll("button").forEach(function (b, i) { b.className = i === w ? "on" : ""; });
    renderActions();
    if (answer) {
      requestAnimationFrame(function () {
        var hr = cardEl.querySelector("#answer");
        if (hr && t === 0) scrollEl.scrollTop = hr.offsetTop - 10;
        else scrollEl.scrollTop = 0;
        playAll();
      });
    } else {
      scrollEl.scrollTop = 0;
      if (t === 1) play(cardEl.querySelector(".sdp-anim"));
    }
  }

  function next() {
    cur.q = (cur.q + 1) % QUEUE.length;
    countEl.textContent = QUEUE.length - cur.q;
    show(QUEUE[cur.q][0], QUEUE[cur.q][1], false);
  }

  /* ---- autoplay ----------------------------------------------------- */
  var visible = true;
  function schedule() {
    clearTimeout(timer);
    if (!auto || !visible || document.hidden) return;
    if (!cur.answer) {
      timer = setTimeout(function () { show(cur.w, cur.t, true); schedule(); }, cur.t === 1 ? Math.min(strokeTime() + 900, 6000) : 2600);
    } else {
      timer = setTimeout(function () {
        var g = actions.querySelector(".good");
        if (g) g.classList.add("press");
        timer = setTimeout(function () { next(); schedule(); }, 380);
      }, Math.min(Math.max(strokeTime() + 1400, 3800), 7500));
    }
  }
  function setAuto(on) {
    auto = on;
    live.classList.toggle("paused", !on);
    live.lastChild.textContent = on ? "Card preview · playing" : "Card preview";
    autoBtn.textContent = on ? "❚❚ Pause" : "▶ Autoplay";
    schedule();
  }
  function user() { if (auto) setAuto(false); }

  /* ---- interaction -------------------------------------------------- */
  root.addEventListener("click", function (e) {
    var t = e.target.closest("button") || e.target.closest("input") || e.target.closest(".sdp-anim svg");
    if (!t) return;
    if (t.classList.contains("sdp-auto")) { setAuto(!auto); return; }
    user();
    if (t.classList.contains("show")) { show(cur.w, cur.t, true); return; }
    if (t.closest(".sdp-actions") && t.tagName === "BUTTON") { next(); return; }
    if (t === typeBtn) { show(cur.w, 1 - cur.t, cur.answer); return; }
    if (t.dataset.pm) {
      size = Math.round(size * (t.dataset.pm === "+" ? 1.1 : 1 / 1.1));
      root.querySelectorAll(".sdp-anim svg").forEach(function (s) { s.setAttribute("height", size); });
      return;
    }
    if (t.classList.contains("copy")) {
      try { navigator.clipboard.writeText(DATA[cur.w].word); } catch (err) {}
      t.textContent = "✓"; setTimeout(function () { t.textContent = "複製"; }, 900);
      return;
    }
    if (t.classList.contains("sdp-play")) { sound(t); return; }
    if (t.tagName === "INPUT" && t.closest(".switch")) {
      slow = !t.checked;
      root.querySelectorAll(".switch input").forEach(function (i) { i.checked = !slow; });
      prepAnim(); playAll();
      return;
    }
    if (t.closest(".sdp-anim")) { play(t.closest(".sdp-anim")); }
  });
  root.addEventListener("mouseover", function (e) {
    var a = e.target.closest && e.target.closest(".sdp-anim");
    if (a && !a.classList.contains("playing")) play(a);
  });
  $(".sdp-win").addEventListener("keydown", function (e) {
    if (e.key === " " || e.key === "Enter") {
      e.preventDefault(); user();
      if (!cur.answer) show(cur.w, cur.t, true); else next();
    } else if (/^[1-4]$/.test(e.key) && cur.answer) { user(); next(); }
  });

  function sound(btn) {
    if (audio) { audio.pause(); root.querySelectorAll(".sdp-play.on").forEach(function (b) { b.classList.remove("on"); }); }
    audio = new Audio(btn.dataset.audio);
    btn.classList.add("on");
    audio.onended = function () { btn.classList.remove("on"); };
    audio.onerror = function () { btn.classList.remove("on"); btn.disabled = true; btn.title = "Clip not available"; };
    audio.play().catch(function () { btn.classList.remove("on"); });
  }

  if ("IntersectionObserver" in window) {
    new IntersectionObserver(function (es) { visible = es[0].isIntersecting; schedule(); }, { threshold: .3 }).observe(root);
  }
  document.addEventListener("visibilitychange", schedule);

  /* ---- mount next to the hidden 永 sample ---------------------------- */
  function mount() {
    var old = document.querySelector(".stroke-study");
    if (old && root.previousElementSibling !== old) old.parentNode.insertBefore(root, old.nextSibling);
  }
  show(QUEUE[0][0], QUEUE[0][1], false);
  setAuto(auto);
  mount();
  new MutationObserver(mount).observe(document.documentElement, { childList: true, subtree: true });
})();
