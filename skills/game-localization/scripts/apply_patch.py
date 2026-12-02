#!/usr/bin/env python3
"""Apply translated entries from l10n_bundle.json back to files (patch mode or backed-up inplace)."""

import argparse
import configparser
import csv
import json
import re
import shutil
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional


def set_json_path(root: Any, key_path: str, value: str) -> None:
    tokens = re.findall(r"[^.\[\]]+|\[\d+\]", key_path)
    curr = root
    for tok in tokens[:-1]:
        if tok.startswith("[") and tok.endswith("]"):
            curr = curr[int(tok[1:-1])]
        else:
            curr = curr[tok]
    last = tokens[-1]
    if last.startswith("[") and last.endswith("]"):
        curr[int(last[1:-1])] = value
    else:
        curr[last] = value


def apply_json(src_path: Path, dst_path: Path, entries: List[Dict[str, Any]], out_enc: str) -> None:
    src_enc = entries[0].get("encoding", "utf-8")
    data = json.loads(src_path.read_text(encoding=src_enc))
    for e in entries:
        if e.get("target"):
            set_json_path(data, e["key_path"], e["target"])
    dst_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding=out_enc)




def apply_yaml(src_path: Path, dst_path: Path, entries: List[Dict[str, Any]], out_enc: str) -> None:
    src_enc = entries[0].get("encoding", "utf-8")
    raw_text = src_path.read_text(encoding=src_enc)
    try:
        import yaml  # type: ignore
        data = yaml.safe_load(raw_text)
        for e in entries:
            if e.get("target"):
                set_json_path(data, e["key_path"], e["target"])
        dst_path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding=out_enc)
    except ImportError:
        out_text = raw_text
        for e in entries:
            if e.get("target") and e.get("source"):
                out_text = out_text.replace(e["source"], e["target"], 1)
        dst_path.write_text(out_text, encoding=out_enc)


def apply_csv(src_path: Path, dst_path: Path, entries: List[Dict[str, Any]], out_enc: str) -> None:
    src_enc = entries[0].get("encoding", "utf-8")
    fmt = entries[0].get("format", "csv")
    delimiter = "\t" if fmt == "tsv" else ","
    with src_path.open("r", encoding=src_enc, newline="") as fh:
        reader = csv.DictReader(fh, delimiter=delimiter)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    for e in entries:
        if not e.get("target"):
            continue
        m = re.match(r"row:(\d+):col:([^:]+)(?::target_col:(.+))?$", e["key_path"])
        if not m:
            continue
        row_idx = int(m.group(1))
        src_col = m.group(2)
        tgt_col = m.group(3) or src_col
        if tgt_col not in fieldnames:
            fieldnames.append(tgt_col)
        if 0 <= row_idx < len(rows):
            rows[row_idx][tgt_col] = e["target"]

    with dst_path.open("w", encoding=out_enc, newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, delimiter=delimiter)
        writer.writeheader()
        writer.writerows(rows)


def apply_xml(src_path: Path, dst_path: Path, entries: List[Dict[str, Any]], out_enc: str) -> None:
    tree = ET.parse(src_path)
    root = tree.getroot()

    def find_elem(xpath: str) -> Optional[ET.Element]:
        parts = [p for p in xpath.strip("/").split("/") if p]
        if not parts or parts[0] != root.tag:
            return None
        curr = root
        for part in parts[1:]:
            m = re.match(r"^(.+)\[(\d+)\]$", part)
            if not m:
                return None
            tag, idx = m.group(1), int(m.group(2))
            matches = [c for c in curr if c.tag == tag]
            if idx >= len(matches):
                return None
            curr = matches[idx]
        return curr

    for e in entries:
        if not e.get("target"):
            continue
        kp = e["key_path"]
        if kp.endswith("/text()"):
            elem = find_elem(kp[:-7])
            if elem is not None:
                elem.text = e["target"]
        elif "/@" in kp:
            xp, attr = kp.rsplit("/@", 1)
            elem = find_elem(xp)
            if elem is not None:
                elem.attrib[attr] = e["target"]

    tree.write(dst_path, encoding=out_enc, xml_declaration=True)


def apply_ini(src_path: Path, dst_path: Path, entries: List[Dict[str, Any]], out_enc: str) -> None:
    src_enc = entries[0].get("encoding", "utf-8")
    text = src_path.read_text(encoding=src_enc)
    parser = configparser.RawConfigParser()
    parser.optionxform = str
    has_header = True
    try:
        parser.read_string(text)
    except configparser.MissingSectionHeaderError:
        has_header = False
        parser.read_string("[__DEFAULT__]\n" + text)

    for e in entries:
        if not e.get("target"):
            continue
        sec, key = e["key_path"].split("::", 1)
        if parser.has_section(sec):
            parser.set(sec, key, e["target"])

    from io import StringIO
    buf = StringIO()
    parser.write(buf, space_around_delimiters=True)
    out_text = buf.getvalue()
    if not has_header:
        out_text = out_text.replace("[__DEFAULT__]\n", "", 1)
    dst_path.write_text(out_text, encoding=out_enc)


def _quote_po(val: str) -> str:
    escaped = val.replace('"', '\\"').replace("\t", "\\t").replace("\n", "\\n")
    return f'"{escaped}"'


def apply_po(src_path: Path, dst_path: Path, entries: List[Dict[str, Any]], out_enc: str) -> None:
    src_enc = entries[0].get("encoding", "utf-8")
    lines = src_path.read_text(encoding=src_enc).splitlines()
    blocks: List[List[str]] = []
    current: List[str] = []
    for line in lines:
        if not line.strip():
            if current:
                blocks.append(current)
                current = []
        else:
            current.append(line)
    if current:
        blocks.append(current)

    by_block = {int(e["key_path"].split(":")[1]): e["target"] for e in entries if e.get("target")}
    out_lines: List[str] = []
    for idx, block in enumerate(blocks):
        if idx in by_block:
            new_block: List[str] = []
            skip_cont = False
            replaced = False
            for line in block:
                s = line.strip()
                if s.startswith("msgstr "):
                    new_block.append(f"msgstr {_quote_po(by_block[idx])}")
                    skip_cont = True
                    replaced = True
                elif skip_cont and s.startswith('"'):
                    continue
                else:
                    skip_cont = False
                    new_block.append(line)
            if not replaced:
                new_block.append(f"msgstr {_quote_po(by_block[idx])}")
            out_lines.extend(new_block)
        else:
            out_lines.extend(block)
        out_lines.append("")
    dst_path.write_text("\n".join(out_lines), encoding=out_enc)


def apply_rpy(src_path: Path, dst_path: Path, entries: List[Dict[str, Any]], out_enc: str) -> None:
    src_enc = entries[0].get("encoding", "utf-8")
    lines = src_path.read_text(encoding=src_enc).splitlines()
    for e in entries:
        if not e.get("target"):
            continue
        line_idx = int(e["key_path"].split(":")[1])
        if 0 <= line_idx < len(lines):
            indent = len(lines[line_idx]) - len(lines[line_idx].lstrip(" "))
            escaped = e["target"].replace('"', '\\"')
            lines[line_idx] = (" " * indent) + f'new "{escaped}"'
    dst_path.write_text("\n".join(lines) + "\n", encoding=out_enc)




def _escape_xunity(s: str) -> str:
    return s.replace("\\", "\\\\").replace("\r\n", "\\n").replace("\n", "\\n").replace("=", "\\=")


def apply_xunity(bundle: Dict[str, Any], out_root: Path) -> int:
    out_root.mkdir(parents=True, exist_ok=True)
    lines: List[str] = []
    seen = set()
    for e in bundle.get("entries", []):
        src = e.get("source", "")
        tgt = e.get("target", "")
        if not src or not tgt or src in seen:
            continue
        seen.add(src)
        lines.append(f"{_escape_xunity(src)}={_escape_xunity(tgt)}")
    out_file = out_root / "Translation.txt"
    out_file.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return len(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Apply l10n_bundle.json translations back to game files.")
    parser.add_argument("bundle", help="Path to l10n_bundle.json")
    parser.add_argument("--source-root", default="", help="Original game root directory")
    parser.add_argument("--mode", choices=("patch", "inplace", "xunity"), default="patch", help="Output mode")
    parser.add_argument("--out-dir", default="l10n_patch", help="Patch output directory (for patch mode)")
    parser.add_argument("--target-encoding", default="utf-8", help="Target encoding or 'preserve'")
    args = parser.parse_args(argv)

    bundle = json.loads(Path(args.bundle).read_text(encoding="utf-8"))
    out_root = Path(args.out_dir).resolve()
    if args.mode == "xunity":
        count = apply_xunity(bundle, out_root)
        print(f"Exported {count} XUnity translation line(s) to {out_root / 'Translation.txt'}.")
        return 0

    source_root = Path(args.source_root or bundle["source_root"]).resolve()
    by_file: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for entry in bundle.get("entries", []):
        by_file[entry["file"]].append(entry)

    out_root = Path(args.out_dir).resolve()
    applied = 0

    for rel_file, entries in by_file.items():
        src_path = source_root if source_root.is_file() else (source_root / rel_file)
        if not src_path.exists():
            continue
        if args.mode == "patch":
            dst_path = out_root / rel_file
            dst_path.parent.mkdir(parents=True, exist_ok=True)
        else:
            bak_path = src_path.with_suffix(src_path.suffix + ".bak")
            if not bak_path.exists():
                shutil.copy2(src_path, bak_path)
            dst_path = src_path

        out_enc = entries[0].get("encoding", "utf-8") if args.target_encoding == "preserve" else args.target_encoding
        fmt = entries[0].get("format", "")
        if fmt == "json":
            apply_json(src_path, dst_path, entries, out_enc)
        elif fmt in ("csv", "tsv"):
            apply_csv(src_path, dst_path, entries, out_enc)
        elif fmt == "xml":
            apply_xml(src_path, dst_path, entries, out_enc)
        elif fmt == "ini":
            apply_ini(src_path, dst_path, entries, out_enc)
        elif fmt == "po":
            apply_po(src_path, dst_path, entries, out_enc)
        elif fmt == "rpy":
            apply_rpy(src_path, dst_path, entries, out_enc)
        elif fmt == "yaml":
            apply_yaml(src_path, dst_path, entries, out_enc)
        applied += 1

    print(f"Applied translations to {applied} file(s) in {args.mode} mode.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
