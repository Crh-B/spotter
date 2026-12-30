// The home screen you get when the server is off. Everything here is drawn from data kept on the phone.
(function () {
  var S = window.SPOTTER, root = document.getElementById('root'), statusEl = document.getElementById('status'), whoEl = document.getElementById('who');
  var online = null, checking = true, justDone = /[?&]done=1/.test(location.search), missing = {};
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function iso(d) { function p(n) { return ('0' + n).slice(-2); } return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()); }
  function day(s) { var p = s.slice(0, 10).split('-'); return new Date(+p[0], +p[1] - 1, +p[2]); }
  function nice(d) { return d.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' }); }
  function left(end) {
    var m = Math.max(0, Math.floor((end - Date.now()) / 60000)), d = Math.floor(m / 1440), h = Math.floor(m % 1440 / 60);
    return d ? d + (d === 1 ? ' day ' : ' days ') + h + (h === 1 ? ' hour' : ' hours') : h ? h + (h === 1 ? ' hour ' : ' hours ') + m % 60 + ' min' : m % 60 + ' min';
  }
  function ago(s) {
    var m = Math.floor((Date.now() - new Date(s).getTime()) / 60000);
    return m < 2 ? 'just now' : m < 60 ? m + ' minutes ago' : m < 1440 ? Math.floor(m / 60) + ' hours ago' : Math.floor(m / 1440) + ' days ago';
  }

  function niceDay(s) { return day(s).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }); }
  function num(v) { return Math.round(v * 10) / 10; }
  function chart(points, unit) {   // [[ISO date, value]] in time order -> the same small line chart the server draws
    var pts = points.filter(function (p) { return p[1] !== null && p[1] !== undefined; });
    if (pts.length < 2) return '<p class="muted small">Needs at least two entries to draw a line.</p>';
    var W = 340, H = 120, vs = pts.map(function (p) { return p[1]; }), lo = Math.min.apply(null, vs), hi = Math.max.apply(null, vs), span = (hi - lo) || 1;
    var xy = pts.map(function (p, i) { return [12 + i * (W - 24) / (pts.length - 1), H - 22 - (p[1] - lo) / span * (H - 44)]; }), r = pts.length <= 40 ? 3 : 1.8;
    return '<svg viewBox="0 0 ' + W + ' ' + H + '" class="chart" role="img"><polyline points="' + xy.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' ') + '"/>' +
      xy.map(function (p, i) { return '<circle cx="' + p[0].toFixed(1) + '" cy="' + p[1].toFixed(1) + '" r="' + r + '"><title>' + niceDay(pts[i][0]) + ': ' + num(pts[i][1]) + unit + '</title></circle>'; }).join('') +
      '<text x="12" y="' + (H - 4) + '">' + niceDay(pts[0][0]) + '</text><text x="' + (W - 12) + '" y="' + (H - 4) + '" text-anchor="end">' + niceDay(pts[pts.length - 1][0]) + '</text>' +
      '<text x="12" y="12">' + num(pts[0][1]) + unit + '</text><text x="' + (W - 12) + '" y="12" text-anchor="end">' + num(pts[pts.length - 1][1]) + unit + '</text></svg>';
  }
  var BODY = [['weight', 'Weight', ' kg', 'Weight in kg'], ['fat_pct', 'Body fat', '%', 'Body fat %'], ['muscle_kg', 'Muscle mass', ' kg', 'Muscle mass in kg'],
              ['water_pct', 'Water', '%', 'Water %'], ['bone_kg', 'Bone mass', ' kg', 'Bone mass in kg']];
  var liftPick = null;

  function person() {
    var pack = S.pack(), who = S.jget('spotter:who', null);
    if (!pack) return null;
    return pack.people.filter(function (p) { return p.id === who; })[0] || null;
  }

  function weekInfo(p, pend) {
    var w = p.week, today = day(iso(new Date())), dates = pend.map(function (x) { return day(x.finished); });
    if (w.active && today < day(w.end)) {
      var s = day(w.start), e = day(w.end);
      return { active: true, start: s, end: e, done: w.done + dates.filter(function (d) { return d >= s && d < e; }).length, target: w.target, streak: w.streak };
    }
    if (dates.length) {   // a session done offline starts a fresh week
      var s2 = dates[0], e2 = new Date(s2.getFullYear(), s2.getMonth(), s2.getDate() + 7);
      if (today < e2) return { active: true, start: s2, end: e2, done: dates.filter(function (d) { return d < e2; }).length, target: w.target, streak: 0 };
    }
    return { active: false, done: 0, target: w.target, streak: 0 };
  }

  function drawStatus() {
    var out = S.outbox(), n = out.workouts.length, pack = S.pack(), h;
    if (checking) h = '<b>Looking for the server&hellip;</b>';
    else if (online) h = '<b class="good">Server is on.</b> ' + (n ? 'Syncing&hellip;' : 'Everything is synced.') + ' <a class="btn sm" href="/">Open the full app</a>';
    else h = '<b>Server is off.</b> You can still train. Sessions are kept on this phone and sent when the server is back. <button type="button" class="btn ghost sm" id="retry">Check again</button>';
    if (n && !online) h += '<p class="small"><b>' + n + ' session' + (n === 1 ? '' : 's') + ' waiting to sync:</b> ' +
      out.workouts.map(function (w) { return esc(w.day_name) + ' on ' + nice(day(w.finished)) + ' (' + w.sets.length + ' sets)'; }).join('; ') + '</p>';
    if (pack) h += '<p class="muted small">Last synced ' + ago(pack.synced) + '</p>';
    statusEl.innerHTML = h;
    var r = document.getElementById('retry'); if (r) r.addEventListener('click', check);
  }

  function toBody() {
    var b = document.getElementById('body'); if (!b) return;
    var d = b.querySelector('details'); if (d) d.open = true;
    b.scrollIntoView();
  }
  window.addEventListener('hashchange', function () { if (location.hash === '#body') toBody(); });
  function draw() {
    if (document.activeElement && document.activeElement.tagName === 'INPUT' && document.activeElement.closest('#bodyform')) return;   // do not redraw under someone typing a weigh-in
    drawStatus();
    var pack = S.pack(), p = person();
    if (!pack) { whoEl.textContent = ''; root.innerHTML = '<section class="card"><h2>Not set up on this phone yet</h2><p>Open Spotter once while the server is on. It then keeps a copy here so you can train with the server off.</p></section>'; return; }
    if (!p) {
      whoEl.textContent = '';
      root.innerHTML = '<h1>Who\'s training?</h1>' + pack.people.map(function (x) {
        return '<button type="button" class="person" data-who="' + x.id + '"><b>' + esc(x.name) + '</b><span>Level ' + x.level.n + (x.level.max ? ' of ' + x.level.max : '') + ' · ' + esc(x.level.title) + '</span></button>'; }).join('');
      root.querySelectorAll('[data-who]').forEach(function (b) { b.addEventListener('click', function () { S.jset('spotter:who', +b.dataset.who); draw(); }); });
      return;
    }
    whoEl.innerHTML = '<span class="lvl">Lv ' + p.level.n + '</span> ' + esc(p.name);

    var out = S.outbox(), pend = out.workouts.filter(function (w) { return w.uid === p.id; }), wk = weekInfo(p, pend), today = iso(new Date()), h = '';
    if (justDone) h += '<section class="card hero"><div class="big">Session saved</div><p class="muted small">' +
      (online ? 'It has been sent to the server.' : 'It is on this phone and will be sent when the server is back. XP, personal bests and badges are worked out then.') + '</p></section>';

    // this week
    var pips = ''; for (var i = 0; i < wk.target; i++) pips += '<i class="' + (i < wk.done ? 'full' : '') + '"></i>';
    h += '<section class="card"><h2>This week</h2><div class="week me"><span class="wname">' + esc(p.name) + ' <small class="muted">Lv ' + p.level.n + (wk.streak ? ' · ' + wk.streak + ' wk streak' : '') + '</small></span><span class="pips">' + pips + '</span></div>';
    if (p.week.paused && today < p.week.paused) h += '<div class="expire"><span>Week paused</span><b>until ' + nice(day(p.week.paused)) + '</b><small>The clock is stopped. Any session you do still counts.</small></div>';
    else if (!wk.active) h += '<div class="expire"><span>Your training week</span><b>Starts with your next session</b></div>';
    else if (wk.done >= wk.target) h += '<p class="good">Weekly target hit. Your streak is safe.</p>';
    else h += '<div class="expire ' + (wk.streak ? 'warn' : '') + '"><span>' + (wk.streak ? 'Your ' + wk.streak + ' week streak expires in' : 'Time left to hit this week\'s target') + '</span><b>' + left(wk.end.getTime()) + '</b><small>' +
      (wk.target - wk.done) + ' more session' + (wk.target - wk.done === 1 ? '' : 's') + ' needed by the end of ' + nice(new Date(wk.end.getTime() - 86400000)) + '</small></div>';
    h += '</section>';

    // sessions
    var main = p.days.filter(function (d) { return !d.bonus; }).sort(function (a, b) { return a.idx - b.idx; }), bonus = p.days.filter(function (d) { return d.bonus; });
    var open = p.days.filter(function (d) { return S.jget('spotter:local:' + p.id + ':' + d.id, null); });
    var pos = 0; main.forEach(function (d, i) { if (d.idx === p.next_idx) pos = i; });
    var nxt = main.length ? main[(pos + pend.filter(function (w) { return !w.bonus; }).length) % main.length] : null;
    function btn(d, cls, text) {
      var url = '/offline/day/' + d.id;
      return missing[url] ? '<p class="muted small">' + esc(d.name) + ' is not downloaded yet. It will be the next time the server is on.</p>'
        : '<a class="btn ' + cls + '" href="' + url + '">' + text + '</a>';
    }
    // 'Week 2 · Day 1': a week is one trip round the plan; sessions waiting to sync count too
    function lab(d) { return nxt && d.id === nxt.id ? esc(S.label(p, d)) : esc(d.name); }
    h += '<section class="card">';
    if (open.length) h += '<h2>Session in progress</h2>' + open.map(function (d) { return btn(d, '', 'Continue ' + esc(d.name)); }).join('');
    else if (nxt) {
      var t = new Date(), today = t.getFullYear() + '-' + ('0' + (t.getMonth() + 1)).slice(-2) + '-' + ('0' + t.getDate()).slice(-2);
      var trained = p.last === today || pend.some(function (w) { return String(w.finished || '').slice(0, 10) === today; });
      h += (trained ? '<h2>Done for today</h2><p class="good">Today\'s session is logged. ' + lab(nxt) + ' is next, ideally after a day\'s rest.</p>' + btn(nxt, 'ghost', 'Start ' + lab(nxt) + ' now anyway')
                    : '<h2>Next up</h2>' + btn(nxt, '', 'Start ' + lab(nxt))) + '<p class="muted small">' + esc(nxt.summary) + '</p>' +
        (missing['/offline/day/' + nxt.id] ? '' : '<a class="btn ghost" href="/offline/day/' + nxt.id + '?preview=1">Preview ' + lab(nxt) + '</a>');
      main.concat(bonus).forEach(function (d) { if (d.id !== nxt.id) h += btn(d, 'ghost', (d.bonus === 2 ? 'Yours: ' : d.bonus ? 'Bonus: ' : '') + lab(d)); });
    } else h += '<p>No plan on this phone yet.</p>';
    h += '</section>';

    // body measurements: what the server had at the last sync, plus anything entered here since
    var rows = {}, waiting = out.metrics.filter(function (m) { return m.uid === p.id; });
    (p.body || []).concat(waiting).forEach(function (m) { rows[m.date] = m; });
    var body = Object.keys(rows).sort().map(function (d) { return rows[d]; }), latest = body[body.length - 1];
    h += '<section class="card" id="body"><h2>Body</h2>' + (latest ? '<p class="small">Latest (' + niceDay(latest.date) + '): ' + BODY.filter(function (k) { return latest[k[0]] != null; })
      .map(function (k) { return k[1].toLowerCase() + ' <b>' + (k[0] === 'muscle_kg' && latest.weight ? (100 * latest.muscle_kg / latest.weight).toFixed(1) + '% (' + (+latest.muscle_kg).toFixed(1) + ' kg)' : num(latest[k[0]]) + k[2]) + '</b>'; }).join(', ') + '</p>' : '<p class="muted small">Nothing logged yet.</p>') +
      (waiting.length ? '<p class="muted small">' + waiting.length + ' entr' + (waiting.length === 1 ? 'y' : 'ies') + ' waiting to be sent to the server.</p>' : '') +
      '<details class="item"><summary><span>Add a weigh-in</span><span class="muted small">works with the server off</span></summary><form id="bodyform" class="stack">' +
      '<label>Date<input type="date" name="date" value="' + today + '" max="' + today + '"></label><div class="two">' +
      BODY.map(function (k) { return k[0] === 'muscle_kg'
        ? '<label>Muscle mass<span class="unitpick"><input name="muscle_kg" inputmode="decimal"><select name="muscle_unit" aria-label="Muscle mass unit"><option value="kg">kg</option><option value="pct"' + (S.jget('spotter:muscle_unit', 'kg') === 'pct' ? ' selected' : '') + '>%</option></select></span></label>'
        : '<label>' + k[3] + '<input name="' + k[0] + '" inputmode="decimal"></label>'; }).join('') + '</div>' +
      '<p class="muted small">Fill in what your scale gives you; blanks are fine. Same time of day each time gives the cleanest trend.</p><button class="btn ghost">Save</button></form></details>';
    BODY.forEach(function (k) {
      var pts = body.map(function (m) { return [m.date, m[k[0]]]; }).filter(function (x) { return x[1] != null; });
      if (k[0] === 'muscle_kg') {
        var share = body.filter(function (m) { return m.muscle_kg && m.weight; }).map(function (m) { return [m.date, Math.round(1000 * m.muscle_kg / m.weight) / 10]; });
        if (share.length) h += '<h3>Muscle mass</h3>' + chart(share, '%');
      }
      if (pts.length) h += '<h3>' + k[1] + (k[0] === 'muscle_kg' ? ' in kg' : '') + '</h3>' + chart(pts, k[2]);
    });
    h += '</section>';

    // lifts over time
    var lifts = p.lifts || [];
    if (lifts.length) {
      if (!lifts.some(function (l) { return l.id === liftPick; })) liftPick = lifts[0].id;
      var lift = lifts.filter(function (l) { return l.id === liftPick; })[0];
      h += '<section class="card"><h2>Lifts over time</h2><label>Exercise<select id="liftpick">' + lifts.map(function (l) {
        return '<option value="' + l.id + '"' + (l.id === liftPick ? ' selected' : '') + '>' + esc(l.name) + '</option>'; }).join('') + '</select></label>' +
        chart(lift.points, lift.unit) + '<p class="muted small">' + (lift.unit === ' kg' ? 'Estimated one-rep max per session: it rises when you lift more weight or more reps.' : 'Best set per session.') +
        ' Up to date as of the last sync' + (pend.length ? '; ' + pend.length + ' session' + (pend.length === 1 ? '' : 's') + ' on this phone still to add' : '') + '.</p></section>';
    }
    h += '<p class="muted small">The plan, kit and exercise catalogue need the server.</p>';

    root.innerHTML = h;
    if (location.hash === '#body') toBody();
    var bf = document.getElementById('bodyform'), lp = document.getElementById('liftpick');
    if (lp) lp.addEventListener('change', function () { liftPick = +lp.value; draw(); });
    if (bf) bf.addEventListener('submit', function (e) {
      e.preventDefault();
      var m = { uid: p.id, date: bf.elements.date.value || today }, any = false;
      BODY.forEach(function (k) { var v = parseFloat(String(bf.elements[k[0]].value).replace(',', '.')); if (v > 0 && v < 500) { m[k[0]] = v; any = true; } else m[k[0]] = null; });
      if (!any) { alert('Enter at least one measurement.'); return; }
      var unit = bf.elements.muscle_unit.value; S.jset('spotter:muscle_unit', unit);
      if (unit === 'pct' && m.muscle_kg) {   // the scale gives muscle as a share of body weight
        var known = body.filter(function (b) { return b.weight; }), wkg = m.weight || (known.length ? known[known.length - 1].weight : 0);
        if (!wkg || m.muscle_kg > 100) { alert('Muscle as a % needs your weight too. Enter the weight from the same reading.'); return; }
        m.muscle_kg = Math.round(wkg * m.muscle_kg) / 100;   // kept to 2 places so the % reads back as it was typed
      }
      var o = S.outbox(); o.metrics = o.metrics.filter(function (x) { return !(x.uid === m.uid && x.date === m.date); }); o.metrics.push(m);
      S.jset('spotter:outbox', o);
      if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
      draw(); check();
    });
    root.querySelectorAll('[data-ml]').forEach(function (b) {
      b.addEventListener('click', function () {
        var o = S.outbox(); o.water.push({ uid: p.id, date: today, ml: +b.dataset.ml }); S.jset('spotter:outbox', o); draw();
        clearTimeout(draw.t); draw.t = setTimeout(check, 4000);
      });
    });
  }

  function findMissing() {
    var pack = S.pack();
    if (!pack || !window.caches) return Promise.resolve();
    return Promise.all(pack.urls.map(function (u) { return caches.match(u, { ignoreSearch: true }).then(function (hit) { missing[u] = !hit; }); }));
  }

  function check() {
    checking = online === null; drawStatus();
    S.sync().then(function (r) { online = r.ok; checking = false; return findMissing(); }).then(draw);
  }

  findMissing().then(draw);
  check();
  window.addEventListener('online', check);
  document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'visible') check(); });
  setInterval(draw, 60000);
})();
