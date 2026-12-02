#!/usr/bin/env python3
"""Extract translatable strings from game localization files into a unified JSON bundle."""

import argparse
import configparser
import csv
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PLACEHOLDER_PATTERNS = [
    r"\{\d+(?:[:,][^}]*)?\}",          # {0}, {0:N0}
    r"\{[a-zA-Z_][a-zA-Z0-9_]*\}",     # {player_name}
    r"%(?:\(\w+\))?[-+#0 ]*(?:\d+|\*)?(?:\.(?:\d+|\*))?[hlL]?[diouxXeEfFgGcrs%]",  # %s, %d, %(name)s
    r"\\[nrt]",                        # \n, \r, \t
    r"\\\\?[NCVGPI]\[\d+\]",           # RPG Maker \N[1], \C[2]
    r"</?[a-zA-Z][a-zA-Z0-9_=#: -]*>", # Rich text <color=#fff>, <b>
    r"\[/?[a-zA-Z][a-zA-Z0-9_=#: -]*\]", # BBCode [b], [/b], [color=red]
]
COMBINED_PLACEHOLDER_RE = re.compile("|".join(PLACEHOLDER_PATTERNS))

DEFAULT_IGNORE_KEY_RE = re.compile(
    r"(?:^|\.)(?:id|uuid|guid|icon|sprite|texture|prefab|path|url|uri|sfx|bgm|shader|font|color|version|timestamp)$",
    re.IGNORECASE,
)

SUPPORTED_EXTS = {".json", ".yaml", ".yml", ".csv", ".tsv", ".xml", ".ini", ".cfg", ".po", ".pot", ".rpy"}


def detect_encoding(path: Path) -> str:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return "utf-16"
    for enc in ("utf-8", "gb18030", "shift_jis", "cp1252", "latin-1"):
        try:
            raw.decode(enc)
            return enc
        except UnicodeDecodeError:
            continue
    return "utf-8"


def find_placeholders(text: str) -> List[str]:
    return COMBINED_PLACEHOLDER_RE.findall(text)


def make_id(rel_file: str, key_path: str) -> str:
    digest = hashlib.sha1(f"{rel_file}::{key_path}".encode("utf-8")).hexdigest()[:10]
    return f"{digest}"


def is_translatable_string(val: str, key_path: str, ignore_re: Optional[re.Pattern]) -> bool:
    stripped = val.strip()
    if not stripped:
        return False
    if ignore_re and ignore_re.search(key_path):
        return False
    # Skip pure numbers or file paths
    if re.fullmatch(r"[-+]?\d+(?:\.\d+)?", stripped):
        return False
    if re.fullmatch(r"(?:res://|assets/|Assets/|Content/)[^\s]+", stripped):
        return False
    return True


def make_entry(
    rel_file: str,
    fmt: str,
    key_path: str,
    source: str,
    encoding: str,
    target: str = "",
    context: str = "",
) -> Dict[str, Any]:
    return {
        "id": make_id(rel_file, key_path),
        "file": rel_file,
        "format": fmt,
        "key_path": key_path,
        "source": source,
        "target": target,
        "encoding": encoding,
        "placeholders": find_placeholders(source),
        "context": context,
    }


def extract_json(path: Path, rel_file: str, encoding: str, ignore_re: Optional[re.Pattern]) -> List[Dict[str, Any]]:
    data = json.loads(path.read_text(encoding=encoding))
    entries: List[Dict[str, Any]] = []

    def walk(node: Any, prefix: str) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                next_path = f"{prefix}.{k}" if prefix else str(k)
                walk(v, next_path)
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                next_path = f"{prefix}[{idx}]"
                walk(item, next_path)
        elif isinstance(node, str):
            if is_translatable_string(node, prefix, ignore_re):
                entries.append(make_entry(rel_file, "json", prefix, node, encoding))

    walk(data, "")
    return entries


def _parse_simple_yaml(text: str) -> Dict[str, str]:
    """Minimal fallback YAML key-value parser when PyYAML is not installed."""
    result: Dict[str, str] = {}
    stack: List[Tuple[int, str]] = []
    for raw_line in text.splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        line = raw_line.strip()
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        key = key.strip().strip("\"'")
        val = val.strip()
        while stack and stack[-1][0] >= indent:
            stack.pop()
        if not val:
            stack.append((indent, key))
        else:
            if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                val = val[1:-1]
            full_key = ".".join([p[1] for p in stack] + [key])
            result[full_key] = val
    return result


def extract_yaml(path: Path, rel_file: str, encoding: str, ignore_re: Optional[re.Pattern]) -> List[Dict[str, Any]]:
    text = path.read_text(encoding=encoding)
    entries: List[Dict[str, Any]] = []
    try:
        import yaml  # type: ignore
        data = yaml.safe_load(text)

        def walk(node: Any, prefix: str) -> None:
            if isinstance(node, dict):
                for k, v in node.items():
                    next_path = f"{prefix}.{k}" if prefix else str(k)
                    walk(v, next_path)
            elif isinstance(node, list):
                for idx, item in enumerate(node):
                    walk(item, f"{prefix}[{idx}]")
            elif isinstance(node, str) and is_translatable_string(node, prefix, ignore_re):
                entries.append(make_entry(rel_file, "yaml", prefix, node, encoding))

        walk(data, "")
        return entries
    except ImportError:
        flat = _parse_simple_yaml(text)
        for k, v in flat.items():
            if is_translatable_string(v, k, ignore_re):
                entries.append(make_entry(rel_file, "yaml", k, v, encoding))
        return entries


def extract_csv(
    path: Path,
    rel_file: str,
    encoding: str,
    source_col: str,
    target_col: str,
) -> List[Dict[str, Any]]:
    delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
    fmt = "tsv" if delimiter == "\t" else "csv"
    entries: List[Dict[str, Any]] = []
    with path.open("r", encoding=encoding, newline="") as fh:
        reader = csv.DictReader(fh, delimiter=delimiter)
        if not reader.fieldnames:
            return entries
        src_field = source_col if source_col in reader.fieldnames else None
        if not src_field:
            for candidate in ("en", "en_US", "source", "text", "original"):
                if candidate in reader.fieldnames:
                    src_field = candidate
                    break
        if not src_field:
            src_field = reader.fieldnames[-1]
        tgt_field = target_col if target_col in reader.fieldnames else ""

        for row_idx, row in enumerate(reader):
            val = row.get(src_field, "") or ""
            if not val.strip():
                continue
            tgt = (row.get(tgt_field, "") or "") if tgt_field else ""
            key_path = f"row:{row_idx}:col:{src_field}"
            if tgt_field:
                key_path += f":target_col:{tgt_field}"
            ctx = row.get("id") or row.get("key") or ""
            entries.append(make_entry(rel_file, fmt, key_path, val, encoding, target=tgt, context=ctx))
    return entries


def extract_xml(path: Path, rel_file: str, encoding: str, ignore_re: Optional[re.Pattern]) -> List[Dict[str, Any]]:
    tree = ET.parse(path)
    root = tree.getroot()
    entries: List[Dict[str, Any]] = []

    def walk(elem: ET.Element, xpath: str) -> None:
        if elem.text and is_translatable_string(elem.text, elem.tag, ignore_re):
            entries.append(make_entry(rel_file, "xml", f"{xpath}/text()", elem.text, encoding))
        for attr in ("text", "title", "label", "description"):
            if attr in elem.attrib and is_translatable_string(elem.attrib[attr], attr, ignore_re):
                entries.append(make_entry(rel_file, "xml", f"{xpath}/@{attr}", elem.attrib[attr], encoding))
        tag_counts: Dict[str, int] = {}
        for child in elem:
            idx = tag_counts.get(child.tag, 0)
            tag_counts[child.tag] = idx + 1
            walk(child, f"{xpath}/{child.tag}[{idx}]")

    walk(root, f"/{root.tag}")
    return entries


def extract_ini(path: Path, rel_file: str, encoding: str, ignore_re: Optional[re.Pattern]) -> List[Dict[str, Any]]:
    text = path.read_text(encoding=encoding)
    parser = configparser.RawConfigParser()
    parser.optionxform = str  # preserve case
    try:
        parser.read_string(text)
    except configparser.MissingSectionHeaderError:
        parser.read_string("[__DEFAULT__]\n" + text)

    entries: List[Dict[str, Any]] = []
    for section in parser.sections():
        for k, v in parser.items(section):
            key_path = f"{section}::{k}"
            if is_translatable_string(v, k, ignore_re):
                entries.append(make_entry(rel_file, "ini", key_path, v, encoding))
    return entries


def _unquote_po(line: str) -> str:
    s = line.strip()
    if s.startswith('"') and s.endswith('"'):
        s = s[1:-1]
    return s.replace('\\"', '"').replace("\\n", "\n").replace("\\t", "\t")


def extract_po(path: Path, rel_file: str, encoding: str) -> List[Dict[str, Any]]:
    lines = path.read_text(encoding=encoding).splitlines()
    entries: List[Dict[str, Any]] = []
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

    for idx, block in enumerate(blocks):
        msgctxt = ""
        msgid_parts: List[str] = []
        msgstr_parts: List[str] = []
        mode = ""
        for line in block:
            s = line.strip()
            if s.startswith("#"):
                continue
            if s.startswith("msgctxt "):
                mode = "ctx"
                msgctxt = _unquote_po(s[8:])
            elif s.startswith("msgid "):
                mode = "id"
                msgid_parts.append(_unquote_po(s[6:]))
            elif s.startswith("msgstr "):
                mode = "str"
                msgstr_parts.append(_unquote_po(s[7:]))
            elif s.startswith('"'):
                val = _unquote_po(s)
                if mode == "id":
                    msgid_parts.append(val)
                elif mode == "str":
                    msgstr_parts.append(val)
                elif mode == "ctx":
                    msgctxt += val
        msgid = "".join(msgid_parts)
        msgstr = "".join(msgstr_parts)
        if not msgid:
            continue
        entries.append(make_entry(rel_file, "po", f"block:{idx}", msgid, encoding, target=msgstr, context=msgctxt))
    return entries


def extract_rpy(path: Path, rel_file: str, encoding: str) -> List[Dict[str, Any]]:
    lines = path.read_text(encoding=encoding).splitlines()
    entries: List[Dict[str, Any]] = []
    old_re = re.compile(r'^\s*old\s+"((?:[^"\\]|\\.)*)"\s*$')
    new_re = re.compile(r'^\s*new\s+"((?:[^"\\]|\\.)*)"\s*$')
    i = 0
    while i < len(lines):
        m_old = old_re.match(lines[i])
        if m_old:
            source = m_old.group(1).replace('\\"', '"')
            target = ""
            target_line = i + 1
            if i + 1 < len(lines):
                m_new = new_re.match(lines[i + 1])
                if m_new:
                    target = m_new.group(1).replace('\\"', '"')
                    entries.append(make_entry(rel_file, "rpy", f"line:{target_line}", source, encoding, target=target))
                    i += 2
                    continue
        i += 1
    return entries


def extract_file(
    path: Path,
    root: Path,
    source_col: str,
    target_col: str,
    ignore_re: Optional[re.Pattern],
) -> List[Dict[str, Any]]:
    rel_file = path.name if path == root else str(path.relative_to(root))
    ext = path.suffix.lower()
    encoding = detect_encoding(path)

    if ext == ".json":
        return extract_json(path, rel_file, encoding, ignore_re)
    if ext in (".yaml", ".yml"):
        return extract_yaml(path, rel_file, encoding, ignore_re)
    if ext in (".csv", ".tsv"):
        return extract_csv(path, rel_file, encoding, source_col, target_col)
    if ext == ".xml":
        return extract_xml(path, rel_file, encoding, ignore_re)
    if ext in (".ini", ".cfg"):
        return extract_ini(path, rel_file, encoding, ignore_re)
    if ext in (".po", ".pot"):
        return extract_po(path, rel_file, encoding)
    if ext == ".rpy":
        return extract_rpy(path, rel_file, encoding)
    return []


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Extract translatable strings into l10n_bundle.json.")
    parser.add_argument("--input", required=True, help="File or directory to extract from")
    parser.add_argument("--out", default="l10n_bundle.json", help="Output bundle JSON path")
    parser.add_argument("--source-col", default="en", help="Source column name for CSV/TSV")
    parser.add_argument("--target-col", default="zh", help="Target column name for CSV/TSV")
    parser.add_argument("--no-ignore-keys", action="store_true", help="Do not skip technical keys")
    args = parser.parse_args(argv)

    input_path = Path(args.input).resolve()
    if not input_path.exists():
        raise SystemExit(f"Input path not found: {input_path}")

    ignore_re = None if args.no_ignore_keys else DEFAULT_IGNORE_KEY_RE
    all_entries: List[Dict[str, Any]] = []

    if input_path.is_file():
        all_entries.extend(extract_file(input_path, input_path, args.source_col, args.target_col, ignore_re))
    else:
        for fpath in sorted(input_path.rglob("*")):
            if fpath.is_file() and fpath.suffix.lower() in SUPPORTED_EXTS:
                all_entries.extend(extract_file(fpath, input_path, args.source_col, args.target_col, ignore_re))

    bundle = {
        "source_root": str(input_path),
        "total_entries": len(all_entries),
        "entries": all_entries,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Extracted {len(all_entries)} entries to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
