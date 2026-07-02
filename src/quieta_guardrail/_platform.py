"""Détection de la plateforme courante, au format utilisé par le manifest.

Le manifest décrit chaque build par deux champs séparés :
  * ``platform``     : ``macos`` | ``linux`` | ``windows``
  * ``architecture`` : ``arm`` | ``x64``
"""

from __future__ import annotations

import platform
import subprocess
from dataclasses import dataclass


class UnsupportedPlatformError(RuntimeError):
    """La plateforme courante n'a pas d'artefact Quieta connu."""


_OS_MAP = {
    "darwin": "macos",
    "linux": "linux",
    "windows": "windows",
}

_ARCH_MAP = {
    "arm64": "arm",
    "aarch64": "arm",
    "x86_64": "x64",
    "amd64": "x64",
}


@dataclass(frozen=True)
class Platform:
    """(platform, architecture) tels qu'attendus dans le manifest."""

    platform: str  # macos | linux | windows
    architecture: str  # arm | x64

    def __str__(self) -> str:
        return f"{self.platform}/{self.architecture}"


def current_platform() -> Platform:
    """Détecte la plateforme courante.

    Raises:
        UnsupportedPlatformError: si l'OS ou l'architecture n'est pas mappé.
    """
    system = platform.system().lower()
    machine = platform.machine().lower()

    os_name = _OS_MAP.get(system)
    arch = _ARCH_MAP.get(machine)

    # Sous Rosetta, un process Intel sur un Mac Apple Silicon voit "x86_64".
    # On corrige pour cibler le vrai matériel (arm) et non l'émulation.
    if os_name == "macos" and arch == "x64" and _is_rosetta():
        arch = "arm"

    if os_name is None or arch is None:
        raise UnsupportedPlatformError(
            f"Plateforme non supportée: system={system!r} machine={machine!r}"
        )
    return Platform(platform=os_name, architecture=arch)


def _is_rosetta() -> bool:
    """True si le process courant tourne sous Rosetta 2 (Intel sur Apple Silicon)."""
    try:
        out = subprocess.run(
            ["sysctl", "-n", "sysctl.proc_translated"],
            capture_output=True,
            text=True,
            timeout=2,
        )
    except Exception:
        return False
    return out.stdout.strip() == "1"
