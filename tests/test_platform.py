from __future__ import annotations

from quieta_guardrail._platform import current_platform


def test_current_platform_values():
    p = current_platform()
    assert p.platform in {"macos", "linux", "windows"}
    assert p.architecture in {"arm", "x64"}
    assert str(p) == f"{p.platform}/{p.architecture}"
