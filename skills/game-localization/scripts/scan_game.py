#!/usr/bin/env python3
"""Scan a game directory to detect engine type, candidate localization files, and encodings."""

import argparse
import json
import os
from pathlib import Path
from typing import Dict, List, Optional

TEXT_EXTENSIONS = {
    ".json", ".yaml", ".yml", ".csv", ".tsv", ".xml",
    ".ini", ".cfg", ".po", ".pot", ".rpy", ".properties",
}

SKIP_DIRS = {
    ".git", "__pycache__", "node_modules", ".godot", "Library",
    "Temp", "Logs", "obj", "Binaries", "Intermediate",
}


def detect_encoding(file_path: Path, sample_bytes: int = 65536) -> str:
    """Detect file encoding using BOMs and safe decoding order."""
    try:
        raw = file_path.read_bytes()[:sample_bytes]
    except OSError:
        return "unknown"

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
    return "binary"


def detect_engine(root: Path) -> Dict[str, object]:
    """Heuristically identify the game engine from marker files and folders."""
    markers: Dict[str, List[str]] = {
        "unity": [],
        "unreal": [],
        "godot": [],
        "rpgmaker": [],
        "renpy": [],
    }

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        rel_dir = Path(dirpath).relative_to(root)
        lower_names = {f.lower(): f for f in filenames}

        if "unityplayer.dll" in lower_names or "globalgamemanagers" in lower_names:
            markers["unity"].append(str(rel_dir / lower_names.get("unityplayer.dll", "globalgamemanagers")))
        if any(f.lower().endswith(".assets") for f in filenames):
            markers["unity"].append(str(rel_dir))
        if "bepinex" in [d.lower() for d in dirnames]:
            markers["unity"].append(str(rel_dir / "BepInEx"))

        if any(f.lower().endswith(".uproject") for f in filenames) or any(f.lower().endswith(".pak") for f in filenames):
            markers["unreal"].append(str(rel_dir))
        if any(f.lower().endswith(".locres") for f in filenames):
            markers["unreal"].append(str(rel_dir))

        if "project.godot" in lower_names or any(f.lower().endswith(".pck") for f in filenames):
            markers["godot"].append(str(rel_dir))

        if "game.rpgproject" in lower_names or "system.json" in lower_names or any(f.lower().endswith(".rgss3a") for f in filenames):
            markers["rpgmaker"].append(str(rel_dir))

        if "renpy" in [d.lower() for d in dirnames] or any(f.lower().endswith(".rpy") for f in filenames):
            markers["renpy"].append(str(rel_dir))

    detected = [eng for eng, hits in markers.items() if hits]
    primary = detected[0] if len(detected) == 1 else ("mixed" if detected else "generic")
    return {
        "primary_engine": primary,
        "detected_engines": detected,
        "markers": {k: sorted(set(v))[:10] for k, v in markers.items() if v},
    }


def scan_files(root: Path) -> List[Dict[str, object]]:
    """Collect candidate localization files with size and encoding metadata."""
    results: List[Dict[str, object]] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for fname in sorted(filenames):
            fpath = Path(dirpath) / fname
            ext = fpath.suffix.lower()
            if ext not in TEXT_EXTENSIONS:
                continue
            rel_path = str(fpath.relative_to(root))
            encoding = detect_encoding(fpath)
            if encoding == "binary":
                continue
            results.append({
                "path": rel_path,
                "extension": ext.lstrip("."),
                "size_bytes": fpath.stat().st_size,
                "encoding": encoding,
            })
    return results


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Scan a game directory for engine type and localization files.")
    parser.add_argument("target", help="Path to game directory or localization folder")
    parser.add_argument("--out", default="", help="Optional output JSON report path")
    args = parser.parse_args(argv)

    root = Path(args.target).resolve()
    if not root.exists():
        raise SystemExit(f"Target path does not exist: {root}")

    if root.is_file():
        files = [{
            "path": root.name,
            "extension": root.suffix.lower().lstrip("."),
            "size_bytes": root.stat().st_size,
            "encoding": detect_encoding(root),
        }]
        engine_info = {"primary_engine": "generic", "detected_engines": [], "markers": {}}
    else:
        engine_info = detect_engine(root)
        files = scan_files(root)

    report = {
        "root": str(root),
        "engine": engine_info,
        "total_candidate_files": len(files),
        "files": files,
    }

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
