"""Lecture du manifest de distribution du moteur Quieta.

Le manifest est un JSON hébergé sur https://download.quieta.ai/mcp/manifest.json.
Il déclare le nom du produit et la liste des builds disponibles (un par couple
plateforme/architecture). La version est un attribut **par build**, il n'y a pas de
version globale::

    {
      "name": "Quieta-Server",
      "builds": [
        {"platform": "macos", "architecture": "arm", "version": "2.1.11",
         "url": "...-macos-arm64.pkg",    "kind": "pkg",    "size": 127505964},
        {"platform": "linux", "architecture": "x64", "version": "2.1.11",
         "url": "...-linux-x64.tar.gz",   "kind": "tar.gz", "size": 1082059444}
      ]
    }

Champs par build : ``platform``, ``architecture``, ``version``, ``url`` (requis) ;
``kind`` et ``size`` (déduits/optionnels) ; ``sha256`` (optionnel, vérifié si présent).
``version="latest"`` sélectionne la version la plus haute pour la plateforme cible.
"""

from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass

from ._platform import Platform, current_platform

DEFAULT_MANIFEST_URL = "https://download.quieta.ai/mcp/manifest.json"

# Le serveur de download filtre les User-Agent "Python-urllib/*" (403) ; on
# s'annonce proprement (version suivie automatiquement depuis les métadonnées).
try:
    from importlib.metadata import PackageNotFoundError
    from importlib.metadata import version as _pkg_version

    _VERSION = _pkg_version("quieta-guardrail")
except Exception:  # non installé (exécution depuis les sources)
    _VERSION = "0.0.0"

USER_AGENT = f"quieta-guardrail/{_VERSION}"


class ManifestError(RuntimeError):
    """Le manifest est introuvable, illisible, ou ne couvre pas la cible demandée."""


@dataclass(frozen=True)
class Artifact:
    """Un build du moteur pour un couple (plateforme, architecture) donné."""

    name: str
    version: str
    platform: str
    architecture: str
    url: str
    kind: str  # "pkg" | "tar.gz" | "zip"
    sha256: str | None = None
    size: int | None = None

    @property
    def filename(self) -> str:
        return self.url.rsplit("/", 1)[-1]


def fetch_manifest(url: str = DEFAULT_MANIFEST_URL, *, timeout: float = 30.0) -> dict:
    """Télécharge et parse le manifest JSON."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (URL de confiance)
            data = resp.read()
    except Exception as exc:  # pragma: no cover - dépend du réseau
        raise ManifestError(f"Impossible de récupérer le manifest depuis {url}: {exc}") from exc
    try:
        return json.loads(data)
    except json.JSONDecodeError as exc:
        raise ManifestError(f"Manifest JSON invalide ({url}): {exc}") from exc


def resolve_artifact(
    manifest: dict,
    *,
    platform: Platform | None = None,
    version: str = "latest",
) -> Artifact:
    """Résout le build pour la plateforme (auto-détectée par défaut) et la version.

    Args:
        manifest: dict issu de :func:`fetch_manifest`.
        platform: :class:`Platform` cible, ou ``None`` pour auto-détecter.
        version: numéro de version d'un build, ou ``"latest"`` pour prendre la version
            la plus haute disponible sur la plateforme cible.
    """
    target = platform or current_platform()
    name = manifest.get("name", "Quieta-Server")
    builds = manifest.get("builds", [])

    matches = [
        b
        for b in builds
        if b.get("platform") == target.platform and b.get("architecture") == target.architecture
    ]
    if not matches:
        platforms = sorted({f"{b.get('platform')}/{b.get('architecture')}" for b in builds})
        raise ManifestError(f"Aucun build pour {target} (plateformes: {platforms or '∅'}).")

    if version == "latest":
        chosen = max(matches, key=lambda b: _version_key(b.get("version", "0")))
    else:
        chosen = next((b for b in matches if b.get("version") == version), None)
        if chosen is None:
            versions = sorted({b.get("version") for b in matches})
            raise ManifestError(
                f"Version {version!r} absente pour {target} (disponibles: {versions})."
            )

    return Artifact(
        name=name,
        version=chosen["version"],
        platform=chosen["platform"],
        architecture=chosen["architecture"],
        url=chosen["url"],
        kind=chosen.get("kind", _kind_from_url(chosen["url"])),
        sha256=chosen.get("sha256"),
        size=chosen.get("size"),
    )


def _version_key(v: str) -> tuple[int, ...]:
    """Clé de tri numérique tolérante (``"2.1.11"`` -> ``(2, 1, 11)``)."""
    parts = []
    for chunk in str(v).split("."):
        digits = "".join(ch for ch in chunk if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def _kind_from_url(url: str) -> str:
    lowered = url.lower()
    if lowered.endswith(".pkg"):
        return "pkg"
    if lowered.endswith(".tar.gz") or lowered.endswith(".tgz"):
        return "tar.gz"
    if lowered.endswith(".zip"):
        return "zip"
    return "unknown"
