# Changelog

Todas as mudanças relevantes do MagusTD são registradas neste arquivo.
Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/),
versionamento seguindo [SemVer](https://semver.org/lang/pt-BR/).

## [1.0.0]

Primeira versão pública: tower defense de magia em pixel art (Python 3.12 +
pygame-ce), com arte 100% procedural e áudio 100% sintetizado, resolução
interna 640x360 com escala nearest-neighbour, save local de recorde.

### Adicionado

- **5 torres com 5 níveis cada**: Cristal Arcano (dano rápido em alvo único),
  Nexo de Gelo (lentidão + dano em área), Altar de Chamas (explosão em área +
  queimadura), Torre de Tempestade (raio em cadeia) e Obelisco Rúnico (aura
  de dano/cadência para as torres ao redor).
- **13 tipos de inimigos** no catálogo: gosma, fogo-fátuo, golem, espectro,
  espectro veloz, golem pesado, gosma dividida, fogo-fátuo queimador,
  espectro drenador, golem de cristal, fogo-fátuo de choque, Lord do Vazio
  (chefe da onda 10) e Lord do Vazio Primordial (chefe final, onda 20).
- **20 ondas** com escalonamento de vida/velocidade/recompensa por onda e
  chefes nas ondas 10 e 20.
- **5 magias**: Meteoro (Q, dano alto em área com mira), Nova de Gelo (W,
  lentidão global + dano), Bênção (E, +3 vidas), Raio de Corrente (R, raios a
  até 5 alvos) e Domínio do Tempo (T, lentidão global prolongada) — R e T são
  as magias de reta final, associadas a partir da onda 15.
- **Ritmo contínuo de partida**: sem pausa automática entre ondas — preparo
  de apenas 2s entre ondas e caminho reajustado a cada onda
  (`_adjust_path_for_wave`); antecipar a onda com `Espaço` rende ouro extra.
- **Economia e progressão**: ouro por abate, bônus por onda limpa e por
  antecipação; upgrade até o nível 5 e venda com reembolso de 60%.
- **Apresentação**: tela inicial, Como Jogar, pausa, telas de vitória/derrota,
  HUD completa (loja, magias com cooldown, botão de onda) e suporte a jogar
  sem mouse (setas + `Enter`), velocidade 2x (`Tab`), fullscreen (`F11`) e
  mute (`M`).
- **Ferramentas de desenvolvimento**: `--selftest` headless,
  `tools/smoke.py` (verificações dirigidas), `tools/autoplay.py`/`sweep.py`
  (balanceamento com bot), `tools/shots.py` (screenshots) e
  `tools/make_icon.py` (ícone procedural).
- **Builds prontos**: Linux x86-64 (`MagusTD-1.0.0-linux-x64.tar.gz`) e
  Windows x64 (`MagusTD-1.0.0-windows-x64.zip`), ambos via PyInstaller
  onedir, com checksum `.sha256`; ícone em `assets/` (png/ico).
- **Documentação**: README com conteúdo e controles da versão, documento de
  arquitetura (`ARCHITECTURE.md`) e guia de contribuição
  (`CONTRIBUTING.md`).

### Notas

- A base é o catálogo em `magustd/config.py` e a tabela de ondas em
  `magustd/waves.py`. Os 13 tipos de inimigos estão no catálogo/arte; as 20
  ondas atuais usam um subconjunto (chefes nas ondas 10 e 20) e os demais já
  podem ser incluídos editando `WAVES` (ver "Limitações conhecidas / notas" em
  `ARCHITECTURE.md`).
