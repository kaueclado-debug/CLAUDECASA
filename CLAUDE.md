# CLAUDECASA: guia para agentes

Site estático na Vercel, sem etapa de build e sem dependências para instalar.

- `casa-isadora-kaue-3d.html`: passeio 3D pela casa (abre em `/`), Three.js 0.165 via CDN.
- `kart/`: jogo de kart (abre em `/kart/`), Three.js r149 em `kart/lib/`.

## Economize memória e contexto

- **Não abra `casa-isadora-kaue-3d.html` inteiro.** O arquivo tem imagens em base64 em uma linha só, com até 12 MB. Gere uma cópia sem elas para ler e buscar:

  ```sh
  python3 -c "import re;s=open('casa-isadora-kaue-3d.html',encoding='utf8').read();open('/tmp/casa.html','w').write(re.sub(r'[A-Za-z0-9+/=]{300,}','<B64>',s))"
  ```

  As linhas são as mesmas do original. Edite o original com substituição exata de texto, conferindo que o trecho aparece uma única vez.
- Em `grep`, corte as linhas: `grep -n termo arquivo | cut -c1-300`.
- Não leia `kart/lib/three.min.js`.
- Não coloque imagens novas em base64 no HTML. Fotos vão em arquivos separados, carregados só quando aparecem. Exceção: texturas usadas no 3D da casa, que precisam continuar embutidas para o arquivo abrir com duplo clique.

## Economize CPU nos testes

Se existirem, use primeiro estas ferramentas, em vez de escrever um teste novo com esperas fixas:

- `python3 ferramentas/testar.py` testa a casa e o kart em cerca de 15 s e compara versões com `--comparar`.
- `sh ferramentas/esperar-deploy.sh` espera o deploy e mostra o link.

Nunca use `sleep` com tempo "por garantia": espere pela condição. Só medição de desempenho precisa do relógio real.

Sem placa de vídeo, o navegador desenha o 3D na CPU e **uma única página aberta ocupa um núcleo inteiro**.

- Teste uma página 3D por vez e feche o navegador ao terminar.
- Use janela pequena (480x300 basta para comparar imagem) e só aumente para a conferência final.
- Para trocas de texto ou CSS, não abra o 3D. Para sintaxe, `node --check kart/js/arquivo.js`.
- Meça antes e depois: chamadas de desenho por quadro e CPU parada, não só "parece mais rápido".

## Trabalho em paralelo

- Uma tarefa por ramo, cada uma em seu `git worktree`, em vez de clonar de novo.
- Divida por área: `casa-isadora-kaue-3d.html` é um arquivo só, então dois agentes nele ao mesmo tempo tendem a conflitar. O kart pode ser dividido por arquivo em `kart/js/`.
- Clone com `git clone --depth 1`.
