// Settings kept on this device: timer beep, how long it beeps, colour scheme. Loaded in <head> so the colour is right before the page paints.
(function () {
  var KEY = 'spotter:settings';
  var THEMES = [['lime', 'Lime green', '#7ee081'], ['pink', 'Hot pink', '#e22ce8'], ['blue', 'Light blue', '#7cc8ff'], ['forest', 'Forest green', '#16662c'],
                ['orange', 'Sunset orange', '#c74200'], ['crimson', 'Crimson red', '#b30e02'], ['purple', 'Neon purple', '#931cba']];
  var SOUNDS = [['beep', 'Beep'], ['buzz', 'Buzzer'], ['bell', 'Bell ding'], ['chime', 'Two-tone chime'], ['tick', 'Wood tick']];
  var DEFAULTS = { beep: true, alarm: 5, theme: 'lime', sound: 'beep', volume: 70, loud: true, pace: { every: 3, stop: 'count', sound: 'tick' } };   // alarm: seconds of beeping when a timer ends, 0 = until stopped

  function read() {
    var s = {}, k;
    try { s = JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { s = {}; }
    for (k in DEFAULTS) if (!(k in s)) s[k] = DEFAULTS[k];
    s.alarm = Math.max(0, Math.min(10, Math.round(+s.alarm) || 0));
    if (!THEMES.some(function (t) { return t[0] === s.theme; })) s.theme = 'lime';
    if (!isSound(s.sound)) s.sound = 'beep';
    s.volume = Math.max(0, Math.min(100, Math.round(+s.volume)));
    if (isNaN(s.volume)) s.volume = 70;
    return s;
  }
  function isSound(k) { return SOUNDS.some(function (t) { return t[0] === k; }); }
  function write(s) { try { localStorage.setItem(KEY, JSON.stringify(s)); } catch (e) {} }
  function mix(hex, base, part) {   // part of hex blended into base
    var out = '#', i, a, b;
    for (i = 1; i < 7; i += 2) { a = parseInt(hex.substr(i, 2), 16); b = parseInt(base.substr(i, 2), 16); out += ('0' + Math.round(a * part + b * (1 - part)).toString(16)).slice(-2); }
    return out;
  }
  function lum(hex) {
    var v = [1, 3, 5].map(function (i) { var c = parseInt(hex.substr(i, 2), 16) / 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); });
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
  }
  function contrast(a, b) { var x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); }
  function paint() {
    // --acc is the chosen colour exactly (buttons, bars, filled shapes). --acc-t is the same hue lightened only as far as needed
    // to stay readable as small text and thin lines on the dark background.
    var s = read(), acc = THEMES.filter(function (t) { return t[0] === s.theme; })[0][2], st = document.documentElement.style, text = acc, p = 1;
    while (contrast(text, '#1b2028') < 4.5 && p > 0) { p -= 0.05; text = mix(acc, '#ffffff', p); }
    st.setProperty('--acc', acc); st.setProperty('--acc-t', text); st.setProperty('--acc-d', mix(text, '#12151a', 0.2)); st.setProperty('--hero', mix(text, '#1b2028', 0.1));
    st.setProperty('--ink', contrast(acc, '#ffffff') > contrast(acc, '#0c1410') ? '#ffffff' : '#0c1410');
  }
  paint();

  // ---------- sound ----------
  var ctx = null, alarmTimer = null;
  // iPhones treat web-page sound as "ambient": silenced by the ring/silent switch. Asking for a "playback" session makes it sound
  // on silent too, like a timer app, at the cost of pausing music from other apps. Other browsers have no audioSession and ignore this.
  function session() { try { if (navigator.audioSession) navigator.audioSession.type = read().loud ? 'playback' : 'auto'; } catch (e) {} }
  // iPhones stop a page's sound engine when the phone locks, a call comes in or another app takes over, and sometimes leave it looking
  // alive but silent. So every tap checks it: wake it if it is paused, and build a new one if its clock has stopped moving.
  var seenAt = 0, seenClock = -1, stale = false;   // stale: the page has been in the background since the engine was made
  function make() {
    try { if (ctx && ctx.close) ctx.close(); } catch (e) {}
    ctx = new (window.AudioContext || window.webkitAudioContext)();
    seenAt = 0; seenClock = -1; stale = false;
    var b = ctx.createBufferSource(); b.buffer = ctx.createBuffer(1, 1, 22050); b.connect(ctx.destination); b.start(0);   // a silent blip: iOS only lets sound start from a tap
  }
  function unlock() {
    session();
    try {
      var now = Date.now();
      if (!ctx || ctx.state === 'closed' || stale) make();
      else if (ctx.state === 'running' && seenAt && now - seenAt > 1500 && ctx.currentTime === seenClock) make();   // running, but its clock is frozen
      if (ctx.state !== 'running') ctx.resume();
      seenAt = now; seenClock = ctx.currentTime;
    } catch (e) {}
  }
  ['touchend', 'click', 'keydown'].forEach(function (ev) { document.addEventListener(ev, unlock, true); });
  // After the phone locks or another app is used, an iPhone can hand back a sound engine that says it is running but makes no sound.
  // So one that has been in the background is not trusted: the next tap builds a fresh one.
  document.addEventListener('visibilitychange', function () { if (document.visibilityState !== 'visible') stale = true; });
  window.addEventListener('pageshow', function (e) { if (e.persisted) stale = true; });
  function note(type, freq, t, peak, len, out) {
    var o = ctx.createOscillator(), g = ctx.createGain();
    o.type = type; o.frequency.value = freq; o.connect(g); g.connect(out);
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(peak, t + 0.01); g.gain.exponentialRampToValueAtTime(0.0001, t + len);
    o.start(t); o.stop(t + len + 0.02);
  }
  function horn(t, out) {   // end-of-game buzzer, kept to the level of the other sounds: two rough tones a little apart, softened, held, then cut off
    var g = ctx.createGain(), lp = ctx.createBiquadFilter(), len = 0.55;
    lp.type = 'lowpass'; lp.frequency.value = 2400; lp.connect(g); g.connect(out);
    g.gain.setValueAtTime(0.0001, t); g.gain.linearRampToValueAtTime(0.11, t + 0.02); g.gain.setValueAtTime(0.11, t + len - 0.06); g.gain.linearRampToValueAtTime(0.0001, t + len);
    [392, 397].forEach(function (hz) {
      var o = ctx.createOscillator(); o.type = 'sawtooth'; o.frequency.value = hz; o.connect(lp); o.start(t); o.stop(t + len + 0.02);
    });
  }
  var GAP = { beep: 0.28, buzz: 0.42, bell: 0.55, chime: 0.7, tick: 0.16 };
  function play(kind, times, volume) {   // the sound itself, whatever the beep switch says
    if (!ctx) return;
    if (ctx.state !== 'running') { try { ctx.resume(); } catch (e) {} }
    var s = read(), master = ctx.createGain(), v = (volume === undefined ? s.volume : volume) / 100, i, t;
    kind = isSound(kind) ? kind : s.sound;
    master.gain.value = v * v; master.connect(ctx.destination);   // squared so the slider feels even
    for (i = 0; i < (times || 1); i++) {
      t = ctx.currentTime + 0.01 + i * GAP[kind];
      if (kind === 'buzz') { if (!i) horn(t, master); }   // one long blast, however many were asked for
      else if (kind === 'bell') { note('sine', 880, t, 0.6, 1.3, master); note('sine', 2429, t, 0.22, 0.8, master); note('sine', 4750, t, 0.09, 0.4, master); }
      else if (kind === 'chime') { note('sine', 660, t, 0.6, 0.45, master); note('sine', 880, t + 0.22, 0.6, 0.6, master); }
      else if (kind === 'tick') { note('triangle', 1250, t, 0.9, 0.05, master); note('sine', 620, t, 0.5, 0.04, master); }
      else note('sine', 880, t, 0.7, 0.22, master);
    }
  }
  function beep(times, force) {
    if (navigator.vibrate) navigator.vibrate(times > 1 ? [200, 100, 200] : 150);
    if (!read().beep && !force) return;
    play(null, times);
  }
  function stopAlarm() { clearInterval(alarmTimer); alarmTimer = null; }
  function alarm(cap, force) {   // a double beep each second, for as long as the setting says (cap: at most this many seconds)
    stopAlarm();
    var secs = read().alarm, n = 1;
    if (cap && (!secs || secs > cap)) secs = cap;
    beep(2, force);
    if (secs === 1) return;
    alarmTimer = setInterval(function () { if (secs && n >= secs) return stopAlarm(); n++; beep(2, force); }, 1000);
  }
  function sample() { unlock(); alarm(3, true); }   // in Settings: the sound as it will be when a timer ends, for up to 3 seconds

  // ---------- the settings window ----------
  var box = null;
  function options() { return SOUNDS.map(function (t) { return '<option value="' + t[0] + '">' + t[1] + '</option>'; }).join(''); }
  function build() {
    box = document.createElement('div');
    box.id = 'settings'; box.hidden = true;
    box.innerHTML = '<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="set-h"><h2 id="set-h">Settings</h2>' +
      '<p class="muted small">Saved on this phone or computer as you change them.</p>' +
      '<h3>Timer sound</h3>' +
      '<label class="check"><input type="checkbox" id="set-beep"> <span>Beep when a timer ends</span></label>' +
      '<label for="set-alarm">Keep beeping for</label><select id="set-alarm"><option value="1">1 second</option><option value="5">5 seconds</option>' +
      '<option value="x">Another length (up to 10 seconds)</option><option value="0">Until I press Stop</option></select>' +
      '<label id="set-xwrap" hidden>Seconds (1 to 10)<input type="number" id="set-x" min="1" max="10" step="1" inputmode="numeric"></label>' +
      '<label for="set-sound">Sound</label><select id="set-sound"></select>' +
      '<label for="set-vol">Volume <span id="set-volv"></span></label><input type="range" id="set-vol" min="0" max="100" step="5">' +
      '<button type="button" class="btn ghost sm" id="set-test">Play it as a timer ending</button>' +
      '<label class="check"><input type="checkbox" id="set-loud"> <span>Sound even when an iPhone is on silent<br><small class="muted">Music playing from another app will pause when Spotter makes a sound. Untick to keep your music going: the timer will then only be heard with the ring switch on.</small></span></label>' +
      '<p class="muted small">This volume is on top of the phone\'s own volume buttons.</p>' +
      '<h3>Colour</h3><div class="swatches" id="set-themes"></div>' +
      '<button type="button" class="btn" id="set-done">Done</button></div>';
    document.body.appendChild(box);
    var s = read(), beepBox = box.querySelector('#set-beep'), sel = box.querySelector('#set-alarm'), x = box.querySelector('#set-x'), xwrap = box.querySelector('#set-xwrap'), themes = box.querySelector('#set-themes'), snd = box.querySelector('#set-sound'), vol = box.querySelector('#set-vol'), loud = box.querySelector('#set-loud');
    snd.innerHTML = options();
    THEMES.forEach(function (t) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'swatch'; b.dataset.theme = t[0]; b.innerHTML = '<i style="background:' + t[2] + '"></i>'; b.title = t[1]; b.setAttribute('aria-label', t[1]);
      b.addEventListener('click', function () { var s = read(); s.theme = t[0]; write(s); paint(); show(); });
      themes.appendChild(b);
    });
    function show() {
      var s = read(), custom = s.alarm !== 0 && s.alarm !== 1 && s.alarm !== 5;
      beepBox.checked = s.beep;
      if (sel.value !== 'x' || !custom) sel.value = custom ? 'x' : String(s.alarm);
      xwrap.hidden = sel.value !== 'x';
      if (document.activeElement !== x) x.value = custom ? s.alarm : 3;
      sel.disabled = x.disabled = snd.disabled = vol.disabled = !s.beep;
      loud.checked = !!s.loud; loud.disabled = !s.beep;
      snd.value = s.sound; vol.value = s.volume; box.querySelector('#set-volv').textContent = s.volume + '%';
      themes.querySelectorAll('.swatch').forEach(function (b) { b.classList.toggle('on', b.dataset.theme === s.theme); b.setAttribute('aria-pressed', b.dataset.theme === s.theme); });
    }
    box.show = show;
    beepBox.addEventListener('change', function () { var s = read(); s.beep = beepBox.checked; write(s); unlock(); show(); });
    sel.addEventListener('change', function () {
      var s = read();
      if (sel.value === 'x') { xwrap.hidden = false; s.alarm = Math.max(1, Math.min(10, Math.round(+x.value) || 3)); x.value = s.alarm; }
      else s.alarm = +sel.value;
      write(s); show();
    });
    x.addEventListener('input', function () { var v = Math.round(+x.value); if (v >= 1 && v <= 10) { var s = read(); s.alarm = v; write(s); } });
    x.addEventListener('change', function () { var s = read(); s.alarm = Math.max(1, Math.min(10, Math.round(+x.value) || 3)); write(s); x.value = s.alarm; });
    loud.addEventListener('change', function () { var s = read(); s.loud = loud.checked; write(s); sample(); });
    snd.addEventListener('change', function () { var s = read(); s.sound = snd.value; write(s); sample(); });
    vol.addEventListener('input', function () { var s = read(); s.volume = +vol.value; write(s); box.querySelector('#set-volv').textContent = s.volume + '%'; });
    vol.addEventListener('change', sample);
    box.querySelector('#set-test').addEventListener('click', sample);
    box.querySelector('#set-done').addEventListener('click', close);
    box.addEventListener('click', function (e) { if (e.target === box) close(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !box.hidden) close(); });
  }
  var opener = null;
  function open() { if (!box) build(); opener = document.activeElement; box.show(); box.hidden = false; box.querySelector('#set-beep').focus(); }
  function close() { box.hidden = true; stopAlarm(); if (opener && opener.focus) opener.focus(); }
  document.addEventListener('click', function (e) {
    var b = e.target.closest ? e.target.closest('[data-settings]') : null;
    if (b) { e.preventDefault(); unlock(); open(); }
  });

  window.SPOTTER_SET = { get: read, set: write, unlock: unlock, play: play, soundOptions: options, beep: beep, alarm: alarm, stopAlarm: stopAlarm, open: open };
})();
