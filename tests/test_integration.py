"""Test d'intégration contre le VRAI daemon Quieta (port 8786).

Se skippe automatiquement si le daemon est injoignable, donc sans danger en CI.
À lancer depuis un terminal normal (hors sandbox) avec le daemon lancé :

    .venv/bin/python -m pytest tests/test_integration.py -v -s
"""

from __future__ import annotations

import pytest

from quieta_guardrail import Quieta
from quieta_guardrail.client import EngineClient, QuietaEngineError

SAMPLE = "Mon email est jean@example.com et mon tel +33 6 12 34 56 78"


def test_real_daemon_anonymize():
    guardrail = Quieta(engine=EngineClient(timeout=15))
    try:
        out = guardrail.validate(SAMPLE)
    except QuietaEngineError as exc:
        pytest.skip(f"daemon Quieta indisponible: {exc}")

    # Trace pour inspection visuelle (pytest -s)
    print("\nanonymisé :", out.modified_text)
    print("mapping   :", (out.extra or {}).get("mapping"))
    print("entités   :", [(s.label, s.text) for s in out.spans])

    # Le résultat vient bien du moteur réel (raw = AnonymizeTextOutput)
    assert out.raw is not None
    assert "anonymized_text" in out.raw
    # Si des entités ont été détectées, la donnée en clair ne doit plus être là
    if out.spans:
        assert not out.valid
        assert "jean@example.com" not in out.modified_text
