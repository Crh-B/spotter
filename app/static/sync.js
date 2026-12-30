// Shared by every page: keeps the phone's offline copy fresh and sends anything recorded while the server was off.
(function () {
  var S = window.SPOTTER = window.SPOTTER || {};
  function jget(k, d) { try { var v = JSON.parse(localStorage.getItem(k)); return v === null ? d : v; } catch (e) { return d; } }
  function jset(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { return false; } }
  S.jget = jget; S.jset = jset;
  S.outbox = function () { var o = jget('spotter:outbox', null) || {}; return { workouts: o.workouts || [], water: o.water || [], levels: o.levels || [], metrics: o.metrics || [] }; };
  S.pack = function () { return jget('spotter:pack', null); };
  // 'Week 2 · Day 1 · Workout A' for the next session, worked out on the phone: the training week from the last sync,
  // moved on if its 7 days have passed, plus sessions still waiting to be sent. The server names it for good when it syncs.
  S.label = function (p, d) {
    if (d.bonus === 1 || d.bonus === true) return d.name;   // park sessions keep their own name
    var w = p.week || {}, no = w.no || 1, done = w.active ? (w.done || 0) : 0, tgt = w.target || 2;
    var t = new Date(), today = t.getFullYear() + '-' + ('0' + (t.getMonth() + 1)).slice(-2) + '-' + ('0' + t.getDate()).slice(-2);
    var mine = S.outbox().workouts.filter(function (x) { return x.uid === p.id; });
    if (w.active && w.end && today >= w.end && !w.paused) { no += 1; done = 0; mine = mine.filter(function (x) { return String(x.finished || '').slice(0, 10) >= w.end; }); }
    done += mine.length;
    return 'Week ' + no + ' · ' + (done < tgt ? 'Day ' + (done + 1) : 'Bonus day ' + (done - tgt + 1)) + ' · ' + d.name;
  };

  function fetchT(url, opts, ms) {
    opts = opts || {};
    if (window.AbortController) { var c = new AbortController(); opts.signal = c.signal; setTimeout(function () { c.abort(); }, ms || 6000); }
    opts.cache = 'no-store';
    return fetch(url, opts).then(function (r) { if (!r.ok) throw new Error('http ' + r.status); return r; });
  }

  // Keep a copy of each session page so it opens with the server off.
  S.cachePages = function (pack, force) {
    if (!window.caches || !pack) return Promise.resolve(false);
    if (!force && jget('spotter:pagesrev', '') === pack.rev) return Promise.resolve(true);
    return caches.open('spotter-pages').then(function (cache) {
      return Promise.all(pack.urls.map(function (u) {
        return fetchT(u, {}, 15000).then(function (r) { return cache.put(u, r); });
      })).then(function () {
        return cache.keys().then(function (keys) {
          return Promise.all(keys.map(function (k) {
            var path = new URL(k.url).pathname;
            if (path.indexOf('/offline/day/') === 0 && pack.urls.indexOf(path) < 0) return cache.delete(k);
          }));
        });
      }).then(function () {
        var want = pack.media || [];   // your own exercise clips
        return caches.open('spotter-media').then(function (mc) {
          return mc.keys().then(function (keys) {
            var have = keys.map(function (k) { var u = new URL(k.url); return u.pathname + u.search; });
            return Promise.all(keys.filter(function (k, i) { return want.indexOf(have[i]) < 0; }).map(function (k) { return mc.delete(k); }))
              .then(function () { return Promise.all(want.filter(function (u) { return have.indexOf(u) < 0; }).map(function (u) {
                return fetchT(u, {}, 60000).then(function (r) { return mc.put(u, r); });
              })); });
          });
        });
      }).then(function () { jset('spotter:pagesrev', pack.rev); return true; });
    }).catch(function () { return false; });
  };

  var running = null;
  S.sync = function () {
    if (running) return running;
    var out = S.outbox(), has = out.workouts.length > 0 || out.water.length > 0 || out.levels.length > 0 || out.metrics.length > 0;
    var req = has ? fetchT('/api/sync', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(out) }, 15000) : fetchT('/api/pack');
    running = req.then(function (r) { return r.json(); }).then(function (d) {
      var pack = has ? d.pack : d;
      if (has) {   // drop only what was sent; anything added meanwhile stays queued
        var sent = {}, now = S.outbox();
        out.workouts.forEach(function (w) { sent[w.cid] = 1; });
        var sentL = JSON.stringify(out.levels);
        jset('spotter:outbox', { workouts: now.workouts.filter(function (w) { return !sent[w.cid]; }), water: now.water.slice(out.water.length), metrics: now.metrics.slice(out.metrics.length),
                                 levels: JSON.stringify(now.levels) === sentL ? [] : now.levels });
        if (JSON.stringify(now.levels) === sentL) Object.keys(localStorage).forEach(function (k) { if (k.indexOf('spotter:lvl:') === 0) localStorage.removeItem(k); });
      }
      jset('spotter:pack', pack);
      return S.cachePages(pack).then(function (cached) { return { ok: true, uploaded: has, saved: has ? d.saved : 0, cached: cached }; });
    }).catch(function () { return { ok: false }; }).then(function (r) { running = null; return r; });
    return running;
  };

  // Starting straight from Home when skips are waiting (set in a preview today, or soreness carried over): go through the preview so they apply.
  document.addEventListener('submit', function (e) {
    var m = /\/workout\/start\/(\d+)$/.exec(e.target.action || ''), d = new Date(), today;
    if (!m || !S.uid || e.target.querySelector('[name=skipped]')) return;
    today = d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2);
    var sk = jget('spotter:skip:' + S.uid + ':' + m[1], null), sore = jget('spotter:sore:' + S.uid, null);
    if ((sk && sk.date === today && Object.keys(sk.items || {}).length) || (sore && sore.date < today)) { e.preventDefault(); location.href = '/offline/day/' + m[1] + '?preview=1'; }
  });

  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(function () {});

  if (S.server) {   // a normal page straight from the server: sync quietly in the background
    if (S.uid) jset('spotter:who', S.uid);
    S.sync().then(function (r) {
      if (r.ok && r.uploaded && r.saved && !window.LOCAL && location.pathname.indexOf('/workout/') !== 0) location.reload();
    });
  }
})();

// ---------- the menu (top left). It stays when the server is off and says which pages need it. ----------
(function () {
  var btn = document.getElementById('menu-btn'), menu = document.getElementById('menu');
  if (!btn || !menu) return;
  var note = menu.querySelector('#menu-note'), links = menu.querySelectorAll('a'), online = true;
  function mark(ok) {
    online = ok; note.hidden = ok;
    links.forEach(function (a) {
      if (!a.dataset.href) a.dataset.href = a.getAttribute('href');
      if (a.hasAttribute('data-srv')) { a.classList.toggle('off', !ok); a.setAttribute('aria-disabled', ok ? 'false' : 'true'); }
      if (a.dataset.off) a.setAttribute('href', ok ? a.dataset.href : a.dataset.off);
    });
  }
  function ping() {
    var done = false, t = setTimeout(function () { if (!done) { done = true; mark(false); } }, 2500);
    fetch('/api/ping', { cache: 'no-store' }).then(function (r) { if (done) return; done = true; clearTimeout(t); mark(r.ok); })
      .catch(function () { if (done) return; done = true; clearTimeout(t); mark(false); });
  }
  function open() { menu.hidden = false; btn.setAttribute('aria-expanded', 'true'); if (navigator.onLine === false) mark(false); ping(); }
  function close() { menu.hidden = true; btn.setAttribute('aria-expanded', 'false'); }
  btn.addEventListener('click', function () { if (menu.hidden) open(); else close(); });
  menu.addEventListener('click', function (e) {
    if (e.target === menu || e.target.id === 'menu-close') return close();
    var a = e.target.closest('a');
    if (!a) return;
    if (a.classList.contains('off')) { e.preventDefault(); note.hidden = false; return; }
    close();
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !menu.hidden) close(); });
  if ((window.SPOTTER && !window.SPOTTER.server) || (window.matchMedia && matchMedia('(min-width:1000px)').matches)) ping();   // the phone's own copy, or a wide screen where the menu is always showing
  var sw = document.getElementById('menu-switch');   // on the phone's own copy, Switch person picks from the people kept on it
  if (sw && window.SPOTTER && !window.SPOTTER.server) sw.addEventListener('click', function (e) {
    e.preventDefault(); try { localStorage.setItem('spotter:who', 'null'); } catch (err) {} location.href = '/app';
  });
})();
