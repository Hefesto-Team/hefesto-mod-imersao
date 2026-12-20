#!/bin/bash
set -u
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ARVORE="${HEFESTO_ARVORE:?diga HEFESTO_ARVORE, a árvore do Hefesto que desenha}"
PY="${HEFESTO_PY:-$ARVORE/.venv/bin/python}"
DE_VERDADE="$HOME"
LAR="$(mktemp -d "${TMPDIR:-/tmp}/lar-gerar.XXXXXX")" || exit 1
trap 'rm -rf "$LAR"' EXIT
export HOME="$LAR" XDG_CONFIG_HOME="$LAR/.config" XDG_DATA_HOME="$LAR/.local/share"
export XDG_STATE_HOME="$LAR/.local/state" XDG_CACHE_HOME="$LAR/.cache"
export PYTHONDONTWRITEBYTECODE=1 HEFESTO_ARVORE="$ARVORE" PYTHONPATH="$ARVORE/src"
export HEFESTO_ENSAIO="$LAR/ensaio"
case "$HOME" in */lar-gerar.*) ;; *) echo "GUARDA: HOME=$HOME não é o de mentira"; exit 1 ;; esac
[ "$HOME" != "$DE_VERDADE" ] || { echo "GUARDA: o lar é o de verdade"; exit 1; }
mkdir -p "$HEFESTO_ENSAIO"
"$PY" "$ARVORE/src/hefesto_dualsense4unix/interface/aba07.py" >/dev/null || exit 1
"$PY" "$AQUI/gerar_a_janela.py" "$@"
