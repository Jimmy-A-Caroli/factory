#!/usr/bin/env bash
set -euo pipefail
if [[ $# -lt 2 || ! "$1" =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]; then
  echo "Uso: bash scripts/task-env.sh TASK_ID create|run [comando ...]" >&2
  exit 2
fi
task_id="$1"
action="$2"
shift 2
prefix="$PWD/.factory-env/$task_id"
if [[ -n "${CONDA_EXE:-}" ]]; then
  conda_bin="$CONDA_EXE"
elif command -v conda >/dev/null; then
  conda_bin="$(command -v conda)"
elif [[ -x "$HOME/miniforge3/bin/conda" ]]; then
  conda_bin="$HOME/miniforge3/bin/conda"
else
  echo "Conda non disponibile" >&2
  exit 1
fi
case "$action" in
  create)
    [[ ! -e "$prefix" ]] || { echo "Ambiente già esistente: $prefix" >&2; exit 1; }
    "$conda_bin" create --yes --copy --prefix "$prefix" --clone Main
    ;;
  run)
    [[ $# -gt 0 ]] || { echo "Comando mancante" >&2; exit 2; }
    [[ -d "$prefix/conda-meta" ]] || { echo "Ambiente task assente" >&2; exit 1; }
    "$conda_bin" run --prefix "$prefix" --no-capture-output "$@"
    ;;
  *) echo "Azione sconosciuta" >&2; exit 2 ;;
esac
