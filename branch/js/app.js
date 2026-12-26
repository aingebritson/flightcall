// The county app. Every page loads this file and data/app.json (built by
// scripts/build_app_data.py, which documents its short keys). <body data-page>
// says which page to draw. Files are identical in every county folder: the
// county comes from the URL and its name from ../counties.json.
{
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);

  const params = new URLSearchParams(location.search);
  const page = document.body.dataset.page;
  const slug = location.pathname.replace(/[^/]*$/, '').split('/').filter(Boolean).pop() || '';
  const app = $('#app');

  let countyName = slug.replace(/(^|-)([a-z])/g, (m, dash, ch) => (dash ? ' ' : '') + ch.toUpperCase());
  let birds = [], hotspots = [];
  const birdByCode = {}, hotspotById = {};

  /* ---------- Weeks: 48 a year, four a month, as in eBird bar charts ---------- */

  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July',
    'August', 'September', 'October', 'November', 'December'];
  const MONTH_DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  const WEEK_STARTS = [1, 8, 15, 22];

  const weekOf = (month, day) => month * 4 + Math.min(3, Math.floor((day - 1) / 7));
  const today = weekOf(new Date().getMonth(), new Date().getDate());

  const weekLabel = w => {
    const month = w >> 2, part = w % 4, start = WEEK_STARTS[part];
    return `${MONTHS[month]} ${start}–${part < 3 ? start + 6 : MONTH_DAYS[month]}`;
  };
  const shortWeek = w => weekLabel(w).replace(/^(\w{3})\w*/, '$1');

  // "May 8-14" in the data -> week index, or -1
  const parseWeek = text => {
    const [month, days] = (text || '').split(' ');
    const m = MONTHS.indexOf(month), day = parseInt(days, 10);
    return m < 0 || !day ? -1 : weekOf(m, day);
  };

  // The marked week travels between pages as ?week=1..48
  const weekParam = parseInt(params.get('week'), 10);
  let week = weekParam >= 1 && weekParam <= 48 ? weekParam - 1 : today;

  /* ---------- Shared pieces ---------- */

  const KINDS = { summer: 'Summer', winter: 'Winter', passage: 'Passing through', year: 'All year', rare: 'Scarce or rare' };
  const SCALE_NOTE = 'Bars are scaled to each bird’s own peak';
  const MOST_YEARS = 6;

  // Frequencies are stored as hundredths of a percent
  const percent = f => {
    const p = f / 100;
    if (p >= .95) return `${Math.round(p)}%`;
    if (p >= .1) return `${p.toFixed(1)}%`;
    return p > 0 ? '<0.1%' : '0%';
  };
  const peakOf = bird => Math.max(...bird.f);

  // Not recorded in most years, so not something to go looking for
  const isRare = bird => bird.k === 'rare' && (bird.y ?? 0) < MOST_YEARS;

  const birdUrl = code => `species.html?code=${encodeURIComponent(code)}${week === today ? '' : `&week=${week + 1}`}`;
  const hotspotUrl = id => `hotspot-detail.html?locId=${encodeURIComponent(id)}`;

  // Keep the address in step with what is on screen, so Back and shared links work
  let urlTimer;
  const syncUrl = values => {
    clearTimeout(urlTimer);
    urlTimer = setTimeout(() => {
      const query = new URLSearchParams();
      for (const [key, value] of Object.entries(values)) if (value) query.set(key, value);
      history.replaceState(null, '', location.pathname + (query.size ? `?${query}` : ''));
    }, 250);
  };

  // A bird's year as 48 bars, the marked week drawn separately so it can be yellow
  const strip = (bird, marked) => {
    const peak = peakOf(bird) || 1;
    let bars = '', now = '';
    bird.f.forEach((f, i) => {
      if (!f) return;
      const height = Math.max(.7, f / peak * 20);
      const bar = `M${i + .1} ${(10 - height / 2).toFixed(1)}h.8v${height.toFixed(1)}h-.8z`;
      if (i === marked) now = bar; else bars += bar;
    });
    return `<span class="strip"><svg viewBox="0 0 48 20" preserveAspectRatio="none" aria-hidden="true"><path d="${bars}"/><path class="now" d="${now}"/></svg></span>`;
  };

  const birdRow = (bird, marked, value) =>
    `<a class="bird${isRare(bird) ? ' rare' : ''}" href="${esc(birdUrl(bird.c))}"><b>${esc(bird.n)}${isRare(bird) ? ' <small>rare</small>' : ''}</b>${strip(bird, marked)}<span>${value}</span></a>`;

  const axis = (valueLabel, control = '') => `<div class="axis"><span>${SCALE_NOTE}</span>
    <div class="year"><div class="months" aria-hidden="true">${MONTHS.map(m => `<span>${m[0]}<i>${m.slice(1, 3)}</i></span>`).join('')}</div>${control}</div>
    <span>${valueLabel}</span></div>`;

  const notice = (html, title = '') => {
    app.innerHTML = `<div class="notice">${title ? `<h1>${esc(title)}</h1>` : ''}${html}</div>`;
  };

  const setTitle = text => { document.title = `${text} | Flightcall`; };

  /* ---------- This week ---------- */

  const ARRIVE = ['arrival', 'spring_arrival', 'fall_arrival', 'winter_arrival'];
  const PEAK = ['peak', 'spring_peak', 'fall_peak', 'winter_peak'];
  const LEAVE = ['departure', 'spring_departure', 'fall_departure', 'winter_departure'];
  const AROUND_MIN = 200;       // "Also around" starts at 2% of checklists
  const AROUND_SHORT = 15;

  const eventWeeks = (bird, keys) => keys.map(k => parseWeek(bird.t[k])).filter(w => w >= 0);
  const byFrequency = w => (a, b) => b.f[w] - a.f[w];

  const birdsWithEvent = (keys, w) => birds
    .filter(b => b.k !== 'year' && b.k !== 'rare' && eventWeeks(b, keys).includes(w))
    .sort(byFrequency(w));

  const nextEvent = keys => {
    for (let i = 1; i < 48; i++) {
      const w = (week + i) % 48, found = birdsWithEvent(keys, w);
      if (found.length) return ` Next: <a href="${esc(birdUrl(found[0].c))}">${esc(found[0].n)}</a>, <span class="nb">${shortWeek(w)}</span>.`;
    }
    return '';
  };

  function thisWeek() {
    let showAll = false;
    const listed = new Set();
    const row = bird => birdRow(bird, week, percent(bird.f[week]));

    const section = (title, keys, emptyText) => {
      const found = birdsWithEvent(keys, week);
      found.forEach(b => listed.add(b.c));
      return `<h2>${title}${found.length ? ` <span>${found.length}</span>` : ''}</h2>`
        + (found.map(row).join('') || `<p class="none">${emptyText}${nextEvent(keys)}</p>`);
    };

    const drawLists = () => {
      listed.clear();
      let html = section('Arriving', ARRIVE, 'Nothing new arrives this week.')
        + section('At peak', PEAK, 'Nothing peaks this week.')
        + section('Leaving', LEAVE, 'Nothing leaves this week.');
      const around = birds
        .filter(b => !listed.has(b.c) && b.f[week] >= AROUND_MIN && !isRare(b))
        .sort(byFrequency(week));
      const shown = showAll ? around : around.slice(0, AROUND_SHORT);
      html += `<h2>Also around <span>${around.length}</span></h2>${shown.map(row).join('')}`;
      if (shown.length < around.length) html += `<p class="more"><button class="btn" type="button" id="more">Show all ${around.length}</button></p>`;
      $('#lists').innerHTML = html;
    };

    app.innerHTML = `<div class="top"><h1 id="week" aria-live="polite"></h1>
        <button class="btn to-now" type="button" id="now">Back to this week</button>
        <button class="btn" type="button" id="prev" aria-label="Previous week"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M10 2L4 8l6 6"/></svg></button>
        <button class="btn" type="button" id="next" aria-label="Next week"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M6 2l6 6-6 6"/></svg></button></div>
      <div class="board"><div class="now-col"><i></i></div>
        ${axis('of<br>checklists', '<input class="scrub" id="scrub" type="range" min="0" max="47" aria-label="Week of the year"><i class="grip"><svg viewBox="0 0 12 8" aria-hidden="true"><path d="M4 1L1 4l3 3M8 1l3 3-3 3"/></svg></i>')}
        <div id="lists"></div></div>
      <p class="key">${SCALE_NOTE}</p>`;

    const scrub = $('#scrub');
    const setWeek = w => {
      week = (w + 48) % 48;
      $('.board').style.setProperty('--w', week);
      $('#week').textContent = weekLabel(week);
      scrub.value = week;
      scrub.setAttribute('aria-valuetext', weekLabel(week));
      $('#now').hidden = week === today;
      drawLists();
      syncUrl({ week: week === today ? '' : week + 1 });
    };
    $('#prev').onclick = () => setWeek(week - 1);
    $('#next').onclick = () => setWeek(week + 1);
    $('#now').onclick = () => { setWeek(today); scrub.focus({ preventScroll: true }); };
    scrub.oninput = () => setWeek(+scrub.value);
    $('#lists').onclick = e => { if (e.target.id === 'more') { showAll = true; drawLists(); } };
    setTitle(`${countyName} County birds this week`);
    setWeek(week);
  }

  /* ---------- Species list ---------- */

  function speciesList() {
    let query = params.get('q') || '';
    let kind = KINDS[params.get('kind')] ? params.get('kind') : 'all';
    let sort = params.get('sort') || 'guide';

    // Birds that never arrive go after those that do
    const firstWeek = bird => {
      if (bird.k === 'year') return 100;
      if (bird.k === 'rare') return 200;
      return eventWeeks(bird, bird.k === 'winter' ? ['winter_arrival', 'fall_arrival'] : ['arrival', 'spring_arrival', 'fall_arrival'])[0] ?? 150;
    };
    const sorts = {
      guide: () => 0,           // the data is already in field guide order
      arrival: (a, b) => firstWeek(a) - firstWeek(b),
      name: (a, b) => a.n.localeCompare(b.n),
    };
    if (!sorts[sort]) sort = 'guide';

    const drawList = () => {
      const found = birds
        .filter(b => (kind === 'all' || b.k === kind) && b.n.toLowerCase().includes(query.trim().toLowerCase()))
        .sort(sorts[sort]);
      $('#count').textContent = `${found.length === birds.length ? '' : `${found.length} of `}${birds.length} species`;
      $('#lists').innerHTML = found.map(b => birdRow(b, week, percent(peakOf(b)))).join('')
        || `<p class="none">${query ? `No species match “${esc(query)}”. Check the spelling${kind === 'all' ? '' : ', or choose All'}.` : 'No species of this kind here.'}</p>`;
      syncUrl({ q: query, kind: kind === 'all' ? '' : kind, sort: sort === 'guide' ? '' : sort });
    };

    app.innerHTML = `<div class="top"><h1>Species</h1></div>
      <div class="filters"><label class="field grow">Find a species<input id="search" type="search" value="${esc(query)}" autocomplete="off"></label>
        <label class="field">Sort by<select id="sort"><option value="guide">Field guide order</option><option value="arrival">Arrival date</option><option value="name">Name</option></select></label></div>
      <div class="kinds" role="group" aria-label="When it is here">${Object.entries({ all: 'All', ...KINDS }).map(([k, label]) => `<button type="button" data-kind="${k}" aria-pressed="${k === kind}">${label}</button>`).join('')}</div>
      <p class="count" id="count" role="status"></p>
      <div class="board" style="--w:${week}"><div class="now-col"><i></i></div>${axis('at its<br>peak')}<div id="lists" style="padding-top:8px"></div></div>
      <p class="key">${SCALE_NOTE}</p>`;
    $('#sort').value = sort;
    $('#sort').onchange = e => { sort = e.target.value; drawList(); };
    $('#search').oninput = e => { query = e.target.value; drawList(); };
    $$('.kinds button').forEach(button => {
      button.onclick = () => {
        kind = button.dataset.kind;
        $$('.kinds button').forEach(b => b.setAttribute('aria-pressed', b === button));
        drawList();
      };
    });
    setTitle(`${countyName} County species`);
    drawList();
  }

  /* ---------- One species ---------- */

  function describe(bird) {
    const t = bird.t;
    const on = key => `<b class="nb">${shortWeek(parseWeek(t[key]))}</b>`;
    // Leaves out any date the data lacks
    const season = (start, verbs) => {
      const parts = verbs.filter(([, key]) => parseWeek(t[key]) >= 0).map(([verb, key]) => `${verb} ${on(key)}`);
      return parts.length ? `${start} ${parts.length > 1 ? `${parts.slice(0, -1).join(', ')} and ${parts.at(-1)}` : parts[0]}.` : '';
    };
    if (bird.k === 'year') return 'Here all year.';
    const visit = (s, start, [arrives, leaves]) => season(start, [[arrives, `${s}_arrival`], ['peaks', `${s}_peak`], [leaves, `${s}_departure`]]);
    const visits = ['spring', 'fall'].filter(s => t[`${s}_peak`]);
    if (bird.k === 'passage') {
      return visits.length === 1
        ? `Reported mainly in ${visits[0]}. ${visit(visits[0], 'It', ['arrives', 'is gone after'])}`
        : ['Passes through twice.', ...visits.map(s => visit(s, `In ${s} it`, ['arrives', 'is gone after']))].join(' ');
    }
    if (bird.k === 'rare') {
      if (t.years_present === undefined) return 'Rare here, with too few records to give dates.';
      const window = `from ${t.presence_window_start} to ${t.presence_window_end}`;
      return isRare(bird)
        ? `Rare here: recorded in ${t.years_present} of the 10 years ${window}${t.last_year_observed ? `, most recently ${t.last_year_observed}` : ''}.`
        : `Scarce here: recorded in ${t.years_present === 10 ? 'each' : `${t.years_present}`} of the 10 years ${window}, but on few checklists.`;
    }
    // Here for a season, but quiet for part of it: both rises are worth knowing
    if (visits.length === 2) {
      const [first, second] = bird.k === 'winter' ? ['fall', 'spring'] : ['spring', 'fall'];
      return `Here for the ${bird.k}. ${visit(first, 'It', ['arrives', 'is harder to find after'])} ${visit(second, 'Numbers', ['rise again', 'drop after']).replace('peaks', 'peak')}`;
    }
    const prefix = bird.k === 'winter' ? 'winter_' : '';
    return `Here for the ${bird.k}. ${season('It', [['arrives', `${prefix}arrival`], ['peaks', `${prefix}peak`], ['leaves', `${prefix}departure`]])}`;
  }

  function drawChart(bird, selected) {
    const box = $('#chart');
    const width = box.clientWidth, small = width < 600;
    const height = small ? 200 : 270, base = height - 28, top = small ? 34 : 38;
    const step = width / 48, peak = peakOf(bird) || 1;
    const y = f => top + (base - top) * (1 - f / peak);

    let svg = `<rect x="${selected * step}" width="${step}" height="${base}" fill="var(--now-col)"/>`;
    bird.f.forEach((f, i) => {
      if (!f) return;
      const tall = Math.max(1.5, base - y(f));
      svg += `<rect x="${(i + .1) * step}" y="${base - tall}" width="${step * .8}" height="${tall}" fill="var(${i === selected ? '--now-bar' : '--bar'})"/>`;
    });
    svg += `<path d="M0 ${base}H${width}" stroke="var(--soft)"/>`;
    MONTHS.forEach((month, i) => {
      const x = i * 4 * step;
      svg += `<path d="M${x} ${base}v7" stroke="var(--soft)"/><text x="${x + 4}" y="${height - 8}" font-size="15" font-weight="500" fill="var(--ink)">${small ? month[0] : month.slice(0, 3)}</text>`;
    });
    if (bird.k !== 'year' && bird.k !== 'rare') {
      for (const w of eventWeeks(bird, PEAK)) {
        const anchor = w < 3 ? 'start' : w > 44 ? 'end' : 'middle';
        svg += `<text x="${(w + .5) * step}" y="${y(bird.f[w]) - 8}" text-anchor="${anchor}" font-size="15" font-weight="600" fill="var(--ink)">${percent(bird.f[w])}</text>`;
      }
    }
    box.innerHTML = `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Share of checklists reporting ${esc(bird.n)} in each week of the year. Highest: ${percent(peakOf(bird))}, ${weekLabel(bird.f.indexOf(peakOf(bird)))}.">${svg}</svg>`;
    $('#reading').innerHTML = `${weekLabel(selected)} <span>reported on ${percent(bird.f[selected])} of checklists</span>`;
  }

  function species() {
    // ?name= comes from switching counties, where the same bird can have another code
    const name = params.get('name');
    const bird = name ? birds.find(b => b.n === name) : birdByCode[params.get('code')];
    if (!bird) {
      setTitle('Species not found');
      return notice(`<p>${name ? `${esc(name)} has no records` : 'This bird has no records'} in ${esc(countyName)} County.</p><a class="btn" href="browse.html">See all species</a>`);
    }
    if (name) history.replaceState(null, '', birdUrl(bird.c));

    const place = ([id, permille, lift]) => `<a class="place bars" href="${esc(hotspotUrl(id))}"><b>${esc(hotspotById[id].n)}</b><i style="width:${permille / 10}%"></i><span>${percent(permille * 10)}</span><span>${lift ? `${lift}×` : ''}</span></a>`;
    app.innerHTML = `<div class="detail"><h1>${esc(bird.n)}</h1><p class="say">${describe(bird)}</p>
      <div class="chart"><p class="reading" id="reading"></p><div id="chart"></div></div>
      <h2>Where to look</h2>${bird.h.length
        ? `<div class="place bars head"><span></span><i></i><span>of checklists</span><span>against county average</span></div>${bird.h.map(place).join('')}`
        : '<p class="sub">No hotspot has enough records of this bird to rank.</p>'}</div>`;
    app.dataset.bird = bird.n;
    setTitle(`${bird.n} in ${countyName} County`);

    let selected = week;
    const select = w => { if (w !== selected) { selected = w; drawChart(bird, w); } };
    const chart = $('#chart');
    const point = e => {
      const box = chart.getBoundingClientRect();
      select(Math.max(0, Math.min(47, Math.floor((e.clientX - box.left) / box.width * 48))));
    };
    chart.onpointermove = chart.onpointerdown = point;
    chart.onpointerleave = e => { if (e.pointerType === 'mouse') select(week); };
    drawChart(bird, selected);

    let width = chart.clientWidth;
    addEventListener('resize', () => {
      if (chart.clientWidth !== width) { width = chart.clientWidth; drawChart(bird, selected); }
    });
  }

  /* ---------- Hotspots ---------- */

  function hotspotList() {
    let query = params.get('q') || '';
    let sort = params.get('sort') || 'checklists';
    const sorts = {
      checklists: (a, b) => b.l - a.l || b.s - a.s,
      species: (a, b) => b.s - a.s,
      name: (a, b) => a.n.localeCompare(b.n),
    };
    if (!sorts[sort]) sort = 'checklists';

    const drawList = () => {
      const found = hotspots.filter(h => h.n.toLowerCase().includes(query.trim().toLowerCase())).sort(sorts[sort]);
      $('#count').textContent = `${found.length === hotspots.length ? '' : `${found.length} of `}${hotspots.length} hotspots`;
      $('#lists').innerHTML = found.map(h => `<a class="place" href="${esc(hotspotUrl(h.i))}"><b>${esc(h.n)}</b><span>${h.s}</span><span>${h.l ? h.l.toLocaleString('en-US') : '–'}</span></a>`).join('')
        || `<p class="none">No hotspots match “${esc(query)}”.</p>`;
      syncUrl({ q: query, sort: sort === 'checklists' ? '' : sort });
    };

    app.innerHTML = `<div class="top"><h1>Hotspots</h1></div><div class="narrow">
      <div class="filters"><label class="field grow">Find a hotspot<input id="search" type="search" value="${esc(query)}" autocomplete="off"></label>
        <label class="field">Sort by<select id="sort"><option value="checklists">Most birded</option><option value="species">Most species</option><option value="name">Name</option></select></label></div>
      <p class="count" id="count" role="status"></p>
      <div class="place head"><span></span><span>species</span><span>checklists</span></div><div id="lists"></div></div>`;
    $('#sort').value = sort;
    $('#sort').onchange = e => { sort = e.target.value; drawList(); };
    $('#search').oninput = e => { query = e.target.value; drawList(); };
    setTitle(`${countyName} County hotspots`);
    drawList();
  }

  // The Markdown used in hotspot notes: headings, bullet lists, bold, paragraphs
  const markdown = text => {
    const inline = s => esc(s).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>');
    return text.trim().split(/\n\s*\n/).map(block => {
      if (/^#+\s/.test(block)) return `<h3>${inline(block.replace(/^#+\s*/, ''))}</h3>`;
      if (/^[-*]\s/.test(block)) return `<ul>${block.split('\n').map(line => `<li>${inline(line.replace(/^\s*[-*]\s+/, ''))}</li>`).join('')}</ul>`;
      return `<p>${inline(block)}</p>`;
    }).join('');
  };

  function visitInfo(info) {
    const facts = [['Hours', info.hours], ['Parking', info.parking], ['Fee', info.fee]].filter(([, value]) => value);
    const links = (info.links || []).filter(link => /^https?:\/\//i.test(link.url));
    // The notes repeat the section's own heading
    const notes = (info.howToBird || '').replace(/^\s*#+\s*how to bird here\s*\n/i, '');
    return `<div class="prose"><h2>How to bird here</h2>${notes ? markdown(notes) : ''}
      ${info.tips ? `<h3>Tips</h3><ul>${info.tips.map(tip => `<li>${esc(tip)}</li>`).join('')}</ul>` : ''}
      ${facts.length ? `<dl class="facts">${facts.map(([label, value]) => `<dt>${label}</dt><dd>${esc(value)}</dd>`).join('')}</dl>` : ''}
      ${links.length ? `<ul>${links.map(link => `<li><a href="${esc(link.url)}">${esc(link.label)}</a></li>`).join('')}</ul>` : ''}</div>`;
  }

  function hotspot() {
    const spot = hotspotById[params.get('locId')];
    if (!spot) {
      setTitle('Hotspot not found');
      return notice(`<p>This hotspot isn’t in ${esc(countyName)} County’s list.</p><a class="btn" href="hotspots.html">See all hotspots</a>`);
    }
    const birdList = (rows, unit) => rows.map(([code, value]) =>
      `<a class="place pair" href="${esc(birdUrl(code))}"><b>${esc(birdByCode[code].n)}</b><span>${value}${unit}</span></a>`).join('');
    const checklists = spot.l ? ` on ${spot.l.toLocaleString('en-US')} checklist${spot.l === 1 ? '' : 's'}` : '';

    app.innerHTML = `<div class="detail"><h1>${esc(spot.n)}</h1><p class="say">${spot.s} species recorded${checklists}.</p>
      <div class="acts"><a class="btn" href="https://www.google.com/maps/dir/?api=1&amp;destination=${spot.la},${spot.ln}">Directions</a>
        <a class="btn" href="https://ebird.org/hotspot/${esc(spot.i)}">Open in eBird</a></div>
      <div class="two"><section><h2>Better here than elsewhere</h2>${spot.a.length
        ? `<p class="sub">How much more often it’s reported here than across the county. Leaves out birds seen in fewer than ${MOST_YEARS} of the last 10 years.</p>${birdList(spot.a, '×')}`
        : `<p class="sub">${spot.l ? 'No regular bird stands out here with enough records.' : 'Not enough complete checklists yet.'}</p>`}</section>
      <section><h2>Seen most often</h2>${spot.m.length
        ? `<p class="sub">Share of checklists from this hotspot</p>${birdList(spot.m, '%')}`
        : '<p class="sub">Not enough complete checklists yet.</p>'}</section></div>
      ${spot.info ? visitInfo(spot.info) : ''}</div>`;
    setTitle(`${spot.n}, ${countyName} County`);
  }

  /* ---------- Start ---------- */

  const pages = { week: thisWeek, browse: speciesList, species, hotspots: hotspotList, hotspot };

  function fillCountyMenu(counties) {
    const menu = $('#county');
    const listed = counties.filter(c => c.status === 'live' || c.slug === slug);
    menu.innerHTML = listed.map(c => `<option value="${esc(c.slug)}">${esc(c.name)} County</option>`).join('');
    menu.value = slug;
    // Stay on the same kind of page, and on the same bird if one is open
    menu.onchange = () => {
      const file = { week: '', browse: 'browse.html', species: 'browse.html', hotspots: 'hotspots.html', hotspot: 'hotspots.html' }[page];
      const bird = app.dataset.bird;
      const query = new URLSearchParams();
      if (bird) query.set('name', bird);
      if ((bird || page === 'week') && week !== today) query.set('week', week + 1);
      location.href = `../${menu.value}/${bird ? 'species.html' : file}${query.size ? `?${query}` : ''}`;
    };
    // Coming back with the Back button can leave the menu on the other county
    addEventListener('pageshow', () => { menu.value = slug; });
  }

  async function getJson(url) {
    for (let attempt = 0; ; attempt++) {
      try {
        const response = await fetch(url);
        if (!response.ok) throw new Error(`${url}: ${response.status}`);
        return await response.json();
      } catch (error) {
        if (attempt === 2) throw error;
        await new Promise(resolve => setTimeout(resolve, 500 * 2 ** attempt));
      }
    }
  }

  async function start() {
    const loading = getJson('data/app.json');
    loading.catch(() => {});    // handled below, after the county's status is known
    try {
      const { counties } = await getJson('../counties.json');
      const county = counties.find(c => c.slug === slug);
      if (county) countyName = county.name;
      fillCountyMenu(counties);
      if (county && county.status !== 'live') {
        setTitle(`${countyName} County`);
        return notice('<p>This county is coming soon. Its bird data isn’t ready yet.</p><a class="btn" href="../">Pick another county</a>', `${countyName} County`);
      }
    } catch { /* the page still works without the county menu */ }

    try {
      ({ species: birds, hotspots } = await loading);
    } catch (error) {
      console.error(error);
      notice('<p>The bird data didn’t load. Check your connection and try again.</p><button class="btn" type="button" onclick="location.reload()">Try again</button>');
      return;
    }
    birds.forEach(b => { birdByCode[b.c] = b; });
    hotspots.forEach(h => { hotspotById[h.i] = h; });
    pages[page]();
  }

  start();
}
