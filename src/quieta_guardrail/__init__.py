"""quieta-guardrail : Quieta (anonymisation PII) exposé via l'interface any-guardrail.

Une lib reste une lib : elle n'installe/ne lance rien. Elle appelle le serveur
Quieta local s'il tourne ; sinon elle logue un avertissement localisé avec le
lien de téléchargement adapté à la plateforme.
"""

from __future__ import annotations

import logging
import sys

from ._locale import detect_language, t
from .adapter import Quieta
from .client import (
    AnonymizeResult,
    EngineClient,
    FakeQuietaEngine,
    QuietaEngine,
    QuietaEngineError,
    is_server_running,
    server_guidance,
)
from .manifest import Artifact, fetch_manifest, resolve_artifact

__version__ = "0.1.0"

# Best practice librairie : handler nul par défaut, l'appelant décide.
logging.getLogger("quieta_guardrail").addHandler(logging.NullHandler())


def enable_logging(level: int = logging.INFO) -> None:
    """Active l'affichage des logs quieta_guardrail sur stderr.

    En usage `python -c` :  import quieta_guardrail; quieta_guardrail.enable_logging()
    """
    lg = logging.getLogger("quieta_guardrail")
    lg.setLevel(level)
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("[quieta-guardrail] %(message)s"))
    lg.addHandler(handler)


# Chemin où AnyGuardrail.create() va chercher la classe (cf. _get_guardrail_class).
_EXPECTED_MODULE_PATH = "any_guardrail.guardrails.quieta.quieta"


def register() -> None:
    """Rend :class:`Quieta` résoluble par ``AnyGuardrail.create`` (voir README)."""
    from . import adapter

    sys.modules.setdefault(_EXPECTED_MODULE_PATH, adapter)


__all__ = [
    "AnonymizeResult",
    "Artifact",
    "EngineClient",
    "FakeQuietaEngine",
    "Quieta",
    "QuietaEngine",
    "QuietaEngineError",
    "detect_language",
    "enable_logging",
    "fetch_manifest",
    "is_server_running",
    "register",
    "resolve_artifact",
    "server_guidance",
    "t",
]
