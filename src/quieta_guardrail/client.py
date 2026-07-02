"""Client vers le moteur Quieta.

L'adaptateur guardrail ne parle jamais directement au moteur : il passe par
l'interface :class:`QuietaEngine`. Cela permet (a) d'injecter un faux moteur dans
les tests, (b) de changer de transport sans toucher à l'adaptateur.

`EngineClient` parle le protocole MCP (JSON-RPC + SSE) au daemon Quieta local,
sur ``https://127.0.0.1:8786/mcp`` — exactement comme le fait `McpHttpClient` en
Rust (handshake initialize → Mcp-Session-Id → notifications/initialized →
tools/call). Le daemon expose l'outil ``anonymize_text``.
"""

from __future__ import annotations

import json
import logging
import ssl
import urllib.request
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from ._locale import t
from ._platform import current_platform
from .manifest import ManifestError, fetch_manifest, resolve_artifact

log = logging.getLogger("quieta_guardrail.client")

# Le daemon Quieta local écoute par défaut sur ce port (TLS self-signed).
DEFAULT_BASE_URL = "https://127.0.0.1:8786"

# Le daemon présente un certificat auto-signé sur le loopback → on ne vérifie pas.
_SSL_CTX = ssl.create_default_context()
_SSL_CTX.check_hostname = False
_SSL_CTX.verify_mode = ssl.CERT_NONE


@dataclass
class AnonymizeResult:
    """Résultat d'une anonymisation, normalisé pour l'adaptateur."""

    anonymized_text: str
    # spans détectés : [{"start": int, "end": int, "label": str, "text": str, "score": float|None}]
    spans: list[dict] = field(default_factory=list)
    # mapping alias -> valeur originale (info ; la désanonymisation réelle est faite par le daemon)
    mapping: dict[str, str] = field(default_factory=dict)
    # payload brut du moteur, reversé tel quel dans GuardrailOutput.raw
    raw: dict | None = None


@runtime_checkable
class QuietaEngine(Protocol):
    """Contrat minimal attendu du moteur par l'adaptateur."""

    def anonymize(self, text: str) -> AnonymizeResult: ...

    def deanonymize(self, text: str, mapping: dict[str, str]) -> str: ...


class QuietaEngineError(RuntimeError):
    """Erreur de communication avec le daemon Quieta."""


class EngineClient:
    """Client MCP réel vers le daemon Quieta (JSON-RPC/SSE sur /mcp)."""

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        *,
        language: str = "fr",
        timeout: float = 600.0,
    ) -> None:
        self.url = base_url.rstrip("/") + "/mcp"
        self.language = language
        self.timeout = timeout
        self._session_id: str | None = None

    # -- transport -----------------------------------------------------------

    def _post(self, body: dict, *, session_id: str | None = None) -> tuple[str | None, str]:
        data = json.dumps(body).encode()
        req = urllib.request.Request(self.url, data=data, method="POST")  # noqa: S310
        req.add_header("Content-Type", "application/json")
        req.add_header("Accept", "application/json, text/event-stream")
        if session_id:
            req.add_header("Mcp-Session-Id", session_id)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout, context=_SSL_CTX) as resp:
                sid = resp.headers.get("mcp-session-id")
                raw = resp.read().decode("utf-8", "replace")
        except Exception as exc:  # pragma: no cover - dépend du daemon
            # Erreur bas niveau, légère (pas de fetch manifest ici) : le guidage
            # localisé est produit une seule fois dans anonymize().
            raise QuietaEngineError(f"daemon injoignable sur {self.url}: {exc}") from exc
        return sid, raw

    def _ensure_session(self) -> None:
        if self._session_id:
            return
        init = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "quieta-guardrail", "version": "0.1.0"},
            },
        }
        log.info("MCP initialize → %s", self.url)
        sid, _ = self._post(init)
        if not sid:
            raise QuietaEngineError("le daemon n'a pas renvoyé de Mcp-Session-Id")
        self._session_id = sid
        log.info("MCP session ouverte (id=%s…)", sid[:8])
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"}, session_id=sid)

    def _call_tool(self, name: str, arguments: dict) -> dict:
        self._ensure_session()
        body = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
        _, raw = self._post(body, session_id=self._session_id)
        payload = _extract_jsonrpc(raw, expected_id=2)
        if "error" in payload:
            msg = payload["error"].get("message", "inconnue")
            raise QuietaEngineError(f"erreur outil {name}: {msg}")
        # convention Quieta : result.content[0].text = JSON string de la sortie
        text = payload["result"]["content"][0]["text"]
        return json.loads(text)

    # -- API moteur ----------------------------------------------------------

    def anonymize(self, text: str) -> AnonymizeResult:
        log.info("tools/call anonymize_text (%d car., lang=%s)", len(text), self.language)
        try:
            out = self._call_tool("anonymize_text", {"text": text, "language": self.language})
        except QuietaEngineError:
            # Serveur absent → avertissement localisé (avec lien de téléchargement), une fois.
            msg = server_guidance()
            log.warning(msg)
            raise QuietaEngineError(msg) from None
        entities = out.get("entities", [])
        log.info("réponse : %d entité(s) détectée(s), changed=%s", len(entities), out.get("changed"))
        return AnonymizeResult(
            anonymized_text=out.get("anonymized_text", text),
            spans=[
                {
                    "start": e["start"],
                    "end": e["end"],
                    "label": e.get("entity_type"),
                    "text": e.get("source_text"),
                    "score": None,
                }
                for e in entities
            ],
            mapping={e["alias"]: e["source_text"] for e in entities},
            raw=out,
        )

    def deanonymize(self, text: str, mapping: dict[str, str] | None = None) -> str:
        # Quieta résout les alias côté daemon ; `mapping` est ignoré (info seulement).
        out = self._call_tool("deanonymize_text", {"text": text, "language": self.language})
        return out.get("deanonymized_text", text)


def _extract_jsonrpc(raw: str, *, expected_id: int) -> dict:
    """Extrait la réponse JSON-RPC finale d'un corps SSE ou JSON direct."""
    raw = raw.strip()
    if raw.startswith("data:") or "\ndata:" in raw:
        for line in raw.splitlines():
            line = line.strip()
            if not line.startswith("data:"):
                continue
            data = line[len("data:") :].strip()
            if not data or data == "[DONE]":
                continue
            try:
                v = json.loads(data)
            except json.JSONDecodeError:
                continue
            method = v.get("method", "")
            if isinstance(method, str) and method.startswith("notifications/"):
                continue
            if v.get("id") == expected_id and ("result" in v or "error" in v):
                return v
        raise QuietaEngineError("flux SSE terminé sans réponse JSON-RPC finale")
    return json.loads(raw)


def is_server_running(base_url: str = DEFAULT_BASE_URL, *, timeout: float = 3.0) -> bool:
    """True si le daemon Quieta répond à un handshake MCP (timeout court)."""
    try:
        EngineClient(base_url, timeout=timeout)._ensure_session()
        return True
    except Exception:
        return False


def server_guidance(*, manifest_url: str | None = None) -> str:
    """Message localisé indiquant quoi faire quand le serveur n'est pas lancé.

    - build dispo pour la plateforme → invite à télécharger (avec l'URL) ;
    - pas de build → « pas encore prêt pour votre plateforme » ;
    - manifest injoignable → message générique.
    """
    plat = current_platform()
    try:
        manifest = fetch_manifest(manifest_url) if manifest_url else fetch_manifest()
    except ManifestError as exc:
        return t("manifest_unreachable", error=str(exc))
    try:
        art = resolve_artifact(manifest, version="latest")
    except ManifestError:
        return t("platform_not_ready", platform=str(plat))
    return t("server_not_running", platform=str(plat), url=art.url)


class FakeQuietaEngine:
    """Moteur factice pour les tests : anonymise emails et numéros de tél. par regex.

    Suffisant pour valider le pipeline d'adaptation sans dépendre du daemon.
    NE PAS confondre avec le vrai moteur : ses alias ([EMAIL_1]...) ne sont pas
    ceux de Quieta.
    """

    import re as _re

    _EMAIL = _re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
    _PHONE = _re.compile(r"(?:\+\d{1,3}[ .-]?)?(?:\d[ .-]?){8,}\d")

    def anonymize(self, text: str) -> AnonymizeResult:
        spans: list[dict] = []
        mapping: dict[str, str] = {}
        out = text
        counter = {"EMAIL": 0, "PHONE": 0}

        for label, rx in (("EMAIL", self._EMAIL), ("PHONE", self._PHONE)):
            for m in rx.finditer(text):
                counter[label] += 1
                alias = f"[{label}_{counter[label]}]"
                original = m.group(0)
                mapping[alias] = original
                spans.append(
                    {"start": m.start(), "end": m.end(), "label": label, "text": original, "score": 1.0}
                )
                out = out.replace(original, alias)

        return AnonymizeResult(anonymized_text=out, spans=spans, mapping=mapping, raw={"engine": "fake"})

    def deanonymize(self, text: str, mapping: dict[str, str]) -> str:
        for alias, original in mapping.items():
            text = text.replace(alias, original)
        return text


__all__ = [
    "AnonymizeResult",
    "DEFAULT_BASE_URL",
    "EngineClient",
    "FakeQuietaEngine",
    "QuietaEngine",
    "QuietaEngineError",
    "is_server_running",
    "server_guidance",
]
