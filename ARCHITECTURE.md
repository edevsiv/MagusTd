# Arquitetura do MagusTD

Visão geral do desenho interno do jogo e de como estendê-lo. Para instalar,
jogar e gerar builds, veja o [README.md](README.md).

## Visão geral

O MagusTD é um tower defense monolítico em Python 3.12 + pygame-ce, sem
assets externos de imagem ou áudio: sprites e sons são gerados por código no
boot. Todo o frame é desenhado num canvas interno de 640x360
(`magustd/config.py`: `W`, `H`) e depois escalado para a janela com
*nearest-neighbour*, que é o que produz o visual de pixel art nítido.

```mermaid
flowchart TD
    Main["main.py / App<br/>janela, escala, save, loop 60 FPS"]
    Game["game.py / Game<br/>máquina de estados + simulação + HUD"]
    Config["config.py<br/>paleta, geometria, catálogos"]
    Map["mapdata.py<br/>estrada, células livres, waypoints"]
    Waves["waves.py<br/>20 ondas + escalonamento"]
    Entities["entities.py<br/>Enemy, Tower, Projectile, efeitos"]
    Art["art.py + pixel.py + font.py<br/>render procedural"]
    Audio["audio.py<br/>SFX + trilha sintetizados"]
    UI["ui.py<br/>botões, tooltips, chips"]

    Main --> Game
    Game --> Config
    Game --> Map
    Game --> Waves
    Game --> Entities
    Game --> Art
    Game --> Audio
    Game --> UI
    Entities --> Waves
    Entities --> Config
```

## Loop principal e máquina de estados

`main.py` concentra a casca da aplicação: inicializa o pygame (áudio em
44100 Hz), cria a janela redimensionável, gera a arte (`Art`) e o áudio
(`Audio`), carrega o save (`settings.json` ao lado do executável, ou da
`main.py` em modo código) e roda o loop:

1. `clock.tick(FPS)` com `dt` limitado a 50 ms;
2. eventos (teclado, mouse, resize, fullscreen `F11`/`Alt+Enter`);
3. conversão da posição do mouse para o canvas (`_to_canvas`);
4. `game.update(dt)` → `game.draw()` → `_present()` (escala + flip).

O `--selftest` troca os drivers SDL por `dummy` e roda
`selftest(app)`: uma partida simulada de 45s de frames que chama ondas,
posiciona torres e imprime o estado — é o smoke test usado no build.

`Game` (`magustd/game.py`) é a máquina de estados. `state` vale um de
`title`, `howto`, `playing`, `paused`, `victory`, `defeat` (a pausa de jogo
também é um flag `paused` dentro de `playing` para os atalhos `P`/`Esc`).
A entrada chega por `on_key` e `on_click`; ambas tratam tanto mouse/cliques
nos painéis quanto o modo teclado (cursor de célula com setas + `Enter`).

## Fluxo de dados de uma partida

```mermaid
sequenceDiagram
    participant G as Game
    participant W as waves.py
    participant E as Enemy/Tower/Projectile
    G->>W: build_spawn_queue(onda)
    W-->>G: fila (instante, tipo) ordenada
    loop a cada frame (update, dt × velocidade)
        G->>G: spawna_queue vencida vira Enemy nos WAYPOINTS
        G->>E: enemy.update (mover, slow, burn, vazar)
        G->>E: tower.update (buff do obelisco, alvo, disparo)
        G->>E: projectile.update (perseguir, explodir/área)
        G->>G: efeitos, partículas, cooldowns de magia
    end
    G->>G: fila vazia e sem inimigos → _finish_wave (+ouro, preparo de 2s)
    G->>G: draw em camadas: mapa → torres → inimigos → efeitos → HUD
```

Detalhes do fluxo:

- **Spawn**: `_start_wave` incrementa a onda, chama
  `_adjust_path_for_wave()` e monta a fila com `build_spawn_queue`. Durante
  `update`, itens da fila cujo instante chegou viram `Enemy(kind, onda,
  WAYPOINTS)` (stats escalados por `waves.scaled`).
- **Sem pausa entre ondas**: ao limpar a onda, `_finish_wave` paga o bônus,
  põe `prep_timer = 2.0` e reajusta o caminho. Quando o timer zera, a
  próxima onda começa sozinha; `Espaço`/botão antecipa e rende bônus
  (`CALL_BONUS` por segundo restante, teto `CALL_BONUS_MAX`).
- **Caminho**: `mapdata.py` define a estrada como cantos percorridos por
  `_walk_corners`; `WAYPOINTS` são os centros das células mais entrada/saída.
  `_adjust_path_for_wave` recalcula o ponto de saída ao final de cada onda.
  `BLOCKED = PATH_CELLS ∪ POND ∪ árvores/rochas`; `BUILDABLE` é o resto da
  grade 16x12.
- **Combate**: `Tower.update` pede o alvo a `Game.find_target` (o inimigo em
  alcance com maior `dist` percorrida). Arcano/Gelo/Chamas geram
  `Projectile` homing (com splash/slow/burn conforme o nível); Tempestade
  chama `chain_lightning` direto; o Obelisco Rúnico só emite aura
  (`buff_for` soma dano/velocidade às torres no raio). Efeitos são objetos
  com `update(dt, game)` / `draw(surf)` (`Ring`, `Lightning`, `Meteor`,
  `Flash`, `FloatText`, `Particle`).
- **Magias**: `Game._activate_spell`/`_cast_spell` cuidam de Q/W/E/R/T com
  cooldown individual em `spell_cd`; Q e R entram em modo de mira
  (`spell_mode`), o clique/`Enter` confirma. O Domínio do Tempo (T) aplica
  lentidão global e reduz `Game.speed`.
- **Fim de partida**: vazar até `lives <= 0` → `defeat`; limpar a onda 20 →
  `victory`. A pontuação combina abates, vidas restantes, ouro guardado e
  bônus de vitória; o recorde vai para o save via `write_settings`.

## Módulos e responsabilidades

| Arquivo | Responsabilidade |
| --- | --- |
| `main.py` | janela/escala/save/loop; `--selftest` headless |
| `magustd/config.py` | paleta `PAL`, geometria (canvas, grade, sidebar), economia e catálogos `TOWERS` (5×5 níveis), `SPELLS` (5), `ENEMIES` (13) |
| `magustd/game.py` | estados, entrada, construção/upgrade/venda, magias, ondas, combate, HUD, telas |
| `magustd/entities.py` | `Enemy` (slow/burn/armadura), `Tower`, `Projectile`, efeitos e partículas |
| `magustd/waves.py` | `WAVES` (20 ondas como grupos tipo/qtd/intervalo/atraso), escalonamento (`scaled`), bônus e fila de spawn |
| `magustd/mapdata.py` | estrada/`PATH_CELLS`, lago, props, `WAYPOINTS`, `BUILDABLE`, tochas e reflexos |
| `magustd/art.py` | todos os sprites procedurais: terreno, props, torres por nível, inimigos por tipo, projéteis, ícones de magia, portais |
| `magustd/audio.py` | síntese de SFX (`_sound`/`_mix` com `array`) e trilha chiptune procedural (menu/batalha) |
| `magustd/pixel.py` | primitivas de desenho: retângulos, painéis, glow, outline, círculo de cooldown |
| `magustd/font.py` | fonte bitmap 5x7; acentos compostos em runtime |
| `magustd/ui.py` | botões, tooltips, chips e dicas de tecla usados pelo HUD |
| `tools/autoplay.py` / `sweep.py` | bot de balanceamento e varredura de dificuldade |
| `tools/smoke.py` | verificações dirigidas headless de lógica do `Game` |
| `tools/shots.py` | captura os screenshots de `screenshots/` |
| `tools/make_icon.py` | gera `assets/icon.png` (e derivados) a partir do sprite da torre arcana |

## Decisões técnicas

- **Pixel art 640x360 escalado**: renderizar pequeno e escalar com
  nearest-neighbour (com *snap* para múltiplo inteiro quando cabe) é mais
  barato e mantém os pixels uniformes em qualquer janela; o mapa ocupa
  480x360 (grade 16x12 de tiles de 30px) e a sidebar, 160px.
- **Sem assets externos**: arte procedural (`art.py`/`pixel.py`) e áudio
  sintetizado (`audio.py`, só biblioteca padrão) eliminam dependência de
  arquivos e de licenças de terceiros; o custo é algum tempo de boot,
  mascarado pelas telas de loading em `main.py`.
- **Configuração orientada a dados**: torres, magias e inimigos são tabelas
  em `config.py`; balanceamento vive em `waves.py`. Os níveis de torre são
  listas de 5 dicts (`dmg`, `range`, `cd`, `proj`, extras) + lista de upgrade.
- **Simulação desacoplada da renderização**: `update` só avança estado;
  `draw` só desenha o canvas. Isso permite rodar o jogo headless nos testes
  (`--selftest`, `tools/smoke.py`, `tools/autoplay.py`).
- **Save tolerante a erro**: `load_settings`/`write_settings` engolem
  `OSError`/`ValueError` — sem save válido, o jogo roda com recorde zerado.

## Como estender

### Nova torre

1. Adicione a entrada em `TOWERS` (`magustd/config.py`) com `name`, `short`,
   `cost`, `color`, `desc`, os 5 níveis em `levels` e os 4 preços em
   `upgrade`; inclua o tipo em `TOWER_ORDER` (define a ordem dos cards e dos
   atalhos `1`–`5`).
2. Desenhe os sprites em `magustd/art.py` e registre-os no dicionário de
   torres da classe `Art` (um sprite por nível, se quiser variação visual).
3. Comportamento especial: trate o `kind` em `Tower.fire`
   (`entities.py`, ex.: ataque instantâneo como a Tempestade) ou em
   `Game.buff_for` (ex.: aura como o Obelisco). Extras de nível (ex.: novo
   status) devem ser aplicados em `Projectile.explode`/`Game.damage_area`.

### Novo inimigo

1. Adicione a entrada em `ENEMIES` (`config.py`) com `hp`, `speed`, `armor`,
   `reward`, `lives`, `size`, `color` (e opcionais como `slow_immune`).
2. Desenhe os 2 frames em `art.py` e registre em `Art.enemies`.
3. Habilidade nova (ex.: dividir ao morrer): trate em `Enemy.take_damage` ou
   `Game.on_kill` (`game.py`).
4. Coloque o tipo nas ondas em `waves.py` (`WAVES`) e, se quiser que ele
   apareça na prévia da próxima onda, em `preview`. Rode os testes headless.

### Nova magia

1. Adicione a entrada em `SPELLS` (`config.py`) com `name`, `key`, `cd`,
   `color`, `desc` e inclua a tecla no mapa de `Game.on_key` e em
   `_activate_spell`/`_cast_spell` (`game.py`). Magia com mira entra em
   `spell_mode`, como Meteoro/Raio de Corrente.
2. Desenhe o ícone em `art.py` e registre em `spell_icons`.
3. A barra lateral já enumera `SPELLS` para desenhar os botões; cooldowns
   individuais já são tratados por `spell_cd`.

### Nova onda / rebalancear

Edite `WAVES` em `magustd/waves.py` (grupos `tipo, qtd, intervalo, atraso`)
e, se precisar, as constantes `HP_GROWTH`, `BOSS_HP_GROWTH`, `SPEED_GROWTH`,
`REWARD_GROWTH`. Valide com `tools/autoplay.py` e `tools/sweep.py` antes de
considerar o balanceamento pronto.

## Testes e ferramentas

| Comando | Para quê |
| --- | --- |
| `.venv/bin/python main.py --selftest` | partida simulada headless (mesmo teste do build) |
| `.venv/bin/python tools/smoke.py` | verificações dirigidas: build/upgrade/venda, magias, pausa, vitória/derrota, recorde |
| `.venv/bin/python tools/autoplay.py` | partida completa com bot, para balanceamento |
| `.venv/bin/python tools/shots.py` | regenera os PNGs de `screenshots/` |

## Limitações conhecidas / notas

- O catálogo `ENEMIES` e a arte em `art.py` definem 13 tipos; as 20 ondas usam
  um subconjunto deles (incluindo `boss` na onda 10 e `boss_void`/`golem_heavy`/
  `wraith_drain` na onda 20). Para incluir outros tipos nas ondas, edite
  `WAVES` em `waves.py` (a prévia `waves.preview()` lista os tipos presentes).
- As cinco magias têm cooldown individual. R (Raio de Corrente) e T (Domínio do
  Tempo) estão posicionadas como magias de reta final (a partir da onda 15 no
  desenho de jogo), mas o código atual não impõe trava de onda — elas podem ser
  usadas quando o cooldown permitir.
- O preparo inicial da partida usa `PREP_TIME` (8s, `config.py`); o preparo de 2s vale
  entre ondas (`_finish_wave`), mantendo o ritmo contínuo.
