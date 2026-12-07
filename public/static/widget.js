/* Tabi quote assistant: embeddable chat widget.
 *
 * Drop-in: <script src="https://YOUR-HOST/static/widget.js" defer></script>
 * Any element with [data-open-quote] opens it; add data-prefill="..." to send a message.
 *
 * Flow: free text -> /api/chat (LLM extracts + engine checks) -> ask only what's missing
 *       -> confirmation card (editable with buttons, no LLM) -> /api/confirm -> quote.
 */
(() => {
  const SCRIPT = document.currentScript;
  const API = SCRIPT ? new URL(SCRIPT.src).origin : location.origin;

  const css = document.createElement('link');
  css.rel = 'stylesheet';
  css.href = `${API}/static/widget.css`;
  document.head.appendChild(css);

  // ------------------------------------------------------------------ text --
  const T = {
    en: {
      launcher: 'Get a quote',
      title: 'Quote assistant',
      subtitle: 'Instant truckload pricing',
      placeholder: 'Describe your load, like an email…',
      hint: 'Enter to send · Shift + Enter for a new line',
      steps: ['Origin', 'Destination', 'Equipment', 'Quote'],
      welcome: `<b>Hi! I'll price your load in seconds.</b><br>Write it like you'd write an email. I need:
        <ul><li><b>Pickup</b> city</li><li><b>Delivery</b> city</li><li><b>Equipment</b>: Dry Van, Reefer or Flatbed</li><li><b>Extra services</b> if any (liftgate, hazmat…)</li></ul>
        <span class="tq-muted">e.g. “Reefer from Miami to Atlanta on Friday, with liftgate.”</span>`,
      useExample: 'Use an example',
      showLanes: 'Lanes we serve',
      example: 'Need a reefer from LA to Phoenix this Friday, team drivers please.',
      lanesIntro: 'These are the lanes on our rate card. Tap one to start:',
      gotIt: 'Got it',
      askBoth: 'Where does the load <b>pick up</b> and where does it <b>deliver</b>?',
      askOrigin: 'Where does it <b>pick up</b>? City and state, please.',
      askDest: 'And where is it <b>going</b>? City and state, please.',
      askEquip: 'Which <b>equipment</b> do you need? Here is the price for each:',
      ambiguous: (raw) => `You mentioned “${raw}”, but I need the trailer type to price it.`,
      fromPrice: 'from',
      laneNotServed: (o, d) => `I don't have a published rate for <b>${o} → ${d}</b> yet, so I won't guess a price.`,
      nearby: 'Lanes I can price right now:',
      custom: 'Request a custom quote',
      customDone: 'Noted. In production this request goes to a Tabi broker, who replies with a custom price for this lane.',
      confirmTitle: 'Let’s double-check before I price it',
      route: 'Route', equipment: 'Equipment', pickup: 'Pickup', services: 'Extra services',
      flexible: 'Not specified',
      none: 'None',
      tapToChange: 'Tap to change anything.',
      yes: 'Yes, get my quote',
      change: 'Change something',
      changeHelp: 'Sure, tell me what to change, e.g. “make it a flatbed” or “add hazmat”. You can also use the buttons above.',
      quoteTitle: 'Your quote',
      total: 'Total',
      validUntil: 'Valid until',
      lineHaul: 'Line haul',
      view: 'View full quote',
      pdf: 'Download PDF',
      book: 'Book this load',
      bookDone: 'Great choice! In production this creates the load and a Tabi broker confirms the truck. (Demo: nothing was booked.)',
      again: 'New quote',
      restart: 'Start over',
      newStart: 'Starting fresh. Tell me about your next load.',
      error: 'Something went wrong on my side. Please try again.',
      thinking: 'Reading your request…',
      hello: (n) => `Thanks, ${n}!`,
      teaser: 'Need a truckload price? Write it like an email and get a quote in seconds.',
      welcomeBack: 'Welcome back! Let’s pick up where you left off.',
      afterQuote: 'Want to change something? Just type it…',
      notices: {
        state_inferred: (p) => `You didn't write the state, so I assumed: ${p.place}.`,
        state_unknown: (p) => `I couldn't tell which state “${p.city}” is in.`,
        unpriced_request: (p) => `“${p.request}” isn't a service we price online. A broker will follow up on it.`,
        reverse_lane_only: (p) => `We only run the opposite direction (${p.lane}).`,
        equipment_ambiguous: () => null,
      },
    },
    es: {
      launcher: 'Cotiza aquí',
      title: 'Cotizador Tabi',
      subtitle: 'Precios de carga al instante',
      placeholder: 'Describe tu carga, como en un correo…',
      hint: 'Enter para enviar · Shift + Enter para nueva línea',
      steps: ['Origen', 'Destino', 'Equipo', 'Cotización'],
      welcome: `<b>¡Hola! Cotizo tu carga en segundos.</b><br>Escríbelo como un correo. Necesito:
        <ul><li>Ciudad de <b>recogida</b></li><li>Ciudad de <b>entrega</b></li><li><b>Equipo</b>: Dry Van, Reefer o Flatbed</li><li><b>Servicios extra</b> si aplica (liftgate, hazmat…)</li></ul>
        <span class="tq-muted">ej. “Reefer de Miami a Atlanta el viernes, con liftgate.”</span>`,
      useExample: 'Usar un ejemplo',
      showLanes: 'Rutas disponibles',
      example: 'Necesito un flatbed de Houston a Miami, la carga es hazmat.',
      lanesIntro: 'Estas son las rutas de nuestra tabla. Toca una para empezar:',
      gotIt: 'Entendido',
      askBoth: '¿Dónde se <b>recoge</b> la carga y a dónde se <b>entrega</b>?',
      askOrigin: '¿Dónde se <b>recoge</b>? Ciudad y estado, por favor.',
      askDest: '¿Y a dónde <b>va</b>? Ciudad y estado, por favor.',
      askEquip: '¿Qué <b>equipo</b> necesitas? Este es el precio de cada uno:',
      ambiguous: (raw) => `Mencionaste “${raw}”, pero necesito el tipo de remolque para cotizar.`,
      fromPrice: 'desde',
      laneNotServed: (o, d) => `Aún no tengo tarifa publicada para <b>${o} → ${d}</b>, así que no voy a adivinar un precio.`,
      nearby: 'Rutas que sí puedo cotizar ahora:',
      custom: 'Pedir cotización personalizada',
      customDone: 'Listo. En producción esta solicitud llega a un broker de Tabi, que responde con un precio para esta ruta.',
      confirmTitle: 'Revisemos antes de cotizar',
      route: 'Ruta', equipment: 'Equipo', pickup: 'Recogida', services: 'Servicios extra',
      flexible: 'Sin especificar',
      none: 'Ninguno',
      tapToChange: 'Toca para cambiar lo que quieras.',
      yes: 'Sí, dame la cotización',
      change: 'Cambiar algo',
      changeHelp: 'Claro, dime qué cambiar, ej. “mejor un flatbed” o “agrega hazmat”. También puedes usar los botones de arriba.',
      quoteTitle: 'Tu cotización',
      total: 'Total',
      validUntil: 'Válida hasta',
      lineHaul: 'Flete',
      view: 'Ver cotización completa',
      pdf: 'Descargar PDF',
      book: 'Reservar esta carga',
      bookDone: '¡Excelente! En producción esto crea la carga y un broker de Tabi confirma el camión. (Demo: no se reservó nada.)',
      again: 'Nueva cotización',
      restart: 'Empezar de nuevo',
      newStart: 'Empezamos de nuevo. Cuéntame de tu siguiente carga.',
      error: 'Algo falló de mi lado. Intenta de nuevo, por favor.',
      thinking: 'Leyendo tu solicitud…',
      hello: (n) => `¡Gracias, ${n}!`,
      teaser: '¿Necesitas precio para una carga? Escríbelo como un correo y cotiza en segundos.',
      welcomeBack: '¡Hola de nuevo! Sigamos donde quedamos.',
      afterQuote: '¿Quieres cambiar algo? Escríbelo…',
      notices: {
        state_inferred: (p) => `No escribiste el estado, así que asumí: ${p.place}.`,
        state_unknown: (p) => `No pude identificar el estado de “${p.city}”.`,
        unpriced_request: (p) => `“${p.request}” no es un servicio que cotizamos en línea. Un broker te contactará.`,
        reverse_lane_only: (p) => `Solo operamos la dirección contraria (${p.lane}).`,
        equipment_ambiguous: () => null,
      },
    },
  };

  // ----------------------------------------------------------------- state --
  let lang = (navigator.language || 'en').toLowerCase().startsWith('es') ? 'es' : 'en';
  let langLocked = false;
  let state = null;          // the request as understood so far (Extraction JSON)
  let lastResult = null;
  let stage = 'collect';     // collect | confirm | done
  let catalog = null;
  let liveCard = null;       // confirmation card that buttons can still edit
  let started = false;
  let busy = false;
  let greeted = false;

  const t = () => T[lang];
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const money = (n) => '$' + Number(n).toLocaleString('en-US');
  const money2 = (n) => '$' + Number(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const eqLabel = (k) => catalog?.equipment[k]?.[lang === 'es' ? 'label_es' : 'label'] || k;
  const accLabel = (k) => catalog?.accessorials[k]?.[lang === 'es' ? 'label_es' : 'label'] || k;
  const place = (p) => (p ? `${p.city}, ${p.state}` : '');
  const niceDate = (iso) => new Date(iso + 'T12:00:00').toLocaleDateString(lang === 'es' ? 'es-CO' : 'en-US', { month: 'short', day: 'numeric', year: 'numeric' });

  const emptyState = () => ({
    origin: null, destination: null, equipment: null, equipment_raw: null, accessorials: [],
    other_requests: [], customer_name: null, pickup_date_text: null, language: lang, user_confirms: false,
  });

  // ------------------------------------------------------------------- DOM --
  const root = document.createElement('div');
  root.className = 'tq-root';
  root.innerHTML = `
    <button class="tq-launcher" aria-label="Open quote assistant">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 3h15v13H1z"/><path d="M16 8h4l3 3v5h-7"/><circle cx="5.5" cy="18.5" r="2.5"/><circle cx="18.5" cy="18.5" r="2.5"/></svg>
      <span class="tq-launcher-text"></span>
    </button>
    <section class="tq-panel" role="dialog" aria-label="Quote assistant" hidden>
      <header class="tq-head">
        <div class="tq-avatar">T</div>
        <div class="tq-titles"><b class="tq-title"></b><span><i class="tq-online"></i><span class="tq-subtitle"></span></span></div>
        <div class="tq-lang" role="group" aria-label="Language">
          <button data-lang="en">EN</button><button data-lang="es">ES</button>
        </div>
        <button class="tq-icon tq-restart" aria-label="Start over" title="Start over">↻</button>
        <button class="tq-icon tq-close" aria-label="Close">✕</button>
      </header>
      <ol class="tq-progress"></ol>
      <div class="tq-body" aria-live="polite"></div>
      <footer class="tq-foot">
        <div class="tq-inputrow">
          <textarea rows="1" class="tq-input"></textarea>
          <button class="tq-send" aria-label="Send"><svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M3 20.5 21 12 3 3.5 3 10l12 2-12 2z"/></svg></button>
        </div>
        <div class="tq-hint"></div>
      </footer>
    </section>`;
  document.body.appendChild(root);

  const $ = (sel) => root.querySelector(sel);
  const panel = $('.tq-panel');
  const body = $('.tq-body');
  const input = $('.tq-input');

  function paintChrome() {
    $('.tq-launcher-text').textContent = t().launcher;
    $('.tq-title').textContent = t().title;
    $('.tq-subtitle').textContent = t().subtitle;
    input.placeholder = t().placeholder;
    $('.tq-hint').textContent = t().hint;
    root.querySelectorAll('.tq-lang button').forEach((b) => b.classList.toggle('on', b.dataset.lang === lang));
    paintProgress();
  }

  function paintProgress() {
    const s = state || {};
    const done = [!!s.origin, !!s.destination, !!s.equipment, stage === 'done'];
    const vals = [place(s.origin), place(s.destination), s.equipment ? eqLabel(s.equipment) : '', ''];
    $('.tq-progress').innerHTML = t().steps.map((name, i) => `
      <li class="${done[i] ? 'done' : ''}">
        <span class="tq-check">${done[i] ? '✓' : i + 1}</span>
        <span class="tq-step"><b>${name}</b>${vals[i] ? `<small>${esc(vals[i])}</small>` : ''}</span>
      </li>`).join('');
  }

  function setLang(l, lock = false) {
    lang = l;
    if (lock) langLocked = true;
    paintChrome();
  }

  // -------------------------------------------------------------- messages --
  function scroll() { body.scrollTo({ top: body.scrollHeight, behavior: 'smooth' }); }

  function addUser(text) {
    const el = document.createElement('div');
    el.className = 'tq-msg tq-user';
    el.textContent = text;
    body.appendChild(el);
    scroll();
  }

  function addBot(html, cls = '') {
    const el = document.createElement('div');
    el.className = `tq-msg tq-bot ${cls}`;
    el.innerHTML = html;
    body.appendChild(el);
    scroll();
    return el;
  }

  function addChips(items) {
    // items: [{label, sub?, onClick, primary?}]
    const wrap = document.createElement('div');
    wrap.className = 'tq-chips';
    items.forEach((it) => {
      const b = document.createElement('button');
      b.className = `tq-chip ${it.primary ? 'primary' : ''}`;
      b.innerHTML = `<span>${esc(it.label)}</span>${it.sub ? `<small>${esc(it.sub)}</small>` : ''}`;
      b.onclick = () => { if (busy) return; wrap.classList.add('used'); b.classList.add('picked'); it.onClick(); };
      wrap.appendChild(b);
    });
    body.appendChild(wrap);
    scroll();
    return wrap;
  }

  function typing() {
    const el = addBot('<span class="tq-dots"><i></i><i></i><i></i></span>', 'tq-typing');
    const timer = setTimeout(() => { el.insertAdjacentHTML('beforeend', `<span class="tq-thinking">${t().thinking}</span>`); scroll(); }, 1200);
    return () => { clearTimeout(timer); el.remove(); };
  }

  function noticesHtml(result) {
    const lines = (result.notices || [])
      .map((n) => (t().notices[n.code] ? t().notices[n.code](n.params) : null))
      .filter(Boolean);
    return lines.length ? `<ul class="tq-notes">${lines.map((l) => `<li>${esc(l)}</li>`).join('')}</ul>` : '';
  }

  // ------------------------------------------------------------------- API --
  async function post(path, payload) {
    const r = await fetch(API + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.detail || r.statusText);
    return data;
  }

  async function run(fn) {
    busy = true;
    $('.tq-send').disabled = true;
    const stop = typing();
    try { await fn(); }
    catch (e) { stop(); addBot(`${esc(t().error)}<br><span class="tq-muted">${esc(e.message)}</span>`, 'tq-error'); return; }
    finally { busy = false; $('.tq-send').disabled = false; }
    stop();
  }

  // Free text goes through the LLM.
  async function send(text) {
    text = text.trim();
    if (!text || busy) return;
    addUser(text);
    input.value = '';
    autosize();
    freezeCard();
    let data;
    await run(async () => { data = await post('/api/chat', { message: text, state }); });
    if (!data) return;
    if (!langLocked && data.state.language) setLang(data.state.language.startsWith('es') ? 'es' : 'en');
    const wasConfirming = stage === 'confirm';
    handle(data, { confirmIntent: wasConfirming && data.state.user_confirms });
  }

  // Buttons change the request directly: no LLM, just re-check with the engine.
  async function check(nextState, { inPlace = false } = {}) {
    let data;
    if (inPlace) {
      busy = true;
      try { data = await post('/api/check', nextState); } catch (e) { addBot(esc(t().error), 'tq-error'); }
      busy = false;
    } else {
      await run(async () => { data = await post('/api/check', nextState); });
    }
    if (data) handle(data, { inPlace });
  }

  // ------------------------------------------------------------ the brain --
  function handle(data, { confirmIntent = false, inPlace = false } = {}) {
    state = data.state;
    state.user_confirms = false;
    lastResult = data.result;
    const r = data.result;
    if (stage === 'done') stage = 'collect';
    paintProgress();

    if (r.status === 'quoted') {
      if (confirmIntent) return confirmQuote();
      return showConfirm(r, inPlace);
    }
    freezeCard();
    stage = 'collect';
    if (r.status === 'lane_not_served') return askLane(r);
    return askMissing(r);
  }

  function ackLine() {
    const parts = [];
    if (state.origin && state.destination) parts.push(`${place(state.origin)} → ${place(state.destination)}`);
    else if (state.origin) parts.push(`${lang === 'es' ? 'desde' : 'from'} ${place(state.origin)}`);
    else if (state.destination) parts.push(`${lang === 'es' ? 'hacia' : 'to'} ${place(state.destination)}`);
    if (state.equipment) parts.push(eqLabel(state.equipment));
    if (state.accessorials.length) parts.push(state.accessorials.map(accLabel).join(', '));
    let hello = '';
    if (state.customer_name && !greeted) { greeted = true; hello = `${esc(t().hello(state.customer_name))} `; }
    return (hello || parts.length) ? `<span class="tq-ack">${hello}${parts.length ? `${t().gotIt}: ${esc(parts.join(' · '))}.` : ''}</span><br>` : '';
  }

  function ackGreeting() {
    if (state.customer_name && !greeted) { greeted = true; return `<div class="tq-ack">${esc(t().hello(state.customer_name))}</div>`; }
    return '';
  }

  function askMissing(r) {
    const m = r.missing;
    const needO = m.includes('origin');
    const needD = m.includes('destination');

    if (needO || needD) {
      const q = needO && needD ? t().askBoth : needO ? t().askOrigin : t().askDest;
      addBot(ackLine() + q);
      if (needO && needD) laneChips(4);
      input.focus();
      return;
    }

    // Only the equipment is missing and the lane exists: show every option with its price.
    let html = ackLine();
    if (state.equipment_raw) html += `${esc(t().ambiguous(state.equipment_raw))}<br>`;
    addBot(html + t().askEquip);
    addChips(r.options.map((o) => ({
      label: eqLabel(o.equipment),
      sub: money(o.total),
      onClick: () => { addUser(eqLabel(o.equipment)); check({ ...state, equipment: o.equipment }); },
    })));
  }

  function askLane(r) {
    addBot(t().laneNotServed(esc(place(r.origin)), esc(place(r.destination))));
    const lanes = r.suggestions.length ? r.suggestions : catalog.lanes.slice(0, 4).map((l) => `${l.origin} → ${l.destination}`);
    addBot(t().nearby);
    addChips([
      ...lanes.slice(0, 4).map((lane) => ({ label: lane, onClick: () => pickLane(lane) })),
      { label: t().custom, onClick: () => addBot(t().customDone) },
    ]);
  }

  function laneChips(n) {
    addChips(catalog.lanes.slice(0, n).map((l) => ({
      label: `${l.origin} → ${l.destination}`,
      onClick: () => pickLane(`${l.origin} → ${l.destination}`),
    })));
  }

  function pickLane(lane) {
    addUser(lane);
    const [o, d] = lane.split(' → ').map((s) => { const [city, st] = s.split(', '); return { city, state: st, state_inferred: false }; });
    check({ ...(state || emptyState()), origin: o, destination: d });
  }

  // ------------------------------------------------------ confirmation card --
  function freezeCard() {
    if (liveCard) { liveCard.classList.add('frozen'); liveCard = null; }
  }

  function showConfirm(r, inPlace) {
    stage = 'confirm';
    const eqButtons = Object.keys(catalog.equipment).map((k) =>
      `<button class="tq-seg ${state.equipment === k ? 'on' : ''}" data-eq="${k}">${esc(catalog.equipment[k].label)}</button>`).join('');
    const accButtons = Object.keys(catalog.accessorials).map((k) =>
      `<button class="tq-toggle ${state.accessorials.includes(k) ? 'on' : ''}" data-acc="${k}">${esc(accLabel(k))} <small>+${money(catalog.accessorials[k].price)}</small></button>`).join('');

    const html = `
      ${inPlace ? '' : ackGreeting()}
      <div class="tq-card-title">${t().confirmTitle}</div>
      <div class="tq-row col"><span>${t().route}</span><div class="tq-route"><b>${esc(place(r.origin))} → ${esc(place(r.destination))}</b>${r.miles ? `<small>${r.miles} mi</small>` : ''}</div></div>
      <div class="tq-row col"><span>${t().equipment}</span><div class="tq-segs">${eqButtons}</div></div>
      <div class="tq-row"><span>${t().pickup}</span><b>${esc(state.pickup_date_text || t().flexible)}</b></div>
      <div class="tq-row col"><span>${t().services}</span><div class="tq-toggles">${accButtons}</div></div>
      ${noticesHtml(r)}
      <div class="tq-muted tq-small">${t().tapToChange}</div>
      <div class="tq-actions">
        <button class="tq-btn primary" data-act="yes">${t().yes}</button>
        <button class="tq-btn" data-act="change">${t().change}</button>
      </div>`;

    let card = inPlace && liveCard ? liveCard : null;
    if (card) card.innerHTML = html;
    else { freezeCard(); card = addBot(html, 'tq-card'); liveCard = card; }

    card.querySelectorAll('[data-eq]').forEach((b) => b.onclick = () => {
      if (busy || card !== liveCard) return;
      check({ ...state, equipment: b.dataset.eq }, { inPlace: true });
    });
    card.querySelectorAll('[data-acc]').forEach((b) => b.onclick = () => {
      if (busy || card !== liveCard) return;
      const k = b.dataset.acc;
      const acc = state.accessorials.includes(k) ? state.accessorials.filter((a) => a !== k) : [...state.accessorials, k];
      check({ ...state, accessorials: acc }, { inPlace: true });
    });
    card.querySelector('[data-act="yes"]').onclick = () => { if (!busy && card === liveCard) { addUser(t().yes); confirmQuote(); } };
    card.querySelector('[data-act="change"]').onclick = () => { if (!busy && card === liveCard) { addBot(t().changeHelp); input.focus(); } };
    scroll();
  }

  async function confirmQuote() {
    freezeCard();
    let data;
    await run(async () => { data = await post('/api/confirm', state); });
    if (!data) return;
    stage = 'done';
    paintProgress();
    showQuote(data.result, API + data.quote_url);
  }

  function showQuote(q, url) {
    const lines = q.line_items.map((i) => {
      const label = i.code === 'base' ? `${t().lineHaul} · ${eqLabel(q.equipment)}` : accLabel(i.code);
      return `<div class="tq-line"><span>${esc(label)}</span><span>${money2(i.amount)}</span></div>`;
    }).join('');
    addBot(`
      <div class="tq-quote-head">
        <small>${t().quoteTitle} · ${esc(q.quote_id)}</small>
        <div class="tq-quote-route">${esc(place(q.origin))} → ${esc(place(q.destination))}</div>
      </div>
      <div class="tq-lines">${lines}
        <div class="tq-line total"><span>${t().total}</span><span>${money2(q.total)}</span></div>
      </div>
      <div class="tq-muted tq-small">${t().validUntil} ${esc(niceDate(q.valid_until))} · USD</div>
      <div class="tq-actions">
        <a class="tq-btn primary" href="${url}" target="_blank" rel="noopener">${t().view}</a>
        <a class="tq-btn" href="${url}&print=1" target="_blank" rel="noopener">${t().pdf}</a>
      </div>`, 'tq-quote');
    input.placeholder = t().afterQuote;
    addChips([
      { label: t().book, primary: true, onClick: () => addBot(t().bookDone) },
      { label: t().again, onClick: restart },
    ]);
  }

  // ------------------------------------------------------------- lifecycle --
  function welcome() {
    addBot(t().welcome);
    addChips([
      { label: t().useExample, onClick: () => { input.value = t().example; autosize(); input.focus(); } },
      { label: t().showLanes, onClick: () => { addBot(t().lanesIntro); laneChips(catalog.lanes.length); } },
    ]);
  }

  function restart() {
    state = null; lastResult = null; stage = 'collect'; liveCard = null; greeted = false;
    input.placeholder = t().placeholder;
    body.innerHTML = '';
    paintProgress();
    welcome();
  }

  async function open(prefill) {
    if (!catalog) catalog = await fetch(API + '/api/catalog').then((r) => r.json());
    panel.hidden = false;
    root.classList.add('open');
    root.querySelector('.tq-teaser')?.remove();
    if (!started) { started = true; welcome(); }
    if (prefill) {
      if (stage === 'done') restart();
      send(prefill);
    } else input.focus();
  }

  function close() { panel.hidden = true; root.classList.remove('open'); save(); }

  // Keep the conversation when the visitor moves between pages (e.g. opens the rate card).
  const KEY = 'tabi-quote-v1';
  function save() {
    try { sessionStorage.setItem(KEY, JSON.stringify({ state, stage, lang, langLocked, open: !panel.hidden })); } catch (e) {}
  }
  function load() {
    try { return JSON.parse(sessionStorage.getItem(KEY) || 'null'); } catch (e) { return null; }
  }
  async function resume(saved) {
    if (!catalog) catalog = await fetch(API + '/api/catalog').then((r) => r.json());
    lang = saved.lang || 'en'; langLocked = !!saved.langLocked; paintChrome();
    started = true;
    if (saved.state && saved.stage !== 'done') {
      addBot(t().welcomeBack);
      await check(saved.state);
    } else {
      welcome();
    }
    if (saved.open) { panel.hidden = false; root.classList.add('open'); }
  }

  function teaser() {
    try { if (sessionStorage.getItem(KEY + '-teased')) return; } catch (e) {}
    setTimeout(() => {
      if (!panel.hidden || started) return;
      const tip = document.createElement('div');
      tip.className = 'tq-teaser';
      tip.innerHTML = `<button class="tq-teaser-x" aria-label="Dismiss">✕</button><span>${esc(t().teaser)}</span>`;
      tip.onclick = (e) => { tip.remove(); if (!e.target.closest('.tq-teaser-x')) open(); };
      root.appendChild(tip);
      try { sessionStorage.setItem(KEY + '-teased', '1'); } catch (e) {}
    }, 3500);
  }
  window.addEventListener('pagehide', save);

  function autosize() { input.style.height = 'auto'; input.style.height = Math.min(input.scrollHeight, 120) + 'px'; }

  $('.tq-launcher').onclick = () => (panel.hidden ? open() : close());
  $('.tq-close').onclick = close;
  $('.tq-restart').onclick = () => { if (!busy) { restart(); } };
  $('.tq-send').onclick = () => send(input.value);
  root.querySelectorAll('.tq-lang button').forEach((b) => b.onclick = () => setLang(b.dataset.lang, true));
  input.addEventListener('input', autosize);
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(input.value); } });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !panel.hidden) close(); });
  document.addEventListener('click', (e) => {
    const trigger = e.target.closest('[data-open-quote]');
    if (trigger) { e.preventDefault(); open(trigger.dataset.prefill); }
  });

  paintChrome();
  const saved = load();
  if (saved) resume(saved); else teaser();
  window.TabiQuote = { open, close, send: (text) => open(text) };
})();
