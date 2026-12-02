#!/usr/bin/env python3
"""Run rigorous QA checks on a localization bundle (placeholders, tags, glossary, length, encoding)."""

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

PLACEHOLDER_PATTERNS = [
    r"\{\d+(?:[:,][^}]*)?\}",
    r"\{[a-zA-Z_][a-zA-Z0-9_]*\}",
    r"%(?:\(\w+\))?[-+#0 ]*(?:\d+|\*)?(?:\.(?:\d+|\*))?[hlL]?[diouxXeEfFgGcrs%]",
    r"\\[nrt]",
    r"\\\\?[NCVGPI]\[\d+\]",
    r"</?[a-zA-Z][a-zA-Z0-9_=#: -]*>",
    r"\[/?[a-zA-Z][a-zA-Z0-9_=#: -]*\]",
]
PLACEHOLDER_RE = re.compile("|".join(PLACEHOLDER_PATTERNS))
CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def load_glossary(path: Optional[Path]) -> List[Dict[str, Any]]:
    if not path:
        return []
    terms: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            src = (row.get("source_term") or "").strip()
            tgt = (row.get("target_term") or "").strip()
            if not src or not tgt:
                continue
            cs = (row.get("case_sensitive") or "false").strip().lower() in ("true", "1", "yes")
            terms.append({"source": src, "target": tgt, "case_sensitive": cs})
    return terms


def check_bundle(
    bundle: Dict[str, Any],
    glossary: List[Dict[str, Any]],
    max_ratio: float,
    target_encoding: str,
) -> Dict[str, Any]:
    errors: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []

    for entry in bundle.get("entries", []):
        eid = entry.get("id", "")
        src = entry.get("source", "")
        tgt = entry.get("target", "")
        loc = f"{entry.get('file', '')}::{entry.get('key_path', '')}"

        # 1. Empty / Untranslated
        if not tgt or not tgt.strip():
            errors.append({"id": eid, "location": loc, "type": "empty_target", "message": "Target translation is empty."})
            continue

        if tgt == src and re.search(r"[a-zA-Z]{3,}", src):
            warnings.append({"id": eid, "location": loc, "type": "untranslated", "message": "Target equals source text."})

        # 2. Placeholder & tag exact multiset match
        src_ph = Counter(PLACEHOLDER_RE.findall(src))
        tgt_ph = Counter(PLACEHOLDER_RE.findall(tgt))
        if src_ph != tgt_ph:
            missing = list((src_ph - tgt_ph).elements())
            extra = list((tgt_ph - src_ph).elements())
            errors.append({
                "id": eid,
                "location": loc,
                "type": "placeholder_mismatch",
                "message": f"Placeholder/tag mismatch. Missing={missing}, Extra={extra}",
            })

        # 3. Illegal control characters
        if CONTROL_CHAR_RE.search(tgt):
            errors.append({"id": eid, "location": loc, "type": "control_char", "message": "Target contains illegal control characters."})

        # 4. Target encoding compatibility
        if target_encoding:
            try:
                tgt.encode(target_encoding)
            except UnicodeEncodeError as exc:
                errors.append({
                    "id": eid,
                    "location": loc,
                    "type": "encoding_error",
                    "message": f"Cannot encode target in {target_encoding}: {exc}",
                })

        # 5. Length ratio check
        if len(src) > 4 and len(tgt) > len(src) * max_ratio:
            warnings.append({
                "id": eid,
                "location": loc,
                "type": "length_overflow",
                "message": f"Target length ({len(tgt)}) exceeds {max_ratio}x source length ({len(src)}).",
            })

        # 6. Glossary consistency
        for term in glossary:
            flags = 0 if term["case_sensitive"] else re.IGNORECASE
            pattern = re.compile(rf"\b{re.escape(term['source'])}\b", flags) if term["source"].isascii() else re.compile(re.escape(term["source"]), flags)
            if pattern.search(src) and term["target"] not in tgt:
                warnings.append({
                    "id": eid,
                    "location": loc,
                    "type": "glossary_mismatch",
                    "message": f"Expected glossary term '{term['target']}' for '{term['source']}'.",
                })

    return {
        "total_checked": len(bundle.get("entries", [])),
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run QA checks on l10n_bundle.json.")
    parser.add_argument("bundle", help="Path to l10n_bundle.json")
    parser.add_argument("--glossary", default="", help="Optional glossary CSV path")
    parser.add_argument("--max-ratio", type=float, default=2.5, help="Max target/source length ratio")
    parser.add_argument("--target-encoding", default="utf-8", help="Verify encodability in target encoding")
    parser.add_argument("--strict", action="store_true", help="Exit with code 1 if any errors are found")
    parser.add_argument("--out", default="", help="Optional output QA report JSON path")
    args = parser.parse_args(argv)

    bundle_data = json.loads(Path(args.bundle).read_text(encoding="utf-8"))
    glossary = load_glossary(Path(args.glossary)) if args.glossary else []
    report = check_bundle(bundle_data, glossary, args.max_ratio, args.target_encoding)

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"QA Summary: checked={report['total_checked']}, errors={report['error_count']}, warnings={report['warning_count']}")
    if args.strict and report["error_count"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
