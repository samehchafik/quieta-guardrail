"""CLI : `quieta-guardrail status | doctor` — diagnostic (lib passive)."""

from __future__ import annotations

import argparse
import logging
import sys

from ._locale import t
from ._platform import current_platform
from .client import is_server_running, server_guidance


def _setup_logging(verbose: bool) -> None:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("[quieta-guardrail] %(message)s"))
    lg = logging.getLogger("quieta_guardrail")
    lg.setLevel(logging.DEBUG if verbose else logging.INFO)
    lg.addHandler(handler)


def _cmd_status(args: argparse.Namespace) -> int:
    if is_server_running():
        print(t("server_ok"))
        return 0
    # serveur absent → message localisé + lien de téléchargement
    print(server_guidance(manifest_url=args.manifest_url))
    return 1


def _cmd_doctor(args: argparse.Namespace) -> int:
    print(t("doctor_platform", platform=str(current_platform())))
    running = is_server_running()
    print(t("server_ok") if running else server_guidance(manifest_url=args.manifest_url))
    return 0 if running else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="quieta-guardrail")
    parser.add_argument("-v", "--verbose", action="store_true", help="logs détaillés (DEBUG)")
    parser.add_argument("--manifest-url", default=None, help="URL alternative du manifest")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="le serveur Quieta est-il lancé ? sinon, quoi faire").set_defaults(
        func=_cmd_status
    )
    sub.add_parser("doctor", help="diagnostic complet (plateforme + serveur)").set_defaults(
        func=_cmd_doctor
    )

    args = parser.parse_args(argv)
    _setup_logging(args.verbose)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
