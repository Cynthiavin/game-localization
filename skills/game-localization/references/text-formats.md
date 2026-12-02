# Text Formats Reference

Details on how `extract_text.py` and `apply_patch.py` handle each supported file format.

## JSON (`.json`)

- **Key filtering**: By default, `extract_text.py` skips keys ending in `id`, `uuid`, `guid`, `icon`, `sprite`, `texture`, `prefab`, `path`, `url`, `uri`, `sfx`, `bgm`, `shader`, `font`, `color`, `version`, `timestamp`. Pass `--no-ignore-keys` to disable filtering.
- **Output**: `apply_patch.py` writes formatted JSON with `ensure_ascii=False` and `indent=2`.

## YAML (`.yaml`, `.yml`)

- Uses `PyYAML` when available, falling back to a built-in key-value parser for standard nested localization YAML files.
- If a YAML file uses complex anchors, multiline block scalars (`|`, `>`), or lists of objects, install `PyYAML` or convert to JSON/PO before patching.

## CSV / TSV (`.csv`, `.tsv`)

- **Column selection**: Pass `--source-col` (default `en`) and `--target-col` (default `zh`) to `extract_text.py`.
- If `--target-col` does not exist in the source CSV, `apply_patch.py` automatically appends the new column and preserves all existing columns.
- **Quoting**: Standard RFC 4180 quoting is preserved. Do not manually strip newlines inside quoted cells.

## XML (`.xml`)

- Extracts element inner text (`.../text()`) and common UI attributes (`text`, `title`, `label`, `description`).
- Preserves XML declaration and structure on write-back.

## INI / CFG (`.ini`, `.cfg`)

- Supports both sectioned INI (`[UI]\nStart=Start Game`) and sectionless key-value config files.
- Preserves key casing (`optionxform = str`).

## Gettext PO / POT (`.po`, `.pot`)

- Extracts `msgctxt` (stored in `context`), `msgid` (`source`), and existing `msgstr` (`target`).
- Skips the empty header `msgid ""` block so metadata headers (`Content-Type`, `Plural-Forms`) remain intact.
- Supports multi-line quoted strings in both `msgid` and `msgstr`.

## Ren'Py Script (`.rpy`)

- Targets `old "..."` / `new "..."` string translation blocks inside `game/tl/<lang>/`.
- Preserves indentation and escaped quotes (`\"`) on write-back.
