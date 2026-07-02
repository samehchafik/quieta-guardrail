"""Adaptateur Quieta pour any-guardrail.

Expose Quieta comme un ``Guardrail`` : ``validate(text)`` renvoie un
``GuardrailOutput`` standard. Le texte anonymisé est placé dans ``modified_text``,
les PII détectées dans ``spans``, et le mapping de désanonymisation dans ``extra``.

Note d'intégration : pour que ``AnyGuardrail.create(GuardrailName.QUIETA)`` résolve
cette classe, elle doit être importable sous
``any_guardrail.guardrails.quieta.quieta.Quieta`` ET le membre ``QUIETA`` doit
exister dans l'enum ``GuardrailName`` (côté any-guardrail). Voir ``register()``
dans ``__init__`` et la section correspondante du README.
"""

from __future__ import annotations

import time
from typing import Any

from any_guardrail import (
    CategoryResult,
    Guardrail,
    GuardrailOutput,
    GuardrailUsage,
    SpanResult,
)

from .client import EngineClient, QuietaEngine, QuietaEngineError

# Modèles/backends supportés — renseigné pour AnyGuardrail.get_supported_model().
SUPPORTED_MODELS = ["quieta-server"]


class Quieta(Guardrail):
    """Guardrail de protection des données personnelles (PII) via le moteur Quieta."""

    SUPPORTED_MODELS = SUPPORTED_MODELS

    def __init__(
        self,
        engine: QuietaEngine | None = None,
        *,
        model_id: str = "quieta-server",
        **_: Any,
    ) -> None:
        # Par défaut : le VRAI moteur (daemon Quieta local sur :8786). Les tests
        # injectent explicitement un FakeQuietaEngine pour tourner hors-ligne.
        self.engine: QuietaEngine = engine or EngineClient()
        self.model_id = model_id

    def validate(self, input_text: str, **_: Any) -> GuardrailOutput:  # type: ignore[override]
        start = time.perf_counter()
        try:
            result = self.engine.anonymize(input_text)
        except QuietaEngineError as exc:
            # Serveur Quieta indisponible : on NE crashe PAS. Verdict fail-closed
            # (on n'a pas pu protéger le texte → non validé), avec un signal clair.
            latency_ms = (time.perf_counter() - start) * 1000.0
            return GuardrailOutput(
                valid=False,
                score=None,
                categories=[],
                spans=[],
                modified_text=None,
                explanation=str(exc),
                action=None,
                usage=GuardrailUsage(model_id=self.model_id, latency_ms=latency_ms),
                extra={"server_available": False},
                raw=None,
            )
        latency_ms = (time.perf_counter() - start) * 1000.0

        spans = [
            SpanResult(
                start=s["start"],
                end=s["end"],
                text=s.get("text"),
                label=s.get("label"),
                score=s.get("score"),
            )
            for s in result.spans
        ]

        # Une catégorie par type de PII rencontré (EMAIL, PHONE, ...).
        by_label: dict[str, int] = {}
        for s in result.spans:
            label = s.get("label", "PII")
            by_label[label] = by_label.get(label, 0) + 1
        categories = [
            CategoryResult(name=label, triggered=True, score=1.0, description=f"{n} occurrence(s)")
            for label, n in sorted(by_label.items())
        ]

        found = len(spans) > 0
        return GuardrailOutput(
            valid=not found,
            score=1.0 if found else 0.0,
            categories=categories,
            spans=spans,
            modified_text=result.anonymized_text,
            explanation=(
                f"{len(spans)} donnée(s) personnelle(s) détectée(s) et anonymisée(s)."
                if found
                else "Aucune donnée personnelle détectée."
            ),
            action="anonymize" if found else None,
            usage=GuardrailUsage(model_id=self.model_id, latency_ms=latency_ms),
            # Le mapping permet à l'appelant de désanonymiser la réponse du LLM ensuite.
            extra={"mapping": result.mapping},
            raw=result.raw,
        )

    def deanonymize(self, text: str, mapping: dict[str, str]) -> str:
        """Restaure les PII dans un texte (typiquement la réponse du LLM)."""
        return self.engine.deanonymize(text, mapping)


__all__ = ["Quieta", "SUPPORTED_MODELS"]
