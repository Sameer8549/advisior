"""Generate TypeScript API types directly from FastAPI /openapi.json and detect drift."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
OUT_PATH = REPO_ROOT / "frontend" / "src" / "api" / "types.ts"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app


def _ts_literal(val: Any) -> str:
    if isinstance(val, str):
        escaped = val.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        return str(val)
    return "unknown"


def _schema_to_ts(schema: dict[str, Any], indent: int = 0) -> str:
    if "$ref" in schema:
        ref = str(schema["$ref"])
        return ref.rsplit("/", 1)[-1]

    if "const" in schema:
        return _ts_literal(schema["const"])

    if "enum" in schema:
        vals = [_ts_literal(v) for v in schema["enum"]]
        return " | ".join(vals) if vals else "never"

    if "anyOf" in schema:
        parts = [_schema_to_ts(sub, indent) for sub in schema["anyOf"]]
        dedup = list(dict.fromkeys(parts))
        return " | ".join(dedup) if dedup else "unknown"

    if "allOf" in schema:
        parts = [_schema_to_ts(sub, indent) for sub in schema["allOf"]]
        dedup = list(dict.fromkeys(parts))
        return " & ".join(dedup) if dedup else "unknown"

    if "oneOf" in schema:
        parts = [_schema_to_ts(sub, indent) for sub in schema["oneOf"]]
        dedup = list(dict.fromkeys(parts))
        return " | ".join(dedup) if dedup else "unknown"

    stype = schema.get("type")
    if stype == "null":
        return "null"
    if stype in {"integer", "number"}:
        return "number"
    if stype == "boolean":
        return "boolean"
    if stype == "string":
        return "string"
    if stype == "array":
        items = schema.get("items") or {}
        inner = _schema_to_ts(items, indent)
        if " | " in inner or " & " in inner:
            return f"Array<{inner}>"
        return f"{inner}[]"
    if stype == "object" or "properties" in schema:
        props = schema.get("properties")
        if props:
            req = set(schema.get("required") or [])
            pad = "  " * (indent + 1)
            end_pad = "  " * indent
            lines = ["{"]
            for prop_name in props:
                prop_schema = props[prop_name]
                opt = "" if prop_name in req else "?"
                prop_ts = _schema_to_ts(prop_schema, indent + 1)
                safe_key = prop_name if prop_name.isidentifier() else f'"{prop_name}"'
                lines.append(f"{pad}{safe_key}{opt}: {prop_ts};")
            lines.append(f"{end_pad}}}")
            return "\n".join(lines)
        add_props = schema.get("additionalProperties")
        if isinstance(add_props, dict):
            val_ts = _schema_to_ts(add_props, indent)
            return f"Record<string, {val_ts}>"
        return "Record<string, unknown>"

    return "unknown"


def generate_typescript_from_openapi(spec: dict[str, Any]) -> str:
    """Compile OpenAPI v3 components and path operation summaries to TypeScript."""
    schemas: dict[str, dict[str, Any]] = spec.get("components", {}).get("schemas", {})
    lines: list[str] = [
        "/* Auto-generated from backend /openapi.json via scripts/gen_openapi_types.py. Do not edit manually. */",
        "",
    ]

    for name in sorted(schemas.keys()):
        schema = schemas[name]
        if "properties" in schema and "anyOf" not in schema and "enum" not in schema:
            req = set(schema.get("required") or [])
            lines.append(f"export interface {name} {{")
            for prop_name, prop_schema in (schema.get("properties") or {}).items():
                opt = "" if prop_name in req else "?"
                prop_ts = _schema_to_ts(prop_schema, 1)
                safe_key = prop_name if prop_name.isidentifier() else f'"{prop_name}"'
                lines.append(f"  {safe_key}{opt}: {prop_ts};")
            lines.append("}")
        else:
            ts_expr = _schema_to_ts(schema, 0)
            lines.append(f"export type {name} = {ts_expr};")
        lines.append("")

    # Emit compact route-map contract so path renames or schema changes fail tsc if drifted
    paths: dict[str, dict[str, Any]] = spec.get("paths", {})
    lines.append("export interface ApiOperations {")
    for path in sorted(paths.keys()):
        methods = paths[path]
        lines.append(f'  "{path}": {{')
        for method in sorted(methods.keys()):
            op = methods[method]
            req_ref = "unknown"
            req_json = (
                op.get("requestBody", {})
                .get("content", {})
                .get("application/json", {})
                .get("schema")
            )
            if isinstance(req_json, dict):
                req_ref = _schema_to_ts(req_json, 2)
            resp_ref = "unknown"
            resp_json = (
                op.get("responses", {})
                .get("200", {})
                .get("content", {})
                .get("application/json", {})
                .get("schema")
            )
            if isinstance(resp_json, dict):
                resp_ref = _schema_to_ts(resp_json, 2)
            lines.append(
                f"    {method.lower()}: {{ request: {req_ref}; response: {resp_ref} }};"
            )
        lines.append("  };")
    lines.append("}")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate or check OpenAPI TypeScript types."
    )
    parser.add_argument(
        "--check", action="store_true", help="Fail if types.ts drifts from OpenAPI"
    )
    parser.add_argument("--output", type=Path, default=OUT_PATH)
    args = parser.parse_args(argv)

    spec = app.openapi()
    generated = generate_typescript_from_openapi(spec)

    if args.check:
        if not args.output.is_file():
            print(f"FAIL: Generated types file missing: {args.output}")
            return 1
        existing = args.output.read_text(encoding="utf-8").replace("\r\n", "\n")
        if existing != generated.replace("\r\n", "\n"):
            print(
                f"FAIL: OpenAPI TypeScript types drift detected in {args.output}. "
                "Re-run: backend/.venv/Scripts/python.exe scripts/gen_openapi_types.py"
            )
            return 1
        print(
            f"OK: {args.output} matches FastAPI /openapi.json "
            f"({len(spec.get('components', {}).get('schemas', {}))} schemas)."
        )
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(generated, encoding="utf-8")
    print(
        f"Wrote {args.output} ({len(spec.get('components', {}).get('schemas', {}))} schemas, "
        f"{len(spec.get('paths', {}))} paths)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
