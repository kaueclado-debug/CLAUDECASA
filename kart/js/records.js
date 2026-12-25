// Dados guardados no aparelho: opções escolhidas e recordes. Sem armazenamento disponível, o jogo segue normalmente sem salvar.
const Store = (() => {
  const KEY = 'turbo-kart-mania';
  let data = {};
  try { data = JSON.parse(localStorage.getItem(KEY)) || {}; } catch (_) { data = {}; }
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(data)); } catch (_) {} };
  return {
    get: (k, d) => (data[k] === undefined ? d : data[k]),
    set(k, v) { data[k] = v; save(); },
  };
})();

// Melhor volta por pista e dificuldade; melhor corrida também depende do número de voltas.
const Records = (() => {
  const all = Store.get('records', {});
  const beat = (key, time, who) => {
    if (all[key] && all[key].t <= time) return false;
    all[key] = { t: time, who };
    Store.set('records', all);
    return true;
  };
  return {
    lap: (track, diff) => all[`lap-${track}-${diff}`] || null,
    race: (track, diff, laps) => all[`race-${track}-${diff}-${laps}`] || null,
    addLap: (track, diff, time, who) => beat(`lap-${track}-${diff}`, time, who),
    addRace: (track, diff, laps, time, who) => beat(`race-${track}-${diff}-${laps}`, time, who),
  };
})();
