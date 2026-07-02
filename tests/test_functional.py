"""Test fonctionnel : Quieta se comporte comme un guardrail any-guardrail.

Utilise le moteur factice (FakeQuietaEngine) pour tourner sans le binaire réel.
Un test d'intégration contre le vrai moteur peut être ajouté séparément (marqué).
"""

from __future__ import annotations

import pytest
from any_guardrail import AnyGuardrail, Guardrail, GuardrailName, GuardrailOutput

import quieta_guardrail
from quieta_guardrail import FakeQuietaEngine, Quieta
from quieta_guardrail.client import QuietaEngineError


class _DownEngine:
    """Moteur simulant un serveur Quieta injoignable."""

    def anonymize(self, text):  # noqa: ANN001, ARG002
        raise QuietaEngineError("serveur indisponible (test)")

    def deanonymize(self, text, mapping):  # noqa: ANN001, ARG002
        return text

SAMPLE = "Contactez Jean à jean.dupont@example.com ou au +33 6 12 34 56 78."


def _guardrail() -> Quieta:
    return Quieta(engine=FakeQuietaEngine())


def test_adapter_is_a_guardrail():
    assert issubclass(Quieta, Guardrail)


def test_validate_detects_and_anonymizes():
    out = _guardrail().validate(SAMPLE)
    assert isinstance(out, GuardrailOutput)
    assert out.valid is False  # des PII ont été trouvées
    assert "jean.dupont@example.com" not in out.modified_text
    assert len(out.spans) >= 2
    assert "EMAIL" in {c.name for c in out.categories}
    assert "mapping" in (out.extra or {})
    assert out.usage is not None and out.usage.model_id == "quieta-server"


def test_server_down_does_not_crash():
    out = Quieta(engine=_DownEngine()).validate("Mon email jean@example.com")
    assert isinstance(out, GuardrailOutput)
    assert out.valid is False
    assert out.modified_text is None
    assert (out.extra or {}).get("server_available") is False


def test_clean_text_passes():
    out = _guardrail().validate("Bonjour tout le monde.")
    assert out.valid is True
    assert out.spans == []
    assert out.action is None


def test_deanonymize_roundtrip():
    g = _guardrail()
    out = g.validate(SAMPLE)
    restored = g.deanonymize(out.modified_text, out.extra["mapping"])
    assert restored == SAMPLE


# --- résolution via AnyGuardrail.create ---------------------------------------


def test_enum_has_no_quieta_member_yet():
    """État actuel : QUIETA n'existe pas dans l'enum upstream (à ajouter par PR)."""
    assert not hasattr(GuardrailName, "QUIETA")
    with pytest.raises(ValueError):
        GuardrailName("quieta")


def test_create_resolves_once_enum_member_exists():
    """Prouve que le mécanisme de résolution marche pour 'quieta'.

    register() installe le module là où create() le cherche
    (any_guardrail.guardrails.quieta.quieta). Le seul chaînon manquant en amont est
    le membre d'enum, qu'on simule ici avec un stand-in exposant `.value == "quieta"`.
    """
    quieta_guardrail.register()

    class _EnumStandIn:
        value = "quieta"

    g = AnyGuardrail.create(_EnumStandIn())
    assert isinstance(g, Quieta)
