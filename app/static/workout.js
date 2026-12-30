(function () {
  var WID = window.WID, DONE = window.DONE, LOCAL = window.LOCAL, SP = window.SPOTTER || {};

  // ---------- local mode: the whole session lives on the phone until it can be sent to the server ----------
  if (LOCAL && SP.label && SP.pack && LOCAL.name) {   // this page may have been kept for days: name the session by the week it is now
    var me = ((SP.pack() || {}).people || []).filter(function (x) { return x.id === LOCAL.uid; })[0];
    if (me) {
      LOCAL.day_name = SP.label(me, { bonus: LOCAL.bonus, name: LOCAL.name });
      document.querySelectorAll('.dayname').forEach(function (el) { el.textContent = LOCAL.day_name; });
    }
  }
  function jget(k, d) { try { var v = JSON.parse(localStorage.getItem(k)); return v === null ? d : v; } catch (e) { return d; } }
  function jset(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { return false; } }
  function stamp(d) { d = d || new Date(); function p(n) { return ('0' + n).slice(-2); }
    return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + 'T' + p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds()); }
  var LKEY = LOCAL ? 'spotter:local:' + LOCAL.uid + ':' + LOCAL.day_id : null;
  var sess = LOCAL ? jget(LKEY, null) : null;
  function touch() {
    if (!sess) sess = { cid: 'p' + Date.now().toString(36) + Math.random().toString(36).slice(2, 10), started: stamp(), sets: {}, warm: false, cool: false };
    return jset(LKEY, sess);
  }

  // ---------- verdict and plate picture ----------
  function canGoUp(row) {   // is there a heavier weight to pick than the one on this row?
    var sel = row && row.querySelector('.kg'); if (!sel) return false;
    var now = parseFloat(sel.value) || 0;
    return Array.prototype.some.call(sel.options, function (o) { return o.value !== 'other' && !o.dataset.other && parseFloat(o.value) > now + 0.01; });
  }
  function setKg(sel, v) {   // pick a weight, adding it to the list if it is one the person typed in themselves
    if (!sel || v === '' || v === null || v === undefined) return;
    var has = Array.prototype.some.call(sel.options, function (o) { return o.value !== 'other' && Math.abs(parseFloat(o.value) - parseFloat(v)) < 0.001; });
    if (!has) {
      var o = document.createElement('option'); o.value = String(parseFloat(v)); o.textContent = parseFloat(v) + ' kg (other)'; o.dataset.other = '1';
      sel.insertBefore(o, sel.querySelector('option[value=other]'));
    }
    Array.prototype.forEach.call(sel.options, function (o) { if (o.value !== 'other' && Math.abs(parseFloat(o.value) - parseFloat(v)) < 0.001) sel.value = o.value; });
    sel.dataset.last = sel.value;
  }
  function verdict(card, reps, rir, row) {
    var lo = +card.dataset.lo, hi = +card.dataset.hi, risky = card.dataset.risky === '1';
    if (!reps) return ['', ''];
    if (card.dataset.unit === 'min') return ['Logged', 'ok'];
    if (reps < lo) return [card.dataset.weighted === '1' ? 'Too heavy' : 'Below target', 'down'];
    if (rir === '') return ['Logged', 'hold'];
    rir = +rir;
    if (rir >= 4 && reps >= hi) return [card.dataset.weighted !== '1' ? 'Easy, make it harder' : canGoUp(row) ? 'Too light, go up' : 'Easy: add reps or slow them down', 'up'];
    if (rir >= 4) return ['Easy, do more reps', 'up'];
    if (rir === 0 && risky) return ['Too close, no safeties', 'down'];
    if (reps > hi) return [card.dataset.weighted !== '1' ? 'Past the target, make it harder' : canGoUp(row) ? 'More weight, fewer reps' : 'Past the range: slow the reps down', 'up'];
    if (reps >= hi && rir >= 1) return ['Top of range', 'up'];
    if (rir === 0) return ['Max effort', 'hold'];
    return ['On target', 'ok'];
  }
  function loadout(card) {
    var out = card.querySelector('.loadout');
    if (!out) return;
    var rows = card.querySelectorAll('.set[data-set]'), sel = null;
    rows.forEach(function (r) { if (!sel && !r.querySelector('.reps').value) sel = r.querySelector('.kg'); });
    sel = sel || rows[rows.length - 1].querySelector('.kg');
    var d = sel.options[sel.selectedIndex].dataset, plates = d.plates ? d.plates.split(',') : [];
    if (d.solid === '1') { out.innerHTML = '<div class="lo-text">Use the <b>' + d.bar + '</b></div>'; return; }
    function chips(list) { return list.map(function (p) { return '<i class="pl p' + p.replace('.', '_') + '">' + p + '</i>'; }).join(''); }
    var end = d.pair === '1' ? 'end' : 'side';
    var sum = plates.length
      ? d.barkg + ' kg bar + ' + d.sidekg + ' kg on each ' + end + ' (' + d.sidekg + ' x 2) = <b>' + sel.value.replace(/\.0+$/, '') + ' kg</b>' + (d.pair === '1' ? ' per dumbbell' : '')
      : 'Bar only = <b>' + d.barkg + ' kg</b>';
    out.innerHTML = '<div class="lo-title">' + (d.pair === '1' ? 'Build two dumbbells like this' : 'Set up: ' + d.bar) + '</div>' +
      '<div class="lo-bar">' + chips(plates.slice().reverse()) + '<span class="rod">' + d.bar + ' · ' + d.barkg + ' kg</span>' + chips(plates) + '</div>' +
      '<div class="lo-text">' + (plates.length ? 'Each ' + end + ': ' + d.side + '. ' : '') + sum + '</div>';
  }
  function paint(card, row) {
    var v = verdict(card, +row.querySelector('.reps').value, row.querySelector('.rir').value, row);
    var el = row.querySelector('.verdict');
    el.textContent = v[0]; el.className = 'verdict ' + v[1];
  }

  // ---------- saving: every keystroke, with a local backup until the server confirms ----------
  var store = { get: function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
                set: function (k, v) { try { localStorage.setItem(k, v); } catch (e) {} },
                del: function (k) { try { localStorage.removeItem(k); } catch (e) {} } };
  function key(eid, set) { return 'spotter:w' + WID + ':' + eid + ':' + set; }
  function payload(card, row) {
    var kg = row.querySelector('.kg');
    return { wid: WID, eid: card.dataset.eid, set: row.dataset.set, kg: kg ? kg.value : 0,
             reps: row.querySelector('.reps').value, rir: row.querySelector('.rir').value, lvl: card.dataset.ladder ? card.dataset.level : '' };
  }
  function send(card, row) {
    if (LOCAL) {
      var lp = payload(card, row);
      touch(); sess.sets[lp.eid + ':' + lp.set] = lp;
      var ok = touch();
      row.classList.toggle('saved', ok); row.classList.toggle('fail', !ok);
      return;
    }
    var p = payload(card, row), k = key(p.eid, p.set), body = JSON.stringify(p);
    store.set(k, body);
    row.classList.remove('saved'); row.classList.add('saving');
    fetch('/api/set', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: body, keepalive: true })
      .then(function (r) { if (!r.ok) throw 0; row.classList.remove('fail', 'saving'); row.classList.add('saved'); })
      .catch(function () { row.classList.remove('saving'); row.classList.add('fail'); });
  }
  var rowsAll = [];
  document.querySelectorAll('.ex').forEach(function (card) {
    card.querySelectorAll('.set[data-set]').forEach(function (row) {
      var kg = row.querySelector('.kg'), reps = row.querySelector('.reps'), rir = row.querySelector('.rir'), timer;
      if (kg && !DONE) {   // "Other weight": type any weight, for when the kit's own weights do not suit (a plate instead of the kettlebell, say)
        kg.dataset.last = kg.value;
        kg.addEventListener('change', function (ev) {
          if (kg.value !== 'other') { kg.dataset.last = kg.value; return; }
          ev.stopImmediatePropagation();   // nothing else should see "other" as a weight
          var v = parseFloat(String(window.prompt('Weight used, in kg', '') || '').replace(',', '.'));
          if (!(v > 0 && v < 500)) { kg.value = kg.dataset.last; return; }
          setKg(kg, v);
          var after = false;   // the rows below that are still empty follow, as they would for any weight
          card.querySelectorAll('.set[data-set]').forEach(function (r2) {
            if (r2 === row) { after = true; return; }
            if (after && !r2.querySelector('.reps').value) setKg(r2.querySelector('.kg'), v);
          });
          kg.dispatchEvent(new Event('change', { bubbles: true }));
        });
      }
      if (!DONE) {
        // restore anything typed but not confirmed by the server before a refresh or lost signal
        var back = LOCAL ? null : store.get(key(card.dataset.eid, row.dataset.set));
        if (LOCAL && sess && sess.sets[card.dataset.eid + ':' + row.dataset.set]) {
          var sv = sess.sets[card.dataset.eid + ':' + row.dataset.set];
          if (kg && sv.kg) setKg(kg, sv.kg); reps.value = sv.reps; rir.value = sv.rir;
        }
        if (back && back === JSON.stringify(payload(card, row))) {
          store.del(key(card.dataset.eid, row.dataset.set)); back = null;      // the server already has it
        }
        if (back) {
          try { var b = JSON.parse(back); if (kg && b.kg) setKg(kg, b.kg); reps.value = b.reps; rir.value = b.rir; } catch (e) {}
          send(card, row);
        } else if (reps.value) row.classList.add('saved');
        function changed() { paint(card, row); loadout(card); send(card, row); }
        reps.addEventListener('input', function () { paint(card, row); clearTimeout(timer); timer = setTimeout(function () { send(card, row); }, 350); });
        [kg, reps, rir].forEach(function (i) { if (i) i.addEventListener('change', function () { clearTimeout(timer); changed(); }); });
        if (kg) kg.addEventListener('change', function () {   // carry a weight change down to later empty sets
          var next = row.nextElementSibling;
          while (next) { if (!next.querySelector('.reps').value) next.querySelector('.kg').value = kg.value; next = next.nextElementSibling; }
          loadout(card);
        });
        rowsAll.push([card, row]);
      }
      paint(card, row);
    });
    loadout(card);
  });
  if (!DONE && !LOCAL) {
    window.addEventListener('online', function () { document.querySelectorAll('.set.fail').forEach(function (row) { send(row.closest('.ex'), row); }); });
    setInterval(function () { if (navigator.onLine !== false) document.querySelectorAll('.set.fail').forEach(function (row) { send(row.closest('.ex'), row); }); }, 8000);
  } else if (DONE) {
    Object.keys(localStorage || {}).forEach(function (k) { if (k.indexOf('spotter:w' + WID + ':') === 0) store.del(k); });
  }

  // ---------- difficulty ladders: "Too hard" / "Too easy" switch the version shown, on every card using that move ----------
  function showLevel(slug, level) {
    document.querySelectorAll('[data-ladder="' + slug + '"]').forEach(function (box) {
      var max = +box.dataset.max, lv = Math.max(0, Math.min(max, level)), shown = Math.max(0, Math.min(max, lv + (+box.dataset.offset || 0)));
      box.dataset.level = lv;
      box.querySelectorAll('.var').forEach(function (v) { v.hidden = +v.dataset.l !== shown; });
      var lab = box.querySelector('.lvl-label'); if (lab) lab.textContent = 'Version ' + (shown + 1) + ' of ' + (max + 1);
      box.querySelectorAll('.lvl').forEach(function (b) { b.disabled = (+b.dataset.d < 0 && shown <= 0) || (+b.dataset.d > 0 && (lv >= max || shown >= max)); });
    });
  }
  var ladderSeen = {};
  document.querySelectorAll('[data-ladder]').forEach(function (box) {
    var slug = box.dataset.ladder;
    if (!ladderSeen[slug]) {
      ladderSeen[slug] = 1;
      var over = LOCAL ? jget('spotter:lvl:' + LOCAL.uid + ':' + slug, null) : null;   // a change made offline that has not synced yet
      showLevel(slug, over === null ? +box.dataset.level : over);
      if (over !== null && over !== +box.dataset.level) document.querySelectorAll('.ex[data-ladder="' + slug + '"] .changed').forEach(function (n) { n.hidden = false; });
    }
    box.querySelectorAll('.lvl').forEach(function (b) {
      b.addEventListener('click', function () {
        var lv = Math.max(0, Math.min(+box.dataset.max, +box.dataset.level + (+b.dataset.d)));
        showLevel(slug, lv);
        document.querySelectorAll('.ex[data-ladder="' + slug + '"]').forEach(function (card) {
          var note = card.querySelector('.changed'), adv = card.querySelector('.advice:not(.changed):not(.pending)');
          if (note) note.hidden = false;
          if (adv) adv.hidden = true;
          card.querySelectorAll('.set[data-set]').forEach(function (row) { if (row.querySelector('.reps').value) send(card, row); });
        });
        if (LOCAL) {
          jset('spotter:lvl:' + LOCAL.uid + ':' + slug, lv);
          var o = jget('spotter:outbox', {}) || {};
          o.workouts = o.workouts || []; o.water = o.water || []; o.levels = (o.levels || []).filter(function (x) { return !(x.uid === LOCAL.uid && x.slug === slug); });
          o.levels.push({ uid: LOCAL.uid, slug: slug, level: lv });
          jset('spotter:outbox', o);
        } else {
          fetch('/api/level', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ slug: slug, level: lv }) }).catch(function () {});
        }
      });
    });
  });

  // ---------- warm-up / cool-down ticks ----------
  document.querySelectorAll('.flag').forEach(function (b) {
    if (LOCAL && sess && sess[b.dataset.which]) { b.classList.add('on'); b.setAttribute('aria-pressed', 'true'); }
    b.addEventListener('click', function () {
      var on = !b.classList.contains('on');
      if (LOCAL) { touch(); sess[b.dataset.which] = on; touch(); b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); return; }
      fetch('/api/flag', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ wid: WID, which: b.dataset.which, on: on }) })
        .then(function (r) { if (!r.ok) throw 0; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); });
    });
  });

  // ---------- preview: look through a day without starting it ----------
  var PREVIEW = !!LOCAL && /[?&]preview=1/.test(location.search);
  if (PREVIEW) {
    document.body.classList.add('preview');
    document.getElementById('previewbar').hidden = false;
    document.getElementById('pstart2').hidden = false;
    document.getElementById('modeword').textContent = 'preview';
    var back = document.getElementById('backlink');
    if (document.referrer && new URL(document.referrer).origin === location.origin) back.addEventListener('click', function (e) { e.preventDefault(); history.back(); });
    document.querySelectorAll('.pstart').forEach(function (b) {
      b.addEventListener('click', function () {
        b.disabled = true; b.textContent = 'Starting...';
        usedCarry();
        var local = function () { location.href = location.pathname; };       // server off: run it from the phone (it reads the same skips)
        var ctl = window.AbortController ? new AbortController() : null;
        if (ctl) setTimeout(function () { ctl.abort(); }, 3000);
        fetch('/api/pack', { cache: 'no-store', signal: ctl ? ctl.signal : undefined }).then(function (r) {
          if (!r.ok) throw 0;
          var f = document.createElement('form'), inp = document.createElement('input'); f.method = 'post'; f.action = '/workout/start/' + LOCAL.day_id;   // server on: a normal session
          inp.type = 'hidden'; inp.name = 'skipped'; inp.value = JSON.stringify(skipList()); f.appendChild(inp);
          document.body.appendChild(f); f.submit();
        }).catch(local);
      });
    });
  }

  // tidy-up so the phone's storage never fills over the years: skips chosen on earlier days are of no further use
  try {
    Object.keys(localStorage).forEach(function (k) {
      if (k.indexOf('spotter:skip:') === 0) { var v = JSON.parse(localStorage.getItem(k) || 'null'); if (!v || v.date !== stamp().slice(0, 10)) localStorage.removeItem(k); }
    });
  } catch (e) {}

  // ---------- skip or change an exercise: chosen in the preview, skips apply to today's session only ----------
  var TODAY = stamp().slice(0, 10), PARTS = window.PARTS || [];
  var SKEY = LOCAL ? 'spotter:skip:' + LOCAL.uid + ':' + LOCAL.day_id : null, CKEY = LOCAL ? 'spotter:sore:' + LOCAL.uid : null;
  var WHY = { sore: 'sore', time: 'short on time', pain: 'pain or injury', kit: 'kit not available', mood: 'not today', cant: 'you said you cannot do it, so it will be taken out of your sessions' };
  function esc(t) { return String(t).replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; }); }
  function skips() { var v = jget(SKEY, null); return v && v.date === TODAY ? v.items : {}; }
  function saveSkips(items) { jset(SKEY, { date: TODAY, items: items }); }
  function partName(k) { for (var i = 0; i < PARTS.length; i++) if (PARTS[i][0] === k) return PARTS[i][2]; return k; }
  function listing(a) { return a.length > 1 ? a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1] : a.join(''); }
  function cardParts(card) { return card.dataset.parts ? card.dataset.parts.split(',') : []; }
  function hits(card, parts) { return cardParts(card).some(function (p) { return parts.indexOf(p) >= 0; }); }
  function exCards() { return Array.prototype.slice.call(document.querySelectorAll('.ex')); }
  function skipList() {   // what gets stored with the session
    var sk = skips();
    return exCards().filter(function (c) { return sk[c.dataset.eid]; }).map(function (c) { var v = sk[c.dataset.eid]; return { eid: +c.dataset.eid, reason: v.reason, parts: v.parts || [] }; });
  }
  function paintSkips() {
    var sk = skips();
    exCards().forEach(function (card) {
      var v = sk[card.dataset.eid], note = card.querySelector('.skipnote');
      card.classList.toggle('skipped', !!v);
      if (!note) return;
      note.hidden = !v;
      if (v) note.querySelector('span').textContent = 'Skipped today: ' + (v.reason === 'sore' && v.parts && v.parts.length ? 'sore ' + listing(v.parts.map(partName)) : WHY[v.reason] || 'skipped') + (v.carried ? ' (carried over from last time)' : '') + '.';
    });
  }
  if (LOCAL && !DONE) {
    // "next session too": soreness noted last time skips the matching exercises once more, then clears
    var carry = jget(CKEY, null);
    if (carry && carry.parts && carry.date < TODAY) {
      var sk0 = skips(), seen = carry.applied && carry.applied.date === TODAY ? carry.applied.days : [], added = [];
      if (seen.indexOf(LOCAL.day_id) < 0) {
        exCards().forEach(function (card) {
          if (!sk0[card.dataset.eid] && hits(card, carry.parts)) { sk0[card.dataset.eid] = { reason: 'sore', parts: cardParts(card).filter(function (p) { return carry.parts.indexOf(p) >= 0; }), carried: true }; added.push(card.dataset.name); }
        });
        if (added.length === exCards().length) { added = []; sk0 = skips(); }   // never empty the whole session
        saveSkips(sk0);
        carry.applied = { date: TODAY, days: seen.concat([LOCAL.day_id]) }; jset(CKEY, carry);
      }
      var carried = exCards().filter(function (c) { return (skips()[c.dataset.eid] || {}).carried; }).map(function (c) { return c.dataset.name; });
      if (carried.length) {
        var cn = document.getElementById('carrynote');
        cn.hidden = false;
        cn.textContent = 'Last time you said your ' + listing(carry.parts.map(partName)) + ' were sore and asked to skip again this session, so ' + listing(carried) +
          (carried.length > 1 ? ' are' : ' is') + ' skipped. Press Undo on any you feel ready for.';
      }
    }
    paintSkips();
    document.querySelectorAll('.unskip').forEach(function (b) {
      b.addEventListener('click', function () { var sk = skips(); delete sk[b.closest('.ex').dataset.eid]; saveSkips(sk); paintSkips(); });
    });
  }
  function usedCarry() { var c = jget(CKEY, null); if (c && c.date < TODAY) { try { localStorage.removeItem(CKEY); } catch (e) {} } }
  if (LOCAL && !DONE && !/[?&]preview=1/.test(location.search)) usedCarry();   // the session has begun on this phone

  var tw = null;
  function sheet(html) {
    if (!tw) {
      tw = document.createElement('div'); tw.id = 'tweak'; tw.hidden = true; document.body.appendChild(tw);
      tw.addEventListener('click', function (e) { if (e.target === tw || e.target.classList.contains('tw-cancel')) tw.hidden = true; });
      document.addEventListener('keydown', function (e) { if (e.key === 'Escape') tw.hidden = true; });
    }
    tw.innerHTML = '<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="tw-h">' + html + '</div>';
    tw.hidden = false;
    var first = tw.querySelector('input,button'); if (first) first.focus();
    return tw;
  }
  function checks(cards, on) {
    return cards.map(function (c) { return '<label class="check"><input type="checkbox" class="also" value="' + c.dataset.eid + '"' + (on ? ' checked' : '') + '> <span>' + esc(c.dataset.name) + '</span></label>'; }).join('');
  }
  function openSkip(card) {
    var name = card.dataset.name, mine = cardParts(card);
    var box = sheet('<h2 id="tw-h">Skip ' + esc(name) + ' today</h2><p class="muted small">It stays in your plan. Why are you skipping it?</p>' +
      [['sore', 'Sore from a previous workout'], ['time', 'Short on time'], ['pain', 'Pain or an injury'], ['kit', 'Kit not available right now'], ['cant', 'I can\'t do this exercise'], ['mood', 'Just not today']].map(function (r) {
        return '<label class="check"><input type="radio" name="why" value="' + r[0] + '"> <span>' + r[1] + '</span></label>'; }).join('') +
      '<div id="tw-more"></div><button type="button" class="btn" id="tw-ok" disabled>Skip it</button><button type="button" class="btn ghost tw-cancel">Cancel</button>');
    var more = box.querySelector('#tw-more'), ok = box.querySelector('#tw-ok'), why = null;
    function others() { var sk = skips(); return exCards().filter(function (c) { return c !== card && !sk[c.dataset.eid]; }); }
    function soreParts() { return Array.prototype.map.call(more.querySelectorAll('.part:checked'), function (i) { return i.value; }); }
    function alsoSore() {
      var parts = soreParts(), list = others().filter(function (c) { return hits(c, parts); }), el = more.querySelector('#tw-also');
      el.innerHTML = list.length ? '<p class="small">These also work ' + (parts.length > 1 ? 'those areas' : 'that area') + '. Skip them today too?</p>' + checks(list, true) : '';
      ok.disabled = !parts.length;
    }
    box.querySelectorAll('input[name=why]').forEach(function (r) {
      r.addEventListener('change', function () {
        why = r.value; ok.disabled = false; ok.textContent = 'Skip it';
        if (why === 'sore') {
          more.innerHTML = '<p class="small">Which parts are sore?</p><div class="chips">' + PARTS.map(function (p) {
            return '<label class="chip"><input type="checkbox" class="part" value="' + p[0] + '"' + (mine.indexOf(p[0]) >= 0 ? ' checked' : '') + '> ' + esc(p[1]) + '</label>'; }).join('') +
            '</div><div id="tw-also"></div><label class="check"><input type="checkbox" id="tw-next"> <span>Skip exercises for these parts next session too</span></label>' +
            '<p class="muted small">Ordinary muscle soreness usually eases within two or three days. Light movement helps more than complete rest.</p>';
          more.querySelectorAll('.part').forEach(function (i) { i.addEventListener('change', alsoSore); });
          alsoSore();
        } else if (why === 'time') {
          var small = others().filter(function (c) { return exCards().indexOf(c) >= 3; });
          more.innerHTML = small.length ? '<p class="small">To save more time, also skip any of the smaller exercises. The first three matter most.</p>' + checks(small, false) : '';
        } else if (why === 'pain') {
          more.innerHTML = '<p class="advice down">Skipping is the right call: do not train through pain. If it keeps happening with this exercise, change it for a different one. Sharp pain, or pain that lasts, is worth having checked.</p>';
        } else if (why === 'cant') {
          more.innerHTML = '<p class="small">It is skipped today and then taken out of your sessions, with something similar in its place. You can bring it back from the Exercises page at any time.</p>' +
            (card.dataset.weighted === '1' ? '<p class="muted small">If it is only the weight that is too much, cancel this and choose "Other weight" in the weight list to log something lighter, such as a plate.</p>' : '');
        } else if (why === 'mood') {
          more.innerHTML = '<p class="small">You could change it for another exercise that trains the same muscles.</p><button type="button" class="btn ghost sm" id="tw-swap">Change it instead</button>';
          more.querySelector('#tw-swap').addEventListener('click', function () { openChange(card); });
        } else more.innerHTML = '';
      });
    });
    ok.addEventListener('click', function () {
      var sk = skips(), parts = why === 'sore' ? soreParts() : [];
      function put(c) { sk[c.dataset.eid] = { reason: why, parts: why === 'sore' ? cardParts(c).filter(function (p) { return parts.indexOf(p) >= 0; }) : [] }; }
      put(card);
      if (why === 'sore' && !sk[card.dataset.eid].parts.length) sk[card.dataset.eid].parts = parts;   // sore somewhere this move is not listed for
      more.querySelectorAll('.also:checked').forEach(function (i) { put(document.querySelector('.ex[data-eid="' + i.value + '"]')); });
      if (Object.keys(sk).length >= exCards().length) { alert('That would skip the whole session. Leave at least one exercise, or take a rest day.'); return; }
      saveSkips(sk);
      if (why === 'sore') { var nx = more.querySelector('#tw-next'); if (nx && nx.checked) jset(CKEY, { parts: parts, date: TODAY }); }
      box.hidden = true; paintSkips();
    });
  }
  function openChange(card) {
    var alts = []; try { alts = JSON.parse(card.dataset.alts || '[]'); } catch (e) {}
    var box = sheet('<h2 id="tw-h">Change ' + esc(card.dataset.name) + '</h2>' + (alts.length
      ? '<p class="muted small">Pick another exercise for the same area. It replaces this one in ' + esc(LOCAL.day_name) + ' from now on; you can change it back here or on the Plan page.</p>' +
        alts.map(function (a) { return '<button type="button" class="person alt" data-id="' + a.id + '"><b>' + esc(a.name) + '</b><span>' + esc(a.muscles) + '</span></button>'; }).join('')
      : '<p class="small">Nothing else for this area works with your current kit. You can skip it today instead.</p>') +
      '<p class="err small" id="tw-msg" hidden></p><button type="button" class="btn ghost tw-cancel">Cancel</button>');
    box.querySelectorAll('.alt').forEach(function (b) {
      b.addEventListener('click', function () {
        var msg = box.querySelector('#tw-msg'), ctl = window.AbortController ? new AbortController() : null;
        box.querySelectorAll('.alt').forEach(function (o) { o.disabled = true; });
        if (ctl) setTimeout(function () { ctl.abort(); }, 5000);
        fetch('/api/swap', { method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: ctl ? ctl.signal : undefined,
                             body: JSON.stringify({ day_id: LOCAL.day_id, eid: +card.dataset.eid, new: +b.dataset.id }) })
          .then(function (r) { return r.json().then(function (d) { if (!r.ok || !d.ok) throw new Error(d.error || 'x'); }); })
          .then(function () { location.reload(); })
          .catch(function (e) {
            box.querySelectorAll('.alt').forEach(function (o) { o.disabled = false; });
            msg.hidden = false;
            msg.textContent = e && e.message && e.message.length > 3 && !/abort|fetch|network|load/i.test(e.message) ? e.message : 'Changing an exercise needs the server on. You can skip it today instead.';
          });
      });
    });
  }
  document.querySelectorAll('.tskip').forEach(function (b) { b.addEventListener('click', function () { openSkip(b.closest('.ex')); }); });
  document.querySelectorAll('.tchange').forEach(function (b) { b.addEventListener('click', function () { openChange(b.closest('.ex')); }); });

  // ---------- local mode: finish, discard, and advice from sessions not yet synced ----------
  if (LOCAL) {
    var h = document.querySelector('h1 small'); if (h) h.textContent = new Date().toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' });
    var out = jget('spotter:outbox', { workouts: [], water: [] });
    var mine = out.workouts.filter(function (w) { return w.uid === LOCAL.uid; });
    document.querySelectorAll('.ex').forEach(function (card) {
      var eid = card.dataset.eid, found = null;
      for (var i = mine.length - 1; i >= 0 && !found; i--) {
        var ss = mine[i].sets.filter(function (x) { return String(x.eid) === eid; });
        if (ss.length) found = { w: mine[i], sets: ss };
      }
      if (!found) return;
      var note = card.querySelector('.pending'), weighted = card.dataset.weighted === '1', kg = found.sets[0].kg;
      note.hidden = false;
      note.textContent = 'You did this on ' + new Date(found.w.finished).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' }) +
        ' and it has not synced yet: ' + (weighted ? kg + ' kg for ' : '') + found.sets.map(function (x) { return x.reps; }).join(', ') +
        '. The advice below is older than that. If every set reached ' + card.dataset.hi + ' with reps to spare, go up one step; otherwise repeat it.';
      if (weighted) card.querySelectorAll('.set[data-set]').forEach(function (row) {
        var sel = row.querySelector('.kg');
        if (sel && !row.querySelector('.reps').value) sel.value = kg;
      });
      loadout(card);
    });
    document.getElementById('lfinish').addEventListener('click', function () {
      var sets = [];
      var gone = skips();
      if (sess) Object.keys(sess.sets).forEach(function (k) { if (+sess.sets[k].reps > 0 && !gone[sess.sets[k].eid]) sets.push(sess.sets[k]); });
      if (!sets.length) { alert('Log at least one set before finishing.'); return; }
      var box = jget('spotter:outbox', {}) || {};
      box.workouts = box.workouts || []; box.water = box.water || []; box.levels = box.levels || [];
      box.workouts.push({ cid: sess.cid, uid: LOCAL.uid, day_idx: LOCAL.day_idx, day_name: LOCAL.day_name, bonus: LOCAL.bonus, place: LOCAL.place || 'home', items: LOCAL.items, skipped: skipList(),
        started: sess.started, finished: stamp(), warm: !!sess.warm, cool: !!sess.cool, sets: sets });
      if (!jset('spotter:outbox', box)) { alert('Could not save on this phone (storage is full or blocked). Keep this page open and try again.'); return; }
      try { localStorage.removeItem(LKEY); } catch (e) {}
      location.href = '/app?done=1';
    });
    document.getElementById('ldiscard').addEventListener('click', function () {
      if (!confirm('Discard this session and everything logged in it?')) return;
      try { localStorage.removeItem(LKEY); } catch (e) {}
      location.href = '/app';
    });
  }

  // ---------- keep the screen awake during a session (needs https; ignored where unsupported) ----------
  if (!DONE && navigator.wakeLock) {
    var lock = null;
    var wake = function () { if (document.visibilityState === 'visible') navigator.wakeLock.request('screen').then(function (l) { lock = l; }).catch(function () {}); };
    document.addEventListener('visibilitychange', wake);
    document.addEventListener('click', function once() { document.removeEventListener('click', once); wake(); });
  }

  // ---------- sound: the beep and its settings live in settings.js ----------
  var SET = window.SPOTTER_SET;
  function unlock() { SET.unlock(); }
  function beep(times) { SET.beep(times); }

  // ---------- timers: one floating bar, started from the exercise you are on ----------
  var bar = document.getElementById('tbar'), label = document.getElementById('tlabel'), clock = document.getElementById('tclock'), stopBtn = document.getElementById('tstop');
  var tick = null, onStop = null, activeBtn = null;
  function fmt(s) { s = Math.max(0, Math.round(s)); return Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2); }
  function clear(run) {
    clearInterval(tick); tick = null; SET.stopAlarm();
    if (activeBtn) { activeBtn.classList.remove('on'); activeBtn = null; }
    var f = onStop; onStop = null;
    if (run && f) f();
  }
  function open(btn, text) { clear(false); unlock(); activeBtn = btn; if (btn) btn.classList.add('on'); label.textContent = text; bar.hidden = false; bar.classList.remove('done'); }
  function finishBar(text) { clear(false); label.textContent = text; bar.classList.add('done'); SET.alarm(); }   // stays up, beeping as set, until Stop is pressed
  if (stopBtn) stopBtn.addEventListener('click', function () { clear(true); bar.hidden = true; });

  function countdown(btn, name, secs, sides) {
    var side = 1, gap = false, end = Date.now() + secs * 1000;
    open(btn, name + (sides > 1 ? ' · side 1 of 2' : ''));
    clock.textContent = fmt(secs);
    tick = setInterval(function () {
      var left = (end - Date.now()) / 1000;
      clock.textContent = fmt(left);
      if (left > 0) return;
      if (gap) { gap = false; side = 2; end = Date.now() + secs * 1000; label.textContent = name + ' · side 2 of 2'; beep(1); return; }
      if (side < sides) { gap = true; end = Date.now() + 5000; label.textContent = 'Switch sides'; beep(2); return; }
      clock.textContent = '0:00'; finishBar(name + ' done');
    }, 200);
  }
  document.querySelectorAll('.tstart').forEach(function (b) {
    b.addEventListener('click', function (e) {
      e.preventDefault(); e.stopPropagation();
      if (activeBtn === b) { clear(false); bar.hidden = true; return; }
      countdown(b, b.dataset.label, +b.dataset.secs, +b.dataset.sides);
    });
  });
  // pace beeps for moves done to a count ("8 slow"): choose how often, when to stop and which sound, then follow the rhythm
  var paceBox = null, paceBtn = null;
  function buildPace() {
    paceBox = document.createElement('div'); paceBox.id = 'pace'; paceBox.hidden = true;
    paceBox.innerHTML = '<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="pace-h"><h2 id="pace-h">Pace</h2><p class="muted small" id="pace-for"></p>' +
      '<label for="pace-every">A sound every (seconds)</label><input type="number" id="pace-every" min="1" max="10" step="0.5" inputmode="decimal">' +
      '<label for="pace-stop">Stop after</label><select id="pace-stop"></select>' +
      '<label for="pace-sound">Sound</label><select id="pace-sound">' + SET.soundOptions() + '</select>' +
      '<button type="button" class="btn" id="pace-go">Start</button><button type="button" class="btn ghost" id="pace-cancel">Cancel</button></div>';
    document.body.appendChild(paceBox);
    paceBox.querySelector('#pace-sound').addEventListener('change', function (e) { unlock(); SET.play(e.target.value, 1); });
    paceBox.querySelector('#pace-cancel').addEventListener('click', function () { paceBox.hidden = true; });
    paceBox.addEventListener('click', function (e) { if (e.target === paceBox) paceBox.hidden = true; });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') paceBox.hidden = true; });
    paceBox.querySelector('#pace-go').addEventListener('click', function () {
      var s = SET.get(), every = Math.max(1, Math.min(10, +paceBox.querySelector('#pace-every').value || 3)), stop = paceBox.querySelector('#pace-stop').value, sound = paceBox.querySelector('#pace-sound').value;
      s.pace = { every: every, stop: stop, sound: sound }; SET.set(s);
      paceBox.hidden = true;
      runPace(paceBtn, every, stop, sound);
    });
  }
  function runPace(btn, every, stop, sound) {
    var name = btn.dataset.label, count = parseInt(btn.dataset.dose, 10) || 0, n = 0, t0 = Date.now();
    var beats = stop === 'count' ? count : 0, secs = /^\d+$/.test(stop) ? +stop : 0;
    open(btn, name); clock.textContent = '0:00';
    function hit() { n++; SET.play(sound, 1); label.textContent = name + ' · ' + n + (beats ? ' of ' + beats : ''); }
    hit();
    tick = setInterval(function () {
      var el = (Date.now() - t0) / 1000;
      clock.textContent = fmt(el);
      if (secs && el >= secs) { clear(false); label.textContent = name + ' done'; bar.classList.add('done'); SET.play(null, 2); return; }
      if (el >= n * every) {
        if (beats && n >= beats) { clear(false); label.textContent = name + ' done'; bar.classList.add('done'); SET.play(null, 2); return; }
        hit();
      }
    }, 50);
  }
  document.querySelectorAll('.pace').forEach(function (b) {
    b.addEventListener('click', function (e) {
      e.preventDefault(); e.stopPropagation();
      if (activeBtn === b) { clear(false); bar.hidden = true; return; }
      if (!paceBox) buildPace();
      var p = SET.get().pace || {}, count = parseInt(b.dataset.dose, 10) || 0, sel = paceBox.querySelector('#pace-stop');
      paceBtn = b; unlock();
      paceBox.querySelector('#pace-for').textContent = b.dataset.label + ': ' + b.dataset.dose + '. Move on each sound.';
      sel.innerHTML = (count ? '<option value="count">' + count + ' sounds (one for each)</option>' : '') +
        '<option value="30">30 seconds</option><option value="60">1 minute</option><option value="120">2 minutes</option><option value="0">When I press Stop</option>';
      sel.value = p.stop === 'count' && !count ? '0' : (p.stop || 'count'); if (!sel.value) sel.value = '0';
      paceBox.querySelector('#pace-every').value = p.every || 3;
      paceBox.querySelector('#pace-sound').value = p.sound || 'tick';
      paceBox.hidden = false; paceBox.querySelector('#pace-every').focus();
    });
  });
  // stopwatch for held exercises: counts up, beeps at the bottom and top of the target, fills in the seconds on stop
  document.querySelectorAll('.watch').forEach(function (b) {
    b.addEventListener('click', function () {
      if (activeBtn === b) { clear(true); bar.hidden = true; return; }
      var row = b.closest('.set'), card = b.closest('.ex'), lo = +card.dataset.lo, hi = +card.dataset.hi, t0 = Date.now(), hitLo = false, hitHi = false;
      var mins = card.dataset.unit === 'min', goal = mins ? (parseInt(card.dataset.target, 10) || lo) : 0;
      if (mins) { lo = Math.round(goal * 30); hi = goal * 60; }   // cardio is timed in minutes: one beep at half way, two at the target
      open(b, b.dataset.label + (mins ? ' · aim for ' + goal + ' min' : ' · aim for ' + lo + '-' + hi + ' s'));
      b.textContent = 'Stop';
      onStop = function () {
        b.textContent = 'Start';
        row.querySelector('.reps').value = Math.max(1, Math.round((Date.now() - t0) / (mins ? 60000 : 1000)));
        paint(card, row); send(card, row);
      };
      clock.textContent = '0:00';
      tick = setInterval(function () {
        var s = (Date.now() - t0) / 1000;
        clock.textContent = fmt(s);
        if (!hitLo && s >= lo) { hitLo = true; beep(1); }
        if (!hitHi && s >= hi) { hitHi = true; beep(2); bar.classList.add('done'); }
      }, 200);
    });
  });
})();
