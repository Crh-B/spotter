// The kit screens: a grid of icon tiles, each opening to its own small form. Used by first-time setup and by the Kit page.
// KitEditor(root, state, { part: 'home' | 'park' | 'room', onChange }) draws one part and keeps `state` up to date.
(function () {
  function svg(body) { return '<svg viewBox="0 0 48 48" width="44" height="44" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + body + '</svg>'; }
  var ICON = {
    barbell: svg('<path d="M1 24h46"/><rect x="6" y="15" width="3" height="18" rx="1.2"/><rect x="10" y="18" width="2.5" height="12" rx="1"/><rect x="39" y="15" width="3" height="18" rx="1.2"/><rect x="35.5" y="18" width="2.5" height="12" rx="1"/>'),
    ez: svg('<path d="M4 24h9l4-4 5 8 4-8 5 8 4-4h9"/><rect x="7" y="16" width="4" height="16" rx="1.5"/><rect x="37" y="16" width="4" height="16" rx="1.5"/>'),
    dumbbell: svg('<path d="M19 24h10"/><rect x="14" y="13" width="5" height="22" rx="1.8"/><rect x="29" y="13" width="5" height="22" rx="1.8"/><path d="M11 18v12M37 18v12"/>'),
    fixed_db: svg('<path d="M17 24h14"/><path d="M7 18l4-3h4l2 3v12l-2 3h-4l-4-3z"/><path d="M41 18l-4-3h-4l-2 3v12l2 3h4l4-3z"/>'),
    plates: svg('<circle cx="24" cy="24" r="17"/><circle cx="24" cy="24" r="11"/><circle cx="24" cy="24" r="3"/>'),
    kettlebell: svg('<path d="M17 23V12c0-8 14-8 14 0v11"/><circle cx="24" cy="32" r="11"/>'),
    bench: svg('<path d="M6 30h20l14-14"/><path d="M10 30v10M24 30v10M6 40h8M20 40h8"/><path d="M33 23l5 17"/>'),
    rack: svg('<path d="M12 6v36M36 6v36M7 42h10M31 42h10"/><path d="M12 16h4M36 16h-4"/><path d="M5 14h38"/><path d="M12 30h8M36 30h-8"/>'),
    bands: svg('<path d="M10 14c0-6 28-6 28 0s-28 14-28 20 28 6 28 0"/><path d="M10 14c0 6 28 14 28 20"/>'),
    pullup_home: svg('<path d="M8 8v32M40 8v32"/><path d="M8 12h32"/><path d="M20 12v6M28 12v6"/><circle cx="24" cy="24" r="4"/><path d="M24 28v8"/>'),
    dips_home: svg('<path d="M10 40V18h10M38 40V18H28"/><path d="M6 40h8M34 40h8"/><circle cx="24" cy="12" r="4"/><path d="M24 16v12"/>'),
    roller: svg('<ellipse cx="12" cy="24" rx="5" ry="11"/><path d="M12 13h24M12 35h24"/><path d="M36 13c7 0 7 22 0 22"/><path d="M20 18v12M27 18v12"/>'),
    pullup_park: svg('<path d="M8 6v36M40 6v36"/><path d="M8 12h32"/><path d="M4 42h8M36 42h8"/>'),
    dips_park: svg('<path d="M10 42V16h10M38 42V16H28"/><path d="M6 42h8M34 42h8"/>'),
    park_kb: svg('<path d="M24 4v40M16 44h16"/><path d="M19 20c-2-6 12-6 10 0"/><circle cx="24" cy="27" r="8"/>'),
    park_squat: svg('<path d="M8 42h32M12 42V10M12 14h14"/><path d="M26 10v8"/><path d="M12 30h10l6 12"/><rect x="30" y="34" width="10" height="8" rx="1"/>'),
    park_knee: svg('<path d="M16 6v36M10 42h12"/><path d="M16 14h16M16 22h12"/><path d="M32 10v8"/><circle cx="28" cy="30" r="3"/><path d="M28 33l6 5"/>'),
    park_situp: svg('<path d="M6 38l32-14"/><path d="M12 36v6M34 26v16M8 42h8M30 42h8"/><path d="M36 22h6v6"/>'),
    park_runner: svg('<path d="M24 8v34M14 42h20"/><path d="M24 14l-10 8M24 14l10 8"/><path d="M24 28l-9 10M24 28l9 10"/><path d="M11 40h8M29 40h8"/>'),
    park_armbike: svg('<path d="M24 26v16M16 42h16"/><circle cx="24" cy="18" r="9"/><path d="M24 18l7-5M24 18l-7 5"/><path d="M31 13h5M12 23h5"/>'),
    park_spinner: svg('<path d="M24 28v14M16 42h16"/><circle cx="24" cy="18" r="13"/><circle cx="24" cy="18" r="2"/><path d="M24 5v6M24 25v6M11 18h6M31 18h6"/>'),
    bicycle: svg('<circle cx="11" cy="32" r="8"/><circle cx="37" cy="32" r="8"/><path d="M11 32l8-14h12l6 14M19 18l8 14M17 14h6M31 18l-2-5h5"/>'),
    machine: svg('<rect x="8" y="6" width="10" height="36" rx="2"/><path d="M10 14h6M10 20h6M10 26h6M10 32h6"/><path d="M18 12h14l8 10"/><path d="M26 42V30h12v12M22 42h20"/>'),
    cable: svg('<path d="M12 4v40M6 44h12"/><circle cx="12" cy="10" r="3"/><path d="M12 10l22 16"/><path d="M30 22l8 8"/><rect x="8" y="24" width="8" height="14" rx="1.5"/>'),
    treadmill: svg('<path d="M4 40l30-6M4 44h34l6-4"/><path d="M34 34l4-20h6"/><circle cx="18" cy="12" r="4"/><path d="M18 16l-2 10 6 4M16 26l-6 6M14 20l8 2"/>'),
    gbike: svg('<circle cx="16" cy="34" r="9"/><path d="M16 34l10-16h8M26 18l-3-6h-6M34 18v-6h6M28 44h14M36 44V24"/>'),
    rower: svg('<path d="M4 40h40M8 40v-6h8"/><path d="M36 40V26l6-4"/><circle cx="22" cy="18" r="4"/><path d="M20 22l-4 12h10M22 26l14 2"/>'),
    stairs: svg('<path d="M4 42h10v-8h10v-8h10v-8h10"/><path d="M4 42h40"/><path d="M38 8v8"/>'),
    park_balance: svg('<path d="M6 8h36M8 8v34M40 8v34M4 42h8M36 42h8"/><path d="M16 8v22M32 8v22"/><rect x="13" y="30" width="22" height="4" rx="1"/>')
  };
  // rows: lists you add to. f = [key, label, unit, placeholder]
  var LISTS = {
    barbell: { name: 'Straight bars', one: 'bar', f: [['length', 'Length', 'cm', '150'], ['weight', 'Weight', 'kg', '10']], help: 'The long bars for bench press, squats and rows. Weigh the bar on a bathroom scale if it is not marked.' },
    ez: { name: 'EZ curl bars', one: 'bar', f: [['length', 'Length', 'cm', '120'], ['weight', 'Weight', 'kg', '5']], help: 'The short bar with a zigzag grip, for curls and triceps work.' },
    dumbbell: { name: 'Dumbbell handles', one: 'handle', f: [['weight', 'Weight of one empty handle', 'kg', '2'], ['count', 'How many handles', '', '2'], ['max_plate', 'Biggest plate that fits', 'kg', '5']], help: 'Short bars you load with plates. Two handles are needed for exercises that use a pair. "Biggest plate that fits" stops the app suggesting 20 kg plates on a dumbbell.' },
    fixed_db: { name: 'Fixed dumbbells', one: 'dumbbell weight', f: [['weight', 'Weight of one', 'kg', '8'], ['count', 'How many of that weight', '', '2']], help: 'Dumbbells with a set weight that cannot be changed. Add one row per weight. Two of the same weight make a pair.' },
    plates: { name: 'Weight plates', one: 'plate size', f: [['weight', 'Weight of one plate', 'kg', '5'], ['count', 'How many', '', '4']], help: 'One row per plate size. Count every plate of that size, not pairs.' },
    kettlebell: { name: 'Kettlebells', one: 'kettlebell', f: [['weight', 'Weight', 'kg', '12'], ['count', 'How many', '', '1']], help: 'One row per weight.' }
  };
  var SIMPLE = { bands: ['Resistance bands', 'Loop or tube bands, any strength.'], pullup_home: ['Pull-up bar', 'A bar at home you can hang from: doorway, wall or part of your rack.'],
    dips_home: ['Dip bars', 'Parallel bars at home, or dip handles on your rack.'], roller: ['Foam roller', 'Used in warm-ups and cool-downs.'], bicycle: ['Bicycle', 'For bike rides as cardio.'] };
  var PARK = [['pullup_park', 'Pull-up bar'], ['dips_park', 'Dip bars'], ['park_kb', 'Kettlebells on rails'], ['park_squat', 'Squat machine'], ['park_knee', 'Knee-raise station'], ['park_situp', 'Sit-up bench'],
    ['park_runner', 'Cross-trainer'], ['park_armbike', 'Arm bike'], ['park_spinner', 'Tai chi spinner'], ['park_balance', 'Balance board']];
  var HOME = ['barbell', 'ez', 'plates', 'dumbbell', 'fixed_db', 'kettlebell', 'bench', 'rack', 'bands', 'pullup_home', 'dips_home', 'roller', 'bicycle'];
  // [key, label, icon]
  var GYM = [['gym_rack', 'Squat rack', 'rack'], ['gym_bench', 'Benches', 'bench'], ['gym_barbell', 'Barbells and plates', 'barbell'], ['gym_db', 'Dumbbell rack', 'fixed_db'], ['gym_kb', 'Kettlebells', 'kettlebell'],
    ['gym_cables', 'Cable columns', 'cable'], ['gym_pulldown', 'Lat pulldown', 'cable'], ['gym_row', 'Seated cable row', 'cable'], ['gym_chest_press', 'Chest press', 'machine'], ['gym_pec_deck', 'Pec deck', 'machine'],
    ['gym_shoulder_press', 'Shoulder press', 'machine'], ['gym_leg_press', 'Leg press', 'machine'], ['gym_leg_ext', 'Leg extension', 'machine'], ['gym_leg_curl', 'Leg curl', 'machine'], ['gym_hip', 'Hip abduction', 'machine'],
    ['gym_back_ext', 'Back extension bench', 'bench'], ['gym_pullup', 'Pull-up bar', 'pullup_park'], ['gym_dips', 'Dip bars', 'dips_park'],
    ['gym_treadmill', 'Treadmill', 'treadmill'], ['gym_bike', 'Exercise bike', 'gbike'], ['gym_rower', 'Rowing machine', 'rower'], ['gym_xtrainer', 'Cross-trainer', 'park_runner'], ['gym_stairs', 'Stair climber', 'stairs']];
  GYM.forEach(function (g) { ICON[g[0]] = ICON[g[2]]; });

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function n(v) { var x = parseFloat(String(v).replace(',', '.')); return isFinite(x) ? x : null; }
  function kg(v) { return v == null ? '' : String(Math.round(v * 100) / 100); }

  ICON.body = svg('<circle cx="24" cy="9" r="5"/><path d="M24 14v16M24 18l-11 6M24 18l11 6M24 30l-8 14M24 30l8 14"/>');
  window.KIT_ICONS = ICON;
  window.KitEditor = function (root, state, opts) {
    opts = opts || {};
    var open = null;
    function rows(key) { return key === 'plates' ? state.plates : state.bars.filter(function (b) { return b.kind === key; }); }
    function ok(key, r) { return n(r.weight) > 0; }
    function summary(key) {
      if (LISTS[key]) {
        var rs = rows(key).filter(function (r) { return ok(key, r); });
        if (!rs.length) return ['Not added', false];
        if (key === 'plates') return [rs.map(function (r) { return (n(r.count) || 1) + ' × ' + kg(n(r.weight)) + ' kg'; }).join(', '), true];
        if (key === 'barbell' || key === 'ez') return [rs.map(function (r) { return (r.length ? r.length + ' cm, ' : '') + kg(n(r.weight)) + ' kg'; }).join(' · '), true];
        return [rs.map(function (r) { return ((n(r.count) || 1) > 1 ? (n(r.count) || 1) + ' × ' : '') + kg(n(r.weight)) + ' kg'; }).join(', '), true];
      }
      if (key === 'bench') return [!state.gear.bench ? 'Not added' : state.bench.adjust ? 'Adjustable' + (state.bench.positions ? ', ' + state.bench.positions + ' positions' : '') : 'Flat only', !!state.gear.bench];
      if (key === 'rack') return [!state.gear.rack ? 'Not added' : state.gear.safeties ? 'With safety bars' : 'No safety bars', !!state.gear.rack];
      return [state.gear[key] ? 'Have it' : 'Not added', !!state.gear[key]];
    }
    function tile(key, name, simple) {
      var s = summary(key), isOpen = open === key;
      return '<div class="tile kit ' + (s[1] ? 'plan' : 'todo') + (isOpen ? ' open' : '') + '" data-key="' + key + '">' +
        '<button type="button" class="kit-top" data-act="' + (simple ? 'toggle' : 'open') + '" aria-expanded="' + isOpen + '"' + (simple ? ' aria-pressed="' + s[1] + '"' : '') + '>' +
        '<span class="kit-ico">' + ICON[key] + (s[1] ? '<i class="tick"></i>' : '') + '</span><b>' + esc(name) + '</b><span class="state small">' + esc(s[0]) + '</span></button>' +
        (isOpen ? '<div class="kit-body">' + body(key) + '<button type="button" class="btn ghost sm" data-act="close">Done</button></div>' : '') + '</div>';
    }
    function yesno(name, val, label) {
      return '<div class="kit-q"><span>' + label + '</span><span class="seg">' + [['1', 'Yes'], ['', 'No']].map(function (o) {
        return '<button type="button" data-act="set" data-name="' + name + '" data-val="' + o[0] + '" class="' + ((!!val) === (o[0] === '1') ? 'on' : '') + '">' + o[1] + '</button>'; }).join('') + '</span></div>';
    }
    function field(label, name, val, unit, ph) {
      return '<label>' + label + '<span class="unitbox"><input inputmode="decimal" data-name="' + name + '" value="' + esc(val == null ? '' : val) + '" placeholder="' + (ph || '') + '">' + (unit ? '<i>' + unit + '</i>' : '') + '</span></label>';
    }
    function body(key) {
      var L = LISTS[key], h = '';
      if (L) {
        h += '<p class="muted small">' + L.help + '</p>';
        rows(key).forEach(function (r, i) {
          h += '<div class="kit-row" data-i="' + i + '">' + L.f.map(function (f) {
            return '<label>' + f[1] + '<span class="unitbox"><input inputmode="decimal" data-f="' + f[0] + '" value="' + esc(r[f[0]] == null ? '' : kg(n(r[f[0]])) || r[f[0]]) + '" placeholder="' + f[3] + '">' + (f[2] ? '<i>' + f[2] + '</i>' : '') + '</span></label>'; }).join('') +
            '<button type="button" class="btn ghost sm" data-act="del" aria-label="Remove this ' + L.one + '">Remove</button></div>';
        });
        h += '<button type="button" class="btn sm" data-act="add">Add a' + (/^[aeiou]/.test(L.one) ? 'n ' : ' ') + L.one + '</button> ';
        if (key === 'barbell' && rows(key).filter(function (r) { return ok(key, r); }).length > 1)
          h += yesno('short_bar', state.short_bar, 'Use the lighter bar for lifts done away from the rack (rows, deadlifts, overhead press)?');
        return h;
      }
      if (key === 'bench') {
        var b = state.bench;
        h += yesno('gear.bench', state.gear.bench, 'Do you have a bench?');
        if (state.gear.bench) {
          h += yesno('bench.adjust', b.adjust, 'Does the backrest tilt?');
          if (b.adjust) {
            h += '<div class="kit-row three">' + field('How many positions', 'bench.positions', b.positions, '', '9') + field('Lowest angle', 'bench.min', b.min, '°', '0') + field('Highest angle', 'bench.max', b.max, '°', '90') + '</div>' +
              '<p class="muted small">Count every notch the backrest locks into, flat included. Flat is 0° and bolt upright is 90°. From those three numbers the app works out which notch to use for each exercise:</p>' +
              '<div class="kit-row three">' + field('Low incline (30°)', 'bench.n30', b.n30, 'notch') + field('Halfway (45°)', 'bench.n45', b.n45, 'notch') + field('Upright', 'bench.n90', b.n90, 'notch') + '</div>' +
              '<p class="muted small">Correct a notch here if the app guessed wrong: notches are often closer together near flat. A phone level app on the backrest shows the real angle.</p>';
          } else h += '<p class="muted small">Incline exercises are left out. Seated ones are done sitting on the end without back support.</p>';
        }
        return h;
      }
      if (key === 'rack') {
        h += yesno('gear.rack', state.gear.rack, 'Do you have a rack or stands that hold the bar for bench press and squats?');
        if (state.gear.rack) h += yesno('gear.safeties', state.gear.safeties, 'Does it have safety bars that would catch a failed rep?') + '<p class="muted small">With safety bars set up and tested, the app lets you push bench and squat closer to your limit.</p>';
        return h;
      }
      return '';
    }
    function draw() {
      var h = '';
      if (opts.part === 'home') {
        h = '<div class="exgrid kitgrid">' + HOME.map(function (k) { return tile(k, LISTS[k] ? LISTS[k].name : SIMPLE[k] ? SIMPLE[k][0] : k === 'bench' ? 'Bench' : 'Rack', !!SIMPLE[k]); }).join('') + '</div>' +
          '<p class="muted small">Tap a tile to add it. Bands, pull-up bar, dip bars and foam roller switch on and off with one tap. Nothing here is required: with no kit at all you get a bodyweight plan.</p>';
      } else if (opts.part === 'park') {
        h = '<div class="exgrid kitgrid">' + PARK.map(function (p) { return tile(p[0], p[1], true); }).join('') + '</div>' +
          '<p class="muted small">Tap what your park or outdoor gym has. Leave it all off if there is none nearby. With anything ticked, Park becomes one of the places you can choose when you start a session.</p>';
      } else if (opts.part === 'gym') {
        h = '<div class="exgrid kitgrid">' + GYM.map(function (p) { return tile(p[0], p[1], true); }).join('') + '</div>' +
          '<p class="muted small">Tap what your gym has. Gym workouts are built only from what is ticked. Weights are assumed to be a 20 kg bar with plates down to 1.25 kg, dumbbells from 1 to 40 kg and machines in 5 kg steps: if yours differ, choose "Other weight" during a session.</p>';
      } else {
        h = '<div class="kit-row three">' + field('Width', 'space.w', state.space.w, 'm', '2.5') + field('Length', 'space.l', state.space.l, 'm', '3') + '</div>' +
          yesno('space.open', state.space.open, 'Is there a more open space elsewhere, such as a living room, for moves that need no fixed kit?') +
          '<p class="muted small">The room your bench, rack and weights live in. The Ideas page uses it to judge what fits. Leave it empty to skip.</p>';
      }
      root.innerHTML = h;
      if (opts.onChange) opts.onChange(state);
    }
    function setPath(path, val) {
      var p = path.split('.'), o = state;
      while (p.length > 1) o = o[p.shift()];
      o[p[0]] = val;
    }
    function notches() {   // which notch is nearest each angle, assuming the notches are evenly spaced
      var b = state.bench, c = n(b.positions), lo = n(b.min), hi = n(b.max);
      if (!(c >= 2) || lo == null || hi == null || hi <= lo) return;
      [30, 45, 90].forEach(function (a) {
        var best = null, gap = 1e9;
        for (var i = 1; i <= c; i++) { var ang = lo + (hi - lo) * (i - 1) / (c - 1), g = Math.abs(ang - a); if (g < gap - 1e-9) { gap = g; best = i; } }
        b['n' + a] = gap <= 13 ? best : null;
      });
    }
    root.addEventListener('click', function (e) {
      var btn = e.target.closest('[data-act]'); if (!btn || !root.contains(btn)) return;
      var t = btn.closest('.tile'), key = t ? t.dataset.key : null, act = btn.dataset.act;
      if (act === 'open') {
        open = open === key ? null : key;
        if (open && LISTS[key] && !rows(key).length) addRow(key);
      } else if (act === 'close') open = null;
      else if (act === 'toggle') state.gear[key] = !state.gear[key];
      else if (act === 'add') addRow(key);
      else if (act === 'del') {
        var r = rows(key)[+btn.closest('.kit-row').dataset.i];
        if (key === 'plates') state.plates.splice(state.plates.indexOf(r), 1); else state.bars.splice(state.bars.indexOf(r), 1);
      } else if (act === 'set') {
        setPath(btn.dataset.name, btn.dataset.val === '1');
        if (btn.dataset.name === 'gear.bench' && state.gear.bench && state.bench.adjust == null) state.bench.adjust = true;
      }
      draw();
      if (act === 'open' && open) { var el = root.querySelector('.tile.open'); if (el) { el.scrollIntoView({ block: 'nearest' }); var first = el.querySelector('input'); if (first && !first.value) first.focus(); } }
      if (act === 'add') { var ins = root.querySelectorAll('.tile.open .kit-row:last-of-type input'); if (ins.length) ins[0].focus(); }
    });
    function addRow(key) {
      if (key === 'plates') state.plates.push({ weight: '', count: '' });
      else state.bars.push({ kind: key, length: '', weight: '', count: key === 'dumbbell' ? 2 : key === 'fixed_db' ? 2 : 1, max_plate: '' });
    }
    root.addEventListener('input', function (e) {
      var i = e.target; if (i.tagName !== 'INPUT') return;
      var t = i.closest('.tile'), key = t ? t.dataset.key : null;
      if (i.dataset.f) {
        rows(key)[+i.closest('.kit-row').dataset.i][i.dataset.f] = i.value;
      } else if (i.dataset.name) {
        setPath(i.dataset.name, i.value === '' ? null : n(i.value));
        if (/^bench\.(positions|min|max)$/.test(i.dataset.name)) {
          notches();
          [30, 45, 90].forEach(function (a) { var el = root.querySelector('[data-name="bench.n' + a + '"]'); if (el) el.value = state.bench['n' + a] == null ? '' : state.bench['n' + a]; });
        }
      }
      if (t) {   // keep the tile's one-line summary in step without redrawing (which would lose the cursor)
        var s = summary(key); t.querySelector('.state').textContent = s[0];
        t.classList.toggle('plan', s[1]); t.classList.toggle('todo', !s[1]);
      }
      if (opts.onChange) opts.onChange(state);
    });
    draw();
    return { redraw: draw };
  };
})();
