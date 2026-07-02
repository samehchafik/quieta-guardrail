# quieta-guardrail

Use [Quieta](https://quieta.ai) — **on-device PII anonymization** — through the
[`any-guardrail`](https://github.com/mozilla-ai/any-guardrail) interface.

`quieta-guardrail` is a thin, open-source Python wrapper **around
`quieta-server`** — the local Quieta engine that does the actual anonymization on
your machine (your data never leaves your device). This library does not contain
the engine; it only speaks to `quieta-server` over its local MCP endpoint.

`quieta-server` is distributed separately. If it is not running, the library
does not fail silently: it points you to the right download for your platform.
The quickest way to check and get that link is the built-in status command:

```bash
quieta-guardrail status
# → "Quieta server is not running. Download the latest version for macos/arm: https://…"
```

```python
from quieta_guardrail import Quieta

guardrail = Quieta()
out = guardrail.validate("My email is jean@example.com")

out.valid          # False → PII was found
out.modified_text  # "My email is  Q-EML-AC2Q"   ← anonymized text to send to the LLM
out.spans          # detected PII spans
out.extra["mapping"]  # {"...Q-EML-AC2Q": "jean@example.com"}  (to de-anonymize the reply)
```

Every guardrail returns the same `GuardrailOutput` shape, so Quieta is a drop-in
alongside any other `any-guardrail` provider.

## Install

```bash
pip install quieta-guardrail
```

You also need **`quieta-server`** running locally (it is what actually
anonymizes). Run `quieta-guardrail status` (see above) to check it and to get the
download link for your platform. `quieta-server` ships as a signed macOS `.pkg`,
a Linux `.tar.gz`, and (soon) a Windows installer — index at
<https://download.quieta.ai/mcp/>.

## How it behaves

- **Server running** → real anonymization via the local MCP daemon.
- **Server not running** → `validate()` does **not** crash: it returns
  `valid=False` with `extra["server_available"] == False` and a localized
  explanation (fail-closed: unverified text is not marked safe).
- **Platform not supported yet** → a clear "not ready for your platform" message.
- Messages are localized to the OS language (see `locales.json`: `en`, `fr`, `es`).

## CLI

```bash
quieta-guardrail status     # is the Quieta server running? if not, what to do
quieta-guardrail doctor     # platform + server diagnostics
quieta-guardrail -v ...     # verbose logs
```

## Using it through `AnyGuardrail.create`

`any-guardrail` resolves guardrails by an enum member + a module-path convention.
For `AnyGuardrail.create(GuardrailName.QUIETA)` to work, `any-guardrail` must ship
a `QUIETA` member in its `GuardrailName` enum (a closed `StrEnum` cannot be
extended from outside). This package already declares an `any_guardrail.guardrails`
entry point for a future plugin-discovery mechanism, and `register()` installs the
adapter where `create()` looks. Until upstream support lands, use the adapter
directly (`Quieta()`), which returns the exact same `GuardrailOutput`.

## Development

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

Tests run against a built-in fake engine, so no Quieta server is required. The
integration test (`tests/test_integration.py`) hits a real local server if one is
running, and skips otherwise.

## License

Apache-2.0. The Quieta engine itself is a separate, proprietary component; this
wrapper is open source.
