#!/usr/bin/env python3
"""Testa a casa 3D e o kart em segundos, num navegador de verdade.

  python3 ferramentas/testar.py                      testa tudo
  python3 ferramentas/testar.py casa                 só a casa (ou: kart)
  python3 ferramentas/testar.py --pasta ../outra     testa outra cópia do projeto
  python3 ferramentas/testar.py --comparar ../outra  compara as imagens com as de outra cópia
  python3 ferramentas/testar.py --fotos /tmp/fotos   guarda as imagens de cada etapa

Por que é rápido: a página não espera o tempo passar. O script controla o relógio e o
requestAnimationFrame, avança quantos quadros quiser e só desenha o último de cada etapa.
O sorteio (Math.random) tem semente fixa, então duas execuções do mesmo código dão a mesma imagem.
No kart, mudar a quantidade de objetos ou sorteios muda a corrida inteira: ali, olhe as fotos
em vez de exigir imagem igual. Na casa a comparação vale para qualquer mudança.
Os tempos daqui NÃO medem o desempenho do site: para isso, use o relógio normal.

Precisa de: pip install playwright pillow && playwright install chromium
"""
import argparse, asyncio, functools, http.server, io, os, pathlib, subprocess, sys, threading, time
from playwright.async_api import async_playwright

THREE = '0.165.0'
CACHE = pathlib.Path.home() / '.cache' / 'claudecasa'
GPU = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']

RELOGIO = """(() => {
  let agora = 0, fila = [], id = 0, s = 7;
  performance.now = () => agora;
  Math.random = () => (s = s * 16807 % 2147483647) / 2147483647;
  window.requestAnimationFrame = (f) => { fila.push([++id, f]); return id; };
  window.cancelAnimationFrame = (n) => { fila = fila.filter((x) => x[0] !== n); };
  // Avança n quadros de 1/60 s. window.__mudo(true) desliga o desenho; só o último quadro é desenhado.
  window.__passo = (n) => {
    for (let i = 0; i < n; i++) {
      if (window.__mudo) window.__mudo(i < n - 1);
      agora += 1000 / 60;
      const f = fila; fila = []; f.forEach((x) => x[1](agora));
    }
  };
  window.__desenhos = 0;
  for (const n of ['drawElements', 'drawArrays', 'drawElementsInstanced', 'drawArraysInstanced']) {
    const o = WebGL2RenderingContext.prototype[n];
    WebGL2RenderingContext.prototype[n] = function (...a) { window.__desenhos++; return o.apply(this, a); };
  }
})();"""

# A casa guarda o último desenho pulado e o refaz no fim, para a foto nunca mostrar um quadro velho.
MUDO_CASA = """(() => {
  const r = __dbg.renderer, real = r.render.bind(r); let mudo = false, pulado = null;
  r.render = (s, c) => { if (mudo) pulado = [s, c]; else { pulado = null; real(s, c); } };
  window.__mudo = (v) => { mudo = v && !document.getElementById('bQ').textContent.includes('alta'); };
  const passo = window.__passo;
  window.__passo = (n) => { passo(n); if (pulado) { real(...pulado); pulado = null; } };
})()"""
MUDO_KART = """(() => {
  const render = Race.prototype.render, hud = HUD.draw; let mudo = false;
  Race.prototype.render = function (r, W, H) { return mudo ? this.views(W, H) : render.call(this, r, W, H); };
  HUD.draw = (...a) => { if (!mudo) hud(...a); };
  window.__mudo = (v) => { mudo = v; };
})()"""


class Servidor(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


def servir(pasta):
    s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Servidor, directory=str(pasta)))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return f'http://127.0.0.1:{s.server_port}'


def three_local():
    """Baixa o Three.js da casa uma vez e reaproveita. Sem npm, a página usa a CDN."""
    d = CACHE / 'node_modules' / 'three'
    if not d.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        try: subprocess.run(['npm', 'i', '--prefix', str(CACHE), f'three@{THREE}'], check=True, capture_output=True)
        except (OSError, subprocess.CalledProcessError): return None
    return d


class Teste:
    def __init__(self, pg, nome): self.pg, self.nome, self.fotos, self.falhas, self.erros = pg, nome, {}, [], []
    async def js(self, codigo): return await self.pg.evaluate(codigo)
    async def passo(self, n): await self.js(f'__passo({n})')
    def confere(self, ok, texto):
        print(f'  {"ok   " if ok else "FALHA"} {texto}')
        if not ok: self.falhas.append(texto)
    async def foto(self, nome): self.fotos[nome] = await self.pg.screenshot(timeout=60000, animations='disabled')


async def abrir(nav, url, nome, tela, mudo, pronto):
    pg = await nav.new_page(viewport=tela)
    t = Teste(pg, nome)
    pg.on('pageerror', lambda e: t.erros.append(str(e)))
    three = three_local() if nome == 'casa' else None
    if three:
        async def cdn(r):
            await r.fulfill(path=str(three / r.request.url.split(f'three@{THREE}/')[1]), content_type='text/javascript')
        await pg.route('https://cdn.jsdelivr.net/npm/three@' + THREE + '/**', cdn)
    await pg.add_init_script(RELOGIO)
    await pg.goto(url, timeout=120000)
    await pg.wait_for_function(pronto, timeout=120000, polling=50)
    await t.js(mudo)
    return t


async def casa(nav, base):
    t = await abrir(nav, base + '/casa-isadora-kaue-3d.html', 'casa', {'width': 480, 'height': 300}, MUDO_CASA, 'window.__dbg')
    clique = lambda i: t.js(f"document.getElementById('{i}').click()")
    await t.pg.add_style_tag(content='#toast,#top,#cap,#help{visibility:hidden!important}')
    await t.passo(200)  # passa do teste automático de qualidade
    await t.foto('aerea')
    antes = await t.js('__desenhos'); await t.js('for(let i=0;i<4;i++) __passo(1)')
    print(f'  info  desenhos por quadro com a tela parada: {(await t.js("__desenhos") - antes) // 4}')
    for botao, nome in (('bNight', 'noite'), ('bNight', 'dia'), ('bRoof', 'sem telhado'), ('bRoof', 'com telhado'), ('bToday', 'terreno hoje')):
        await clique(botao); await t.passo(130 if botao == 'bToday' else 2); await t.foto(nome)
    await clique('bToday'); await clique('bSala'); await t.passo(130); await t.foto('sala')
    t.confere(await t.js("document.getElementById('room').textContent") == 'Sala de estar', 'botão Sala leva à sala')
    p = await t.js('__dbg.camera.position.toArray()')
    await t.js("dispatchEvent(new KeyboardEvent('keydown',{code:'KeyS'}))"); await t.passo(20)
    await t.js("dispatchEvent(new KeyboardEvent('keyup',{code:'KeyS'}))"); await t.passo(1)
    q = await t.js('__dbg.camera.position.toArray()')
    t.confere(sum((a - b) ** 2 for a, b in zip(p, q)) ** .5 > .2, 'andar com o teclado')
    await clique('bGal')
    try:
        await t.pg.wait_for_function("(()=>{const i=[...document.querySelectorAll('#galG img')];return i.length>0&&i.filter(x=>x.complete&&x.naturalWidth).length>=Math.min(2,i.length)})()", timeout=10000, polling=50); ok = True
    except Exception: ok = False
    t.confere(ok, 'galeria mostra as fotos')
    await clique('galX'); await clique('bQ'); await t.passo(2); await t.foto('qualidade alta')
    return t


CORRIDAS = """() => [0,1,2,3,4].map((pista) => {
  App.setup.laps = 1; App.launch(pista);
  const r = App.race, h = r.humans[0], c = r.controls.bind(r);
  r.controls = (k, dt) => { if (k === h && !k.autopilot) r.ai(k, dt); else c(k, dt); }; // o computador dirige pelo jogador
  let n = 0; while (!r.done && n < 60 * 300) { r.update(1 / 60); n++; }
  return { pista: r.track.def.name, fim: r.done, tempo: h.finishTime, lugar: h.place };
})"""


async def kart(nav, base):
    t = await abrir(nav, base + '/kart/index.html', 'kart', {'width': 480, 'height': 300}, MUDO_KART, 'window.App && App.demo')
    clique = lambda a: t.js(f"document.querySelector('.screen.active [data-act={a}]').click()")
    await t.passo(30); await t.foto('titulo')
    await clique('play'); await t.passo(2); await t.foto('jogadores')
    t.confere(await t.js('App.slots.length') == 1, 'Jogar já entra com um jogador')
    await clique('join-next'); await t.passo(2); await t.foto('configurar')
    await clique('start'); await t.passo(60 * 5)
    t.confere(await t.js("!!App.race && App.race.state === 'race'"), 'a corrida larga depois da contagem')
    await t.js("dispatchEvent(new KeyboardEvent('keydown',{code:'KeyW'}))"); await t.passo(150); await t.foto('corrida')
    t.confere(await t.js('App.race.humans[0].speed') > 20, 'acelerar com W')
    await t.js("dispatchEvent(new KeyboardEvent('keydown',{code:'KeyP'}))"); await t.passo(2)
    tempo = await t.js('App.race.time'); await t.passo(60)
    t.confere(await t.js('App.screen') == 'pause' and await t.js('App.race.time') == tempo, 'pausa congela a corrida')
    await t.js("dispatchEvent(new KeyboardEvent('keyup',{code:'KeyP'}))"); await clique('resume'); await t.passo(30)
    t.confere(await t.js('App.race.time') > tempo, 'continuar volta a correr')
    await t.js("App.slots=['kb1','kb2','gp0','gp1'].map((dev,i)=>({dev,racer:i,ready:true}));App.launch(3)"); await t.passo(60 * 6); await t.foto('4 jogadores')
    await t.js("App.slots.length=1")
    for r in await t.js(CORRIDAS):
        t.confere(r['fim'], f"{r['pista']}: corrida completa em {r['tempo']:.1f} s de jogo, {r['lugar']}º lugar")
    await t.passo(3); t.confere(await t.js('App.screen') == 'results', 'tela de resultado aparece')
    return t


async def roda(alvo, nav, base):
    """Um defeito que trava o roteiro no meio vira falha, sem derrubar o resto dos testes."""
    try: return await alvo(nav, base)
    except Exception as e:
        t = Teste(None, ''); t.confere(False, 'o teste parou no meio: ' + str(e).split('\n')[0][:200])
        for c in nav.contexts: await c.close()
        return t


def diferenca(a, b):
    from PIL import Image, ImageChops
    x, y = (Image.open(io.BytesIO(i)).convert('RGB') for i in (a, b))
    if x.size != y.size: return 1.0
    d = ImageChops.difference(x, y).convert('L').point(lambda v: 255 if v > 8 else 0)
    return d.histogram()[255] / (x.width * x.height)


async def main():
    raiz = pathlib.Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('o_que', nargs='?', default='tudo', choices=['tudo', 'casa', 'kart'])
    ap.add_argument('--pasta', type=pathlib.Path, default=raiz); ap.add_argument('--comparar', type=pathlib.Path); ap.add_argument('--fotos', type=pathlib.Path)
    a = ap.parse_args(); alvos = {'casa': casa, 'kart': kart}; ruim = False
    async with async_playwright() as p:
        nav = await p.chromium.launch(args=GPU)
        for nome in (['casa', 'kart'] if a.o_que == 'tudo' else [a.o_que]):
            ini = time.time(); print(nome)
            t = await roda(alvos[nome], nav, servir(a.pasta))
            if t.pg: await t.pg.close()
            t.confere(not t.erros, 'sem erros na página' + ''.join(f'\n        {e}' for e in t.erros[:5]))
            if a.fotos:
                a.fotos.mkdir(parents=True, exist_ok=True)
                for n, img in t.fotos.items(): (a.fotos / f'{nome}-{n.replace(" ", "-")}.png').write_bytes(img)
            print(f'  {time.time() - ini:.1f} s')
            if a.comparar:
                print(f'{nome}: comparando com {a.comparar}')
                o = await roda(alvos[nome], nav, servir(a.comparar))
                if o.pg: await o.pg.close()
                for n in [n for n in t.fotos if n in o.fotos]:
                    d = diferenca(t.fotos[n], o.fotos[n]); print(f'  {"igual" if d == 0 else f"{d:.2%} dos pixels mudaram":28} {n}')
            ruim |= bool(t.falhas)
        await nav.close()
    sys.exit(1 if ruim else 0)

asyncio.run(main())
