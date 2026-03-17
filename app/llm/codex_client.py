from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any


class CodexClient:
    def __init__(self, codex_cmd: str):
        self.codex_cmd = os.path.expandvars(codex_cmd)

    def available(self) -> bool:
        return os.path.exists(self.codex_cmd)

    def run_json(self, prompt: str, schema_path: Path) -> dict[str, Any]:
        if not self.available():
            raise FileNotFoundError(f"codex command not found: {self.codex_cmd}")
        if not schema_path.exists():
            raise FileNotFoundError(f"schema not found: {schema_path}")

        with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as out:
            out_path = out.name

        try:
            subprocess.run(
                [
                    self.codex_cmd,
                    "exec",
                    "--skip-git-repo-check",
                    "--sandbox",
                    "read-only",
                    "--output-schema",
                    str(schema_path),
                    "--output-last-message",
                    out_path,
                    "-",
                ],
                input=prompt.encode("utf-8"),
                check=True,
            )
            with open(out_path, "r", encoding="utf-8") as f:
                return json.load(f)
        finally:
            try:
                os.remove(out_path)
            except Exception:
                pass
