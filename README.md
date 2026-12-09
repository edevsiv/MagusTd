# MagusTD

**Tower defense de magia em pixel art, feito com Python 3.12 + pygame-ce.**

Você é o último mago da Floresta Arcana. Invoque torres, combine elementos e
impeça que vinte ondas de criaturas atravessem a estrada até o portal.

![Tela de batalha](screenshots/03-battle.png)

## Destaques

- **Arte 100% procedural**: cada sprite (terreno, árvores, torres, inimigos,
  projéteis, ícones, cursores) é desenhado em código no boot. Nenhum asset de
  imagem externo é necessário para rodar o jogo.
- **Áudio 100% sintetizado**: efeitos e trilha chiptune gerados em tempo de
  execução com a biblioteca padrão (`array`), sem arquivos de áudio.
- **Iluminação noturna**: lightmap com multiply + glows aditivos, tochas
  tremulando, vaga-lumes e vinheta.
- **Resolução interna 640x360** com escala inteira e *nearest-neighbour*:
  pixels crocantes em qualquer janela, de 1280x720 a fullscreen.
- **Sem pausa automática entre ondas**: ao limpar uma onda há apenas 2s de
  preparo antes da próxima; o caminho é reajustado a cada onda
  (`_adjust_path_for_wave`).
- **Save local** de recorde em `settings.json`, ao lado do executável/código.

## Conteúdo da versão 1.0.0

| Sistema | Conteúdo |
| --- | --- |
| Torres | 5 tipos × 5 níveis: Cristal Arcano, Nexo de Gelo, Altar de Chamas, Torre de Tempestade e Obelisco Rúnico |
| Inimigos | 13 tipos no catálogo: gosma, fogo-fátuo, golem, espectro, espectro veloz, golem pesado, gosma dividida, fogo-fátuo queimador, espectro drenador, golem de cristal, fogo-fátuo de choque, Lord do Vazio (chefe) e Lord do Vazio Primordial (chefe final) |
| Ondas | 20, com dificuldade crescente; chefes nas ondas 10 (`boss`) e 20 (`boss_void`) |
| Magias | 5: Meteoro (Q), Nova de Gelo (W), Bênção (E), Raio de Corrente (R) e Domínio do Tempo (T) — R e T são as magias de late game, associadas à reta final a partir da onda 15 |
| Economia | ouro por abate, bônus por onda limpa (`18 + 4 × onda`) e bônus por antecipar a onda (4/s, até 28) |
| Partida | 240 de ouro e 20 vidas no início; venda de torre devolve 60% do investido |

As constantes de torres, magias e inimigos ficam em `magustd/config.py`; a
composição das 20 ondas e o escalonamento ficam em `magustd/waves.py`.

![Tela inicial](screenshots/01-title.png)
![Torre selecionada](screenshots/04-tower.png)

## Como jogar

| Ação | Comando |
| --- | --- |
| Invocar torre | clique no card da lateral e depois na grama (ou teclas `1`–`5`) |
| Selecionar torre | clique nela |
| Melhorar / vender | botões do painel da torre ou `U` / `X` (ou `Delete`) |
| Magias | `Q` meteoro (clique para mirar), `W` nova de gelo, `E` bênção, `R` raio de corrente (clique para mirar), `T` domínio do tempo |
| Chamar a próxima onda | `Espaço` ou botão no rodapé (rende ouro extra) |
| Velocidade 2x | `Tab` ou botão `1X/2X` |
| Pausa / som / fullscreen | `P` ou `Esc` / `M` / `F11` (ou `Alt+Enter`) |
| Jogar sem mouse | setas movem o cursor de célula, `Enter` confirma |

Dica: a estrada dá voltas, então torres no miolo do mapa cobrem vários trechos.
O obelisco rúnico não ataca: ele aumenta o dano e a cadência das torres dentro
do raio dele.

![Pausa](screenshots/05-pause.png)
![Vitória](screenshots/07-victory.png)

## Executar

### Build pronto — Linux x86-64

Baixe `MagusTD-1.0.0-linux-x64.tar.gz` (e o `.sha256`) na página de
[Releases](https://github.com/edevsiv/MagusTd/releases) do GitHub, depois:

```bash
tar -xzf MagusTD-1.0.0-linux-x64.tar.gz
./MagusTD/MagusTD
```

O binário é autocontido (PyInstaller, modo onedir). Não precisa de Python
instalado. O save fica em `MagusTD/settings.json`. Para conferir a integridade:
`sha256sum -c MagusTD-1.0.0-linux-x64.tar.gz.sha256`.

### Build pronto — Windows x64

Baixe `MagusTD-1.0.0-windows-x64.zip` (e o `.sha256`) na página de
[Releases](https://github.com/edevsiv/MagusTd/releases), descompacte e execute
`MagusTD/MagusTD.exe`.

### A partir do código

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py
```

Requisitos: Python 3.12 e pygame-ce (versão fixada em `requirements.txt`:
`pygame-ce==2.5.8`). É preciso SDL2 com suporte a áudio.

### Teste automático sem tela

```bash
.venv/bin/python main.py --selftest
.venv/bin/python tools/smoke.py
```

O `--selftest` simula uma partida curta em modo headless
(`SDL_VIDEODRIVER=dummy`), desenha frames e imprime estado/onda/vidas/torres.
O `tools/smoke.py` roda verificações dirigidas de lógica (construir, melhorar,
vender, magias, pausa, vitória/derrota e persistência de recorde).

## Build do executável

```bash
.venv/bin/pip install -r requirements-dev.txt
./build.sh        # Linux: dist/MagusTD-<versão>-linux-x64.tar.gz
./build-win.sh    # Windows via Wine: dist/MagusTD-<versão>-windows-x64.zip
```

O build roda o selftest, gera o ícone com `tools/make_icon.py`, compila com
PyInstaller (onedir, windowed), valida o binário com `--selftest` e empacota
com checksum `.sha256` ao lado do artefato.

## Estrutura

```
main.py                  janela, escala inteira, save e loop principal
magustd/
  config.py              paleta, geometria, catálogos de torres/magias/inimigos
  game.py                máquina de estados, simulação, combate, HUD e telas
  entities.py            Enemy, Tower, Projectile, efeitos e partículas
  waves.py               tabela das 20 ondas e escalonamento de dificuldade
  mapdata.py             estrada, lago, props, tochas, waypoints, células livres
  art.py                 todos os sprites procedurais
  audio.py               síntese de SFX e trilha chiptune
  pixel.py               primitivas de desenho, glow, painéis e cooldown
  font.py                fonte bitmap 5x7 com acentos compostos em runtime
  ui.py                  botões, tooltips, chips e dicas de tecla
tools/
  autoplay.py            bot que joga sozinho (balanceamento/smoke test)
  sweep.py               varredura de dificuldade com o autoplay
  smoke.py               verificações dirigidas de lógica (sem tela)
  shots.py               gera os screenshots do README
  make_icon.py           gera assets/icon.png a partir do sprite da torre
assets/                  icon.png, icon-32.png, icon.ico (gerados)
screenshots/             01-title, 02-howto, 03-battle, 04-tower,
                         05-pause, 06-defeat, 07-victory
```

Veja [ARCHITECTURE.md](ARCHITECTURE.md) para o desenho interno e como estender
o jogo, [CONTRIBUTING.md](CONTRIBUTING.md) para contribuir e
[CHANGELOG.md](CHANGELOG.md) para o histórico de versões.

## Notas técnicas

- **Ritmo entre ondas**: sem pausa automática; o preparo é de 2s entre ondas
  (o timer inicial da partida usa `PREP_TIME`) e o ponto de saída do caminho é
  reajustado por `_adjust_path_for_wave` a cada transição de onda.
- **Combate**: a torre mira no inimigo mais avançado no caminho (maior
  distância percorrida); projéteis perseguem o alvo, então torres lentas ainda
  acertam quem está na borda do raio. A Torre de Tempestade não usa projétil:
  dispara raio em cadeia.
- **Status**: o gelo empilha pelo menor fator de lentidão; a queimadura
  empilha pelo maior DPS. Espectros são imunes à lentidão, o que força
  variedade de torres. Armadura reduz o dano recebido em percentual fixo
  (exceto o dano ignorando armadura da Nova de Gelo e do Meteoro).
- **Chefes**: o Lord do Vazio (onda 10) tem 1600 de vida base, 25% de
  armadura e tira 6 vidas; o Lord do Vazio Primordial (onda 20) tem 2800 de
  vida base, 30% de armadura e tira 8 vidas. Vida, velocidade e recompensa
  dos inimigos crescem por onda em `waves.py` (`HP_GROWTH`, `SPEED_GROWTH`,
  `REWARD_GROWTH`; o chefe da onda 10 usa `BOSS_HP_GROWTH`).
- **Balanceamento**: ajustado com `tools/autoplay.py` (bot em perfil de
  jogador sistemático) e varredura com `tools/sweep.py`.
- **Performance**: todo o desenho é feito num canvas interno de 640x360 e
  escalado uma única vez para a janela por `main.py` (`App._present`).

## Licença

MIT. Veja [LICENSE](LICENSE).
