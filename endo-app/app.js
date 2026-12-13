{
/* ───────────────────────── data ───────────────────────── */
const KEY = 'bloom.v1';
const CATS = [
  { id: 'sleep',  label: 'Sleep',        color: 'var(--sleep)' },
  { id: 'water',  label: 'Water',        color: 'var(--water)' },
  { id: 'diet',   label: 'Diet',         color: 'var(--diet)' },
  { id: 'ground', label: 'Grounding',    color: 'var(--ground)' },
  { id: 'pelvic', label: 'Pelvic floor', color: 'var(--pelvic)' },
  { id: 'meds',   label: 'Meds',         color: 'var(--meds)' },
];
const GROUNDING = [
  { id: 'g54321', name: '5-4-3-2-1 senses', how: 'Name 5 things you see, 4 you can touch, 3 you hear, 2 you smell, 1 you taste.' },
  { id: 'gbox',   name: 'Box breathing',    how: 'In 4 · hold 4 · out 4 · hold 4. Repeat for 2–4 minutes.' },
  { id: 'gscan',  name: 'Body scan',        how: 'Slowly move attention from toes to head, softening each area. 5–10 min.' },
  { id: 'gearth', name: 'Feet on the earth', how: 'Stand or sit barefoot on grass, sand or the floor and notice the contact.' },
  { id: 'gcold',  name: 'Cool water reset', how: 'Run cool water over wrists or hold something cold for 30 seconds.' },
  { id: 'gwalk',  name: 'Gentle mindful walk', how: 'A slow 10-minute walk, noticing each step.' },
];
const PELVIC = [
  { id: 'pbreath', name: 'Diaphragmatic breathing', how: 'Lying down, breathe into your belly and let the pelvic floor drop and widen on each inhale.' },
  { id: 'pchild',  name: "Child's pose",           how: 'Knees wide, hips back, arms forward. Breathe into your lower back for 1–2 minutes.' },
  { id: 'pbaby',   name: 'Happy baby',             how: 'On your back, hold feet or shins, knees wide, gently rock side to side.' },
  { id: 'psquat',  name: 'Supported deep squat',   how: 'Feet wide, heels on a rolled towel if needed, hold a chair. Breathe low.' },
  { id: 'pdrop',   name: 'Pelvic floor drops',     how: 'The opposite of a kegel: on the exhale, gently let the pelvic floor release and lengthen.' },
  { id: 'pwall',   name: 'Legs up the wall',       how: 'Lie with legs resting up a wall for 5–10 minutes, a pillow under your hips.' },
  { id: 'pheat',   name: 'Heat + rest',            how: 'Heat pack on the lower belly or back for 15–20 minutes while you breathe slowly.' },
];
const TRIGGERS = ['Gluten', 'Dairy', 'Caffeine', 'Alcohol', 'Red meat', 'Added sugar', 'Fried food', 'Soy'];
const GOODS = ['Leafy greens', 'Oily fish', 'Berries', 'Turmeric / ginger', 'Whole grains', 'Nuts & seeds'];
const MEALS = ['Breakfast', 'Lunch', 'Dinner', 'Snacks'];
const ROOM_COLORS = ['#f5c400', '#ffb4a6', '#9ed9f0', '#b9e4a8', '#d8b8f0', '#ffd27a'];

const blank = () => ({ rooms: [], meds: [], settings: { sleepGoal: 8, waterGoal: 8, myName: '' }, days: {} });
let S;
try { S = Object.assign(blank(), JSON.parse(localStorage.getItem(KEY) || '{}')); } catch { S = blank(); }
S.settings = Object.assign(blank().settings, S.settings);
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch {} };

/* ───────────────────────── helpers ───────────────────────── */
const $ = s => document.querySelector(s);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const uid = () => Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);
const pad = n => String(n).padStart(2, '0');
const ymd = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const parse = s => { const [y, m, d] = s.split('-').map(Number); return new Date(y, m - 1, d); };
const todayStr = () => ymd(new Date());
const addDays = (s, n) => { const d = parse(s); d.setDate(d.getDate() + n); return ymd(d); };
function toast(msg) { const t = $('#toast'); t.textContent = msg; t.classList.add('show'); clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.remove('show'), 2600); }

function day(s, create) {
  let d = S.days[s];
  if (!d && create) d = S.days[s] = {};
  d = d || {};
  d.sleep ??= { hours: '', quality: '' }; d.water ??= 0;
  d.diet ??= { meals: {}, triggers: [], goods: [] };
  d.ground ??= []; d.pelvic ??= []; d.meds ??= []; d.pain ??= null; d.notes ??= '';
  return d;
}
// progress 0..1 per category
function progress(s) {
  const d = S.days[s]; if (!d) return Object.fromEntries(CATS.map(c => [c.id, 0]));
  const dd = day(s);
  const meals = Object.values(dd.diet.meals).filter(v => v && v.trim()).length;
  return {
    sleep: dd.sleep.hours ? Math.min(1, dd.sleep.hours / S.settings.sleepGoal) : 0,
    water: Math.min(1, dd.water / S.settings.waterGoal),
    diet: Math.min(1, meals / 3),
    ground: dd.ground.length ? 1 : 0,
    pelvic: dd.pelvic.length ? 1 : 0,
    meds: S.meds.length ? dd.meds.filter(id => S.meds.some(m => m.id === id)).length / S.meds.length : 0,
  };
}

/* ───────────────────────── routing ───────────────────────── */
const VIEWS = ['today', 'calendar', 'rooms', 'setup'];
let cur = todayStr();
let month = (() => { const d = new Date(); return new Date(d.getFullYear(), d.getMonth(), 1); })();
function route() {
  const v = VIEWS.includes(location.hash.slice(1)) ? location.hash.slice(1) : 'today';
  VIEWS.forEach(x => { $('#v-' + x).hidden = x !== v; });
  document.querySelectorAll('.tabs a').forEach(a => a.dataset.view === v ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
  ({ today: renderToday, calendar: renderCal, rooms: renderRooms, setup: renderSetup })[v]();
  window.scrollTo(0, 0);
}
addEventListener('hashchange', route);

/* ───────────────────────── TODAY ───────────────────────── */
function renderToday() {
  const d = day(cur);
  const t = todayStr();
  const date = parse(cur);
  $('#dayTitle').textContent = cur === t ? 'Today' : cur === addDays(t, -1) ? 'Yesterday' : date.toLocaleDateString(undefined, { weekday: 'long' });
  $('#daySub').textContent = date.toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' });
  $('#nextDay').disabled = cur >= t;

  const p = progress(cur);
  $('#ringRow').innerHTML = CATS.map(c => `<a class="ring" href="#card-${c.id}">${c.label}<div class="bar"><i style="width:${Math.round(p[c.id] * 100)}%;background:${c.color}"></i></div></a>`).join('');

  const head = id => { const c = CATS.find(x => x.id === id); return `<h2><span class="dot" style="background:${c.color}"></span>${c.label}</h2>`; };
  const checks = (list, sel, cat) => `<ul class="checks">${list.map(x => `<li><label><input type="checkbox" data-cat="${cat}" value="${x.id}" ${sel.includes(x.id) ? 'checked' : ''}><div><b>${esc(x.name)}</b><span>${esc(x.how)}</span></div></label></li>`).join('')}</ul>`;

  $('#dayCards').innerHTML = `
  <div class="card" id="card-sleep">${head('sleep')}
    <div class="two">
      <label class="field">Hours slept<input type="number" id="sleepHours" min="0" max="24" step="0.5" value="${esc(d.sleep.hours)}" placeholder="${S.settings.sleepGoal}"></label>
      <label class="field">How was it?<select id="sleepQ">${['', 'Restful', 'Okay', 'Broken', 'Pain woke me', 'Barely slept'].map(q => `<option ${q === d.sleep.quality ? 'selected' : ''} value="${q}">${q || 'Choose…'}</option>`).join('')}</select></label>
    </div>
    <p class="muted small">Goal: ${S.settings.sleepGoal} hours.</p>
  </div>

  <div class="card" id="card-water">${head('water')}
    <div class="big">${d.water}<span class="muted" style="font-size:18px"> / ${S.settings.waterGoal} glasses</span></div>
    <div class="glasses">${Array.from({ length: Math.max(S.settings.waterGoal, d.water) }, (_, i) => `<button class="glass ${i < d.water ? 'full' : ''}" data-glass="${i}" aria-label="${i + 1} glasses"></button>`).join('')}</div>
    <div class="btn-row"><button class="btn" id="waterMinus">− 1</button><button class="btn primary" id="waterPlus">+ 1 glass</button></div>
  </div>

  <div class="card" id="card-diet">${head('diet')}
    ${MEALS.map(m => `<label class="field">${m}<input data-meal="${m}" value="${esc(d.diet.meals[m] || '')}" placeholder="What did you eat?"></label>`).join('')}
    <p class="small"><b>Possible triggers today</b></p>
    <div class="pill-set">${TRIGGERS.map(x => `<button class="pill trigger" data-trig="${x}" aria-pressed="${d.diet.triggers.includes(x)}">${x}</button>`).join('')}</div>
    <p class="small" style="margin-top:12px"><b>Anti-inflammatory wins</b></p>
    <div class="pill-set">${GOODS.map(x => `<button class="pill" data-good="${x}" aria-pressed="${d.diet.goods.includes(x)}">${x}</button>`).join('')}</div>
  </div>

  <div class="card" id="card-ground">${head('ground')}${checks(GROUNDING, d.ground, 'ground')}</div>
  <div class="card" id="card-pelvic">${head('pelvic')}${checks(PELVIC, d.pelvic, 'pelvic')}
    <p class="muted small">Stop anything that increases pain. A pelvic health physio can tailor these for you.</p></div>

  <div class="card" id="card-meds">${head('meds')}
    ${S.meds.length ? `<ul class="checks">${S.meds.map(m => `<li><label><input type="checkbox" data-cat="meds" value="${m.id}" ${d.meds.includes(m.id) ? 'checked' : ''}><div><b>${esc(m.name)}</b><span>${esc([m.dose, m.time].filter(Boolean).join(' · '))}</span></div></label></li>`).join('')}</ul>`
      : `<p class="muted">No meds added yet.</p><a class="btn" href="#setup">Add your meds</a>`}
  </div>

  <div class="card">
    <h2>Pain &amp; notes</h2>
    <p class="small"><b>Pain level</b> (0 = none, 10 = worst)</p>
    <div class="scale">${Array.from({ length: 11 }, (_, i) => `<button data-pain="${i}" aria-pressed="${d.pain === i}">${i}</button>`).join('')}</div>
    <label class="field" style="margin-top:12px">Notes<textarea id="notes" placeholder="Symptoms, cycle day, flares, wins…">${esc(d.notes)}</textarea></label>
  </div>`;
}

function updateDay(fn) { const d = day(cur, true); fn(d); save(); }
$('#dayCards').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.id === 'waterPlus') updateDay(d => d.water++);
  else if (b.id === 'waterMinus') updateDay(d => d.water = Math.max(0, d.water - 1));
  else if (b.dataset.glass) updateDay(d => { const n = +b.dataset.glass + 1; d.water = d.water === n ? n - 1 : n; });
  else if (b.dataset.trig) updateDay(d => toggle(d.diet.triggers, b.dataset.trig));
  else if (b.dataset.good) updateDay(d => toggle(d.diet.goods, b.dataset.good));
  else if (b.dataset.pain) updateDay(d => { const n = +b.dataset.pain; d.pain = d.pain === n ? null : n; });
  else return;
  renderToday();
});
$('#dayCards').addEventListener('change', e => {
  const t = e.target;
  if (t.dataset.cat) { updateDay(d => toggle(d[t.dataset.cat], t.value, t.checked)); renderToday(); }
  else if (t.id === 'sleepHours') { updateDay(d => d.sleep.hours = t.value === '' ? '' : +t.value); renderToday(); }
  else if (t.id === 'sleepQ') updateDay(d => d.sleep.quality = t.value);
  else if (t.dataset.meal) { updateDay(d => d.diet.meals[t.dataset.meal] = t.value); renderRingsOnly(); }
});
$('#dayCards').addEventListener('input', e => { if (e.target.id === 'notes') updateDay(d => d.notes = e.target.value); });
function renderRingsOnly() { const p = progress(cur); document.querySelectorAll('#ringRow .ring i').forEach((i, k) => i.style.width = Math.round(p[CATS[k].id] * 100) + '%'); }
function toggle(arr, v, on) { const i = arr.indexOf(v); if (on === undefined) on = i < 0; if (on && i < 0) arr.push(v); if (!on && i >= 0) arr.splice(i, 1); }
$('#prevDay').onclick = () => { cur = addDays(cur, -1); renderToday(); };
$('#nextDay').onclick = () => { if (cur < todayStr()) { cur = addDays(cur, 1); renderToday(); } };

/* ───────────────────────── CALENDAR ───────────────────────── */
function renderCal() {
  $('#monthTitle').textContent = month.toLocaleDateString(undefined, { month: 'long', year: 'numeric' });
  $('#legend').innerHTML = CATS.map(c => `<span><i class="dot" style="background:${c.color}"></i>${c.label}</span>`).join('') + '<span style="color:var(--coral);font-weight:700">• pain level</span>';
  const first = new Date(month); const start = new Date(first); start.setDate(1 - ((first.getDay() + 6) % 7)); // Monday start
  const t = todayStr();
  const dows = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map(x => `<div class="dow">${x}</div>`).join('');
  let cells = '';
  for (let i = 0; i < 42; i++) {
    const d = new Date(start); d.setDate(start.getDate() + i); const s = ymd(d);
    if (i >= 35 && d.getMonth() !== month.getMonth()) break;
    const p = progress(s); const pain = S.days[s]?.pain;
    cells += `<button data-day="${s}" class="${d.getMonth() !== month.getMonth() ? 'out' : ''} ${s === t ? 'today' : ''} ${s > t ? 'future' : ''}" ${s > t ? 'disabled' : ''} aria-label="${d.toDateString()}">
      <span class="num">${d.getDate()}</span>
      ${pain != null ? `<span class="pain">${pain}/10</span>` : ''}
      <span class="segs">${CATS.map(c => `<i style="${p[c.id] >= 1 ? `background:${c.color}` : p[c.id] > 0 ? `background:${c.color};opacity:.4` : ''}"></i>`).join('')}</span>
    </button>`;
  }
  $('#cal').innerHTML = dows + cells;

  // month stats
  const days = []; const d = new Date(month);
  while (d.getMonth() === month.getMonth() && ymd(d) <= t) { days.push(ymd(d)); d.setDate(d.getDate() + 1); }
  const n = days.length || 1;
  const pains = days.map(s => S.days[s]?.pain).filter(v => v != null);
  const trig = {}; days.forEach(s => (S.days[s]?.diet?.triggers || []).forEach(x => trig[x] = (trig[x] || 0) + 1));
  const topTrig = Object.entries(trig).sort((a, b) => b[1] - a[1]).slice(0, 3);
  $('#monthStats').innerHTML = `<h2>This month so far</h2><div class="stats">
    ${CATS.map(c => { const done = days.filter(s => progress(s)[c.id] >= 1).length; return `<div class="stat"><span class="muted small">${c.label} goal met</span><b>${done}<span class="muted small"> / ${days.length} days</span></b><div class="bar"><i style="width:${done / n * 100}%;background:${c.color}"></i></div></div>`; }).join('')}
    <div class="stat"><span class="muted small">Average pain</span><b>${pains.length ? (pains.reduce((a, b) => a + b, 0) / pains.length).toFixed(1) : '–'}</b><span class="muted small">${pains.length} ${pains.length === 1 ? "day" : "days"} logged</span></div>
    <div class="stat"><span class="muted small">Most frequent triggers</span><b style="font-size:16px">${topTrig.length ? topTrig.map(([k, v]) => `${esc(k)} ×${v}`).join(', ') : '–'}</b></div>
  </div>`;
}
$('#cal').addEventListener('click', e => { const b = e.target.closest('[data-day]'); if (!b) return; cur = b.dataset.day; location.hash = 'today'; });
$('#prevMonth').onclick = () => { month.setMonth(month.getMonth() - 1); renderCal(); };
$('#nextMonth').onclick = () => { month.setMonth(month.getMonth() + 1); renderCal(); };

/* ───────────────────────── ROOMS ───────────────────────── */
const meetUrl = r => r.link || `https://meet.jit.si/Bloom-${r.slug}`;
function renderRooms() {
  $('#roomList').innerHTML = S.rooms.length ? S.rooms.map((r, i) => `
    <div class="card room">
      <div class="room-top">
        <div class="avatar" style="background:${ROOM_COLORS[i % ROOM_COLORS.length]}">${esc(r.name.trim()[0]?.toUpperCase() || '?')}</div>
        <div><h2 style="margin:0">${esc(r.name)}</h2><span class="live">Always open · ${r.members.length} ${r.members.length === 1 ? 'person' : 'people'}</span></div>
      </div>
      <div class="chips">${r.members.map(m => `<span class="chip">${esc(m.name || m.email || m.phone)}</span>`).join('') || '<span class="muted small">No one added yet</span>'}</div>
      <div class="btn-row"><button class="btn primary" data-open="${r.id}">Open meet</button><button class="btn" data-edit="${r.id}">Edit</button><button class="btn danger" data-del="${r.id}" aria-label="Delete ${esc(r.name)}">Delete</button></div>
    </div>`).join('')
    : `<div class="empty"><h2>No rooms yet</h2><p class="muted">Make one for family, one for close friends, one just for your partner or your mum — whoever you want on a hard day.</p><button class="btn primary" data-new>Create your first room</button></div>`;
}
$('#roomList').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.open) openMeet(S.rooms.find(r => r.id === b.dataset.open));
  else if (b.dataset.edit) editRoom(S.rooms.find(r => r.id === b.dataset.edit));
  else if (b.dataset.del) { const r = S.rooms.find(x => x.id === b.dataset.del); if (b.dataset.sure) { S.rooms = S.rooms.filter(x => x !== r); save(); renderRooms(); toast('Room deleted'); } else { b.dataset.sure = 1; b.textContent = 'Tap again to delete'; } }
  else if ('new' in b.dataset) editRoom();
});
$('#newRoom').onclick = () => editRoom();

let editing = null;
const memberRow = (m = {}) => `<div class="member"><input placeholder="Name" value="${esc(m.name)}" data-f="name"><input type="email" placeholder="Email" value="${esc(m.email)}" data-f="email"><input type="tel" placeholder="Phone" value="${esc(m.phone)}" data-f="phone"><button type="button" class="icon-btn" data-rm aria-label="Remove person" style="font-size:20px">×</button></div>`;
function editRoom(r) {
  editing = r || null;
  $('#roomDlgTitle').textContent = r ? 'Edit room' : 'New room';
  $('#roomName').value = r?.name || '';
  $('#roomLink').value = r?.link || '';
  $('#memberRows').innerHTML = (r?.members.length ? r.members : [{}]).map(memberRow).join('');
  $('#roomDlg').showModal();
}
$('#addMember').onclick = () => $('#memberRows').insertAdjacentHTML('beforeend', memberRow());
$('#memberRows').addEventListener('click', e => { if (e.target.closest('[data-rm]')) e.target.closest('.member').remove(); });
$('#cancelRoom').onclick = () => $('#roomDlg').close();
$('#roomForm').addEventListener('submit', e => {
  e.preventDefault();
  const members = [...document.querySelectorAll('#memberRows .member')].map(row => Object.fromEntries([...row.querySelectorAll('input')].map(i => [i.dataset.f, i.value.trim()]))).filter(m => m.name || m.email || m.phone);
  const data = { name: $('#roomName').value.trim(), link: $('#roomLink').value.trim(), members };
  if (editing) Object.assign(editing, data);
  else S.rooms.push({ id: uid(), slug: uid() + uid(), ...data });
  save(); $('#roomDlg').close(); renderRooms(); toast(editing ? 'Room updated' : 'Room created');
});

function inviteText(r, url) {
  const me = S.settings.myName || 'I';
  return `${me === 'I' ? "I'm" : me + ' is'} in our "${r.name}" room right now and would love to see you 💛\n\nJoin here: ${url}\n\n(Sent from Bloom)`;
}
function openMeet(r) {
  const url = meetUrl(r);
  const emails = r.members.map(m => m.email).filter(Boolean);
  const phones = r.members.map(m => m.phone).filter(Boolean);
  const subject = `Join me: ${r.name} room`;
  const body = inviteText(r, url);
  const mailto = `mailto:${emails.join(",")}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
  const sms = `sms:${phones.map(p => p.replace(/[^\d+]/g, '')).join(',')}${/iPhone|iPad/.test(navigator.userAgent) ? '&' : '?'}body=${encodeURIComponent(body)}`;

  // 1. open the call in a new tab
  const w = window.open(url, '_blank');
  if (w) w.opener = null;
  // 2. fire the invite to everyone in the room (email draft pre-addressed to all of them)
  if (emails.length) location.href = mailto;
  else if (phones.length) location.href = sms;

  // 3. show the sheet with every other way to invite
  $('#meetTitle').textContent = `${r.name} is open`;
  $('#meetSub').textContent = w ? 'Your call opened in a new tab.' : 'Tap "Join call" to enter the room.';
  $('#meetLink').textContent = url;
  const wa = phones.length === 1 ? `https://wa.me/${phones[0].replace(/\D/g, '')}?text=${encodeURIComponent(body)}` : `https://wa.me/?text=${encodeURIComponent(body)}`;
  $('#inviteBtns').innerHTML = [
    `<a class="btn primary" href="${esc(url)}" target="_blank" rel="noopener">Join call</a>`,
    emails.length ? `<a class="btn" href="${esc(mailto)}">Email all (${emails.length})</a>` : '',
    phones.length ? `<a class="btn" href="${esc(sms)}">Text all (${phones.length})</a>` : '',
    `<a class="btn" href="${esc(wa)}" target="_blank" rel="noopener">WhatsApp</a>`,
    navigator.share ? `<button class="btn" id="shareInv">Share…</button>` : '',
    `<button class="btn" id="icsInv">Calendar invite (.ics)</button>`,
  ].join('');
  $('#inviteNote').textContent = emails.length
    ? `An email to ${emails.length === 1 ? 'them' : `all ${emails.length} people`} is ready in your mail app — just hit send.`
    : phones.length ? 'A text to everyone is ready in your messages app — just hit send.'
    : 'Add emails or phone numbers to this room so invites go out automatically.';
  $('#shareInv') && ($('#shareInv').onclick = () => navigator.share({ title: subject, text: body, url }).catch(() => {}));
  $('#icsInv').onclick = () => downloadIcs(r, url, emails, body);
  $('#copyLink').onclick = () => navigator.clipboard?.writeText(body).then(() => toast('Invite copied'), () => toast('Copy failed — select the link instead'));
  $('#meetDlg').showModal();
}
$('#closeMeet').onclick = () => $('#meetDlg').close();

function downloadIcs(r, url, emails, body) {
  const now = new Date(); const end = new Date(now.getTime() + 60 * 60 * 1000);
  const f = d => d.toISOString().replace(/[-:]/g, '').replace(/\.\d+/, '');
  const icsEsc = s => s.replace(/\\/g, '\\\\').replace(/\n/g, '\\n').replace(/[,;]/g, m => '\\' + m);
  const ics = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Bloom//EN', 'METHOD:REQUEST', 'BEGIN:VEVENT',
    `UID:${uid()}@bloom`, `DTSTAMP:${f(now)}`, `DTSTART:${f(now)}`, `DTEND:${f(end)}`,
    `SUMMARY:${icsEsc(r.name + ' room')}`, `DESCRIPTION:${icsEsc(body)}`, `LOCATION:${icsEsc(url)}`, `URL:${url}`,
    ...emails.map(e => `ATTENDEE;CN=${e};RSVP=TRUE:mailto:${e}`), 'END:VEVENT', 'END:VCALENDAR'].join('\r\n');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([ics], { type: 'text/calendar' }));
  a.download = `${r.name.replace(/\W+/g, '-')}-invite.ics`; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

/* ───────────────────────── SETUP ───────────────────────── */
function renderSetup() {
  $('#sleepGoal').value = S.settings.sleepGoal;
  $('#waterGoal').value = S.settings.waterGoal;
  $('#myName').value = S.settings.myName;
  $('#medList').innerHTML = S.meds.map(m => `<li><span><b>${esc(m.name)}</b> <span class="muted small">${esc([m.dose, m.time].filter(Boolean).join(' · '))}</span></span><button class="btn danger" data-delmed="${m.id}">Remove</button></li>`).join('') || '<li class="muted">No meds yet</li>';
}
$('#sleepGoal').onchange = e => { S.settings.sleepGoal = +e.target.value || 8; save(); };
$('#waterGoal').onchange = e => { S.settings.waterGoal = +e.target.value || 8; save(); };
$('#myName').onchange = e => { S.settings.myName = e.target.value.trim(); save(); };
$('#medForm').addEventListener('submit', e => {
  e.preventDefault();
  S.meds.push({ id: uid(), name: $('#medName').value.trim(), dose: $('#medDose').value.trim(), time: $('#medTime').value });
  save(); e.target.reset(); renderSetup(); toast('Med added');
});
$('#medList').addEventListener('click', e => { const b = e.target.closest('[data-delmed]'); if (b) { S.meds = S.meds.filter(m => m.id !== b.dataset.delmed); save(); renderSetup(); } });
$('#exportBtn').onclick = () => {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(S, null, 2)], { type: 'application/json' }));
  a.download = `bloom-backup-${todayStr()}.json`; a.click();
};
$('#importFile').onchange = async e => {
  try { const data = JSON.parse(await e.target.files[0].text()); if (!data.days) throw 0; S = Object.assign(blank(), data); save(); renderSetup(); toast('Backup restored'); }
  catch { toast("That file isn't a Bloom backup"); }
};

/* ───────────────────────── boot ───────────────────────── */
route();
if ('serviceWorker' in navigator && location.protocol.startsWith('http')) navigator.serviceWorker.register('sw.js').catch(() => {});
}
