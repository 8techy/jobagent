"""Write the API's OpenAPI schema to packages/shared/openapi.json (no DB needed)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("API_JWT_SECRET", "x" * 32)  # schema generation only
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import create_app

out = Path(__file__).resolve().parents[3] / "packages" / "shared" / "openapi.json"
out.write_text(json.dumps(create_app().openapi(), indent=2, sort_keys=True) + "\n", newline="\n")
print(f"wrote {out}")
