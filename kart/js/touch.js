// Controles de toque: direção no lado esquerdo, botões no direito. O kart acelera sozinho.
const Touch = (() => {
  const RANGE = 58; // quantos px o dedo anda até virar tudo
  const el = document.getElementById('touch');
  const zone = document.getElementById('t-steer'), base = document.getElementById('t-base'), knob = document.getElementById('t-knob');
  const itemBtn = document.getElementById('t-item');
  const held = { drift: false, item: false, brake: false, look: false, pause: false };
  let steer = 0, finger = null, x0 = 0, lastPointer = 'mouse', shown;

  window.addEventListener('pointerdown', (e) => { lastPointer = e.pointerType; }, true);

  function place(x, y) { base.style.left = x + 'px'; base.style.top = y + 'px'; }
  function setSteer(v) { steer = v; knob.style.transform = `translate(${v * RANGE}px, 0)`; }
  zone.addEventListener('pointerdown', (e) => {
    if (finger !== null) return;
    e.preventDefault();
    finger = e.pointerId; x0 = e.clientX;
    try { zone.setPointerCapture(finger); } catch (_) {}
    const r = el.getBoundingClientRect();
    place(e.clientX - r.left, e.clientY - r.top);
    base.classList.add('on'); setSteer(0);
  });
  zone.addEventListener('pointermove', (e) => {
    if (e.pointerId !== finger) return;
    let d = e.clientX - x0;
    // passou do limite: o centro acompanha o dedo, para a volta responder na hora
    if (Math.abs(d) > RANGE) { x0 = e.clientX - Math.sign(d) * RANGE; d = Math.sign(d) * RANGE; }
    const v = d / RANGE;
    setSteer(Math.abs(v) < 0.08 ? 0 : v);
  });
  function release(e) {
    if (e && e.pointerId !== finger) return;
    finger = null; setSteer(0); base.classList.remove('on');
    base.style.left = base.style.top = '';
  }
  for (const ev of ['pointerup', 'pointercancel', 'lostpointercapture']) zone.addEventListener(ev, release);

  for (const b of el.querySelectorAll('[data-t]')) {
    const name = b.dataset.t;
    const set = (v) => { held[name] = v; b.classList.toggle('on', v); };
    b.addEventListener('pointerdown', (e) => { e.preventDefault(); try { b.setPointerCapture(e.pointerId); } catch (_) {} set(true); });
    for (const ev of ['pointerup', 'pointercancel', 'lostpointercapture']) b.addEventListener(ev, () => set(false));
  }
  el.addEventListener('contextmenu', (e) => e.preventDefault());

  function reset() {
    release(); 
    for (const k in held) held[k] = false;
    el.querySelectorAll('.on').forEach((b) => b.classList.remove('on'));
  }
  window.addEventListener('blur', reset);

  // racing: a corrida já largou? Na contagem quem acelera é o DRIFT, para a largada turbo depender do jogador.
  function read(racing) {
    return {
      steer: Math.sign(steer) * Math.pow(Math.abs(steer), 1.25),
      accel: racing ? (held.brake ? 0 : 1) : (held.drift ? 1 : 0),
      brake: held.brake ? 1 : 0,
      drift: racing && held.drift, item: held.item, look: held.look, pause: held.pause,
    };
  }
  // Mostra no botão o poder que o jogador tem na mão.
  function showItem(k) {
    const key = k.roulette > 0 ? '?' : k.item || '';
    if (key === shown) return;
    shown = key;
    itemBtn.textContent = key === '?' ? '❔' : key ? ITEMS[key].icon : '';
    itemBtn.classList.toggle('full', !!k.item && k.roulette <= 0);
  }
  return { read, reset, showItem, isTouch: () => lastPointer === 'touch', likely: () => window.matchMedia('(pointer: coarse)').matches };
})();
