#!/usr/bin/env python3
"""
Automated dbt Layer Standards Checker.

Enforces three core rules from the JD:
  1. ONE PATH IN PER SOURCE:
     - `source(...)` calls are ONLY permitted in `models/staging/`.
     - Each `(source_name, table_name)` may only be referenced by ONE staging model.
  2. NO SYMPTOM-PATCHING `SELECT DISTINCT` IN MARTS:
     - Flags `SELECT DISTINCT` inside `models/marts/` (duplicates must be resolved at
       root cause or explicitly deduplicated with window functions in intermediate).
  3. DOCUMENTATION COVERAGE IN MARTS:
     - Every `.sql` model in `models/marts/` must be documented in a YAML file in
       `models/marts/` with non-empty column descriptions.
"""

from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "dbt_project" / "models"
SOURCE_CALL_RE = re.compile(r"""source\(\s*['"]([^'"]+)['"]\s*,\s*['"]([^'"]+)['"]\s*\)""")
SELECT_DISTINCT_RE = re.compile(r"\bselect\s+distinct\b", re.IGNORECASE)


def check_one_path_per_source() -> list[str]:
    errors: list[str] = []
    source_owners: dict[tuple[str, str], list[str]] = defaultdict(list)

    for sql_file in sorted(MODELS_DIR.rglob("*.sql")):
        rel = sql_file.relative_to(MODELS_DIR)
        layer = rel.parts[0]
        content = sql_file.read_text(encoding="utf-8")

        for src_name, tbl_name in SOURCE_CALL_RE.findall(content):
            if layer != "staging":
                errors.append(
                    f"[LAYER VIOLATION] {rel}: calls source('{src_name}', '{tbl_name}') "
                    f"outside staging layer! Use ref('stg_...') instead."
                )
            else:
                source_owners[(src_name, tbl_name)].append(str(rel))

    for (src_name, tbl_name), files in source_owners.items():
        unique_files = sorted(set(files))
        if len(unique_files) > 1:
            errors.append(
                f"[ONE-PATH VIOLATION] source('{src_name}', '{tbl_name}') is referenced "
                f"by multiple staging models: {', '.join(unique_files)}"
            )
    return errors


def check_no_mart_distinct() -> list[str]:
    errors: list[str] = []
    marts_dir = MODELS_DIR / "marts"
    if not marts_dir.exists():
        return errors

    for sql_file in sorted(marts_dir.rglob("*.sql")):
        content = sql_file.read_text(encoding="utf-8")
        # Strip SQL single-line comments before checking
        uncommented = "\n".join(line.split("--", 1)[0] for line in content.splitlines())
        if SELECT_DISTINCT_RE.search(uncommented):
            errors.append(
                f"[ANTI-PATTERN] {sql_file.relative_to(MODELS_DIR)}: uses SELECT DISTINCT in mart. "
                f"Trace duplicate grain back to source/intermediate instead of masking symptoms."
            )
    return errors


def check_mart_documentation() -> list[str]:
    errors: list[str] = []
    marts_dir = MODELS_DIR / "marts"
    if not marts_dir.exists():
        return errors

    documented_models: dict[str, dict] = {}
    for yml_file in sorted(marts_dir.rglob("*.yml")):
        data = yaml.safe_load(yml_file.read_text(encoding="utf-8")) or {}
        for model in data.get("models", []):
            documented_models[model["name"]] = model

    for sql_file in sorted(marts_dir.rglob("*.sql")):
        model_name = sql_file.stem
        if model_name not in documented_models:
            errors.append(f"[DOC MISSING] Mart model '{model_name}' has no YAML documentation entry.")
            continue

        model_doc = documented_models[model_name]
        if not (model_doc.get("description") or "").strip():
            errors.append(f"[DOC MISSING] Mart model '{model_name}' is missing a model-level description.")

        columns = model_doc.get("columns", [])
        if not columns:
            errors.append(f"[DOC MISSING] Mart model '{model_name}' has no documented columns.")
        else:
            for col in columns:
                if not (col.get("description") or "").strip():
                    errors.append(
                        f"[DOC MISSING] Mart model '{model_name}', column '{col.get('name')}' "
                        f"is missing a description."
                    )
    return errors


def main() -> None:
    all_errors = [
        *check_one_path_per_source(),
        *check_no_mart_distinct(),
        *check_mart_documentation(),
    ]

    if all_errors:
        print("FAILED dbt Layer Standards Check:\n")
        for err in all_errors:
            print(f"  - {err}")
        sys.exit(1)

    print("PASSED dbt Layer Standards Check:")
    print("  [OK] One path in per source (source() only in staging, 1:1 per raw table)")
    print("  [OK] No SELECT DISTINCT symptom patches in marts")
    print("  [OK] All mart models & columns are documented")


if __name__ == "__main__":
    main()
