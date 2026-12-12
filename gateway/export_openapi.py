"""Écrit la description OpenAPI du service dans un fichier JSON.

    python -m gateway.export_openapi docs/openapi.json
"""
from __future__ import annotations

import json
import sys

from .main import create_app


def main() -> None:
    target = sys.argv[1] if len(sys.argv) > 1 else "openapi.json"
    schema = create_app(db_path=":memory:").openapi()
    with open(target, "w", encoding="utf-8") as fh:
        json.dump(schema, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print(f"OpenAPI écrit dans {target}")


if __name__ == "__main__":
    main()
