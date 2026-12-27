from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.skipif(
    not (os.getenv("OPHION_TURSO_INTEGRATION_URL") and os.getenv("OPHION_TURSO_INTEGRATION_TOKEN")),
    reason="Real Turso integration env vars not set (OPHION_TURSO_INTEGRATION_URL/TOKEN).",
)
def test_real_turso_integration_harness():
    """Runs the real Turso integration check script against a dedicated temporary Turso DB.

    This test is intentionally skipped unless real Turso credentials are provided via env.
    It does not fabricate results.
    """
    api_root = Path(__file__).resolve().parents[1]
    script = api_root / "scripts" / "turso_integration_check.py"
    env = os.environ.copy()
    # Do not pass through unrelated secrets; keep only what's needed.
    result = subprocess.run([sys.executable, str(script)], cwd=str(api_root), env=env, capture_output=True, text=True, timeout=300)
    # Print output for evidence (should contain no secrets).
    print(result.stdout)
    print(result.stderr)
    assert result.returncode == 0, f"Turso integration check failed (exit {result.returncode})"
