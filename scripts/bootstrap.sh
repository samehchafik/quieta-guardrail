#!/usr/bin/env bash
# Prépare un environnement de dev : venv Python 3.12 (ou 3.11), any-guardrail,
# quieta-guardrail en editable, puis lance les tests.
set -euo pipefail

cd "$(dirname "$0")/.."

# 1. Choix de l'interpréteur (3.12 puis 3.11)
PY=""
for cand in python3.12 python3.11; do
  if command -v "$cand" >/dev/null 2>&1; then PY="$cand"; break; fi
done
if [ -z "$PY" ]; then
  echo "Python 3.11 ou 3.12 requis, introuvable." >&2
  exit 1
fi
echo ">> Interpréteur : $($PY --version)"

# 2. venv
if [ ! -d .venv ]; then
  "$PY" -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate

# 3. Dépendances : any-guardrail + le paquet en editable (avec extras dev)
python -m pip install --upgrade pip >/dev/null
python -m pip install -e ".[dev]"

# 4. Tests fonctionnels
pytest
