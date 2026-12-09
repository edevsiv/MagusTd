# Contribuindo com o MagusTD

Obrigado pelo interesse! Este guia resume como rodar o projeto, testar as
mudanças e enviar contribuições. Visão geral do jogo no
[README.md](README.md); desenho interno em [ARCHITECTURE.md](ARCHITECTURE.md).

## Antes de começar

- Python 3.12 (ambiente de referência do projeto).
- pygame-ce na versão fixada em `requirements.txt` (`pygame-ce==2.5.8`).
- Para gerar builds: PyInstaller via `requirements-dev.txt`
  (o build Windows usa Wine com um Python 3.12 de Windows — veja
  `build-win.sh`).

## Rodando localmente

```bash
git clone https://github.com/edevsiv/MagusTd.git
cd MagusTd
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py
```

O jogo salva o recorde em `settings.json` ao lado de `main.py` (arquivo
ignorado pelo git; não o versione).

## Testes

Rode antes de abrir o PR — tudo headless, sem abrir janela:

```bash
.venv/bin/python main.py --selftest   # partida simulada curta
.venv/bin/python tools/smoke.py       # verificações dirigidas de lógica
.venv/bin/python -m compileall -q magustd main.py
```

Mudanças de balanceamento (torres, inimigos, ondas, magias) também devem ser
validadas com o bot:

```bash
.venv/bin/python tools/autoplay.py    # partida completa automática
.venv/bin/python tools/sweep.py       # varredura de dificuldade
```

Se a mudança for visual, regenere as capturas com
`.venv/bin/python tools/shots.py` e confira `screenshots/` antes/depois.

## Fluxo de contribuição

1. Faça um *fork* e crie uma branch a partir da branch padrão:
   `git checkout -b feat/nome-curto-da-mudanca`.
2. Faça a alteração em commits pequenos e legíveis (um assunto por commit,
   no imperativo, ex.: `Adiciona torre de gelo nível 5`).
3. Rode o selftest e o smoke (acima). Se mexeu em balanceamento, rode o
   autoplay e descreva o resultado no PR (ondas alcançadas, vidas restantes).
4. Atualize o `CHANGELOG.md` na seção *Não lançado* quando a mudança for
   voltada ao usuário (feature, correção, balanceamento notável).
5. Abra um *pull request* descrevendo o que mudou, como testou e, para
   mudanças visuais/de gameplay, com capturas de tela antes/depois quando
   possível.

## Estilo de código

- Seguir o estilo dos arquivos existentes: `from __future__ import annotations`
  no topo de cada módulo, type hints onde já há, nomes em inglês no código.
- Textos voltados ao jogador (UI, tooltips, `desc` dos catálogos) em
  **pt-BR** e em caixa alta curta, combinando com `magustd/font.py` (fonte
  bitmap 5x7; acentos são compostos em runtime).
- Constantes de gameplay moram em `magustd/config.py` (catálogos) e
  `magustd/waves.py` (ondas/escalonamento) — não espalhe números mágicos.
- Arte nova deve ser **procedural** (desenho em código em `magustd/art.py`),
  sem adicionar arquivos de imagem ao repositório. Áudio novo deve seguir o
  mesmo princípio em `magustd/audio.py`.
- Resolução interna fixa de 640x360: qualquer elemento novo precisa caber no
  canvas e na sidebar existente (ou justificar a mudança de layout no PR).
- Não versione artefatos gerados: `build/`, `dist/`, `*.spec`,
  `__pycache__/`, `settings.json` e `screenshots/preview/` já estão no
  `.gitignore`.

## Reportando bugs

Abra uma *issue* com:

- **Descrição**: o que aconteceu vs. o que você esperava.
- **Passos para reproduzir**: sequência exata (onda, torre, magia, tecla).
- **Ambiente**: sistema operacional, versão do build do jogo (binário Linux/
  Windows ou código) e versão do Python, se rodando do código.
- **Evidência**: captura de tela ou trecho do terminal/`--selftest`, quando
  aplicável.

Erros de balanceamento (onda impossível, torre quebrada, economia) são
também bem-vindos como issues — conte em qual onda e com qual composição de
torres, de preferência com a saída do `tools/autoplay.py`/`tools/sweep.py`.

## Licença

Ao contribuir, você concorda que sua contribuição entra sob a licença MIT do
projeto (veja [LICENSE](LICENSE)).
