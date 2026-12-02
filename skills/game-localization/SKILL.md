---
name: game-localization
description: End-to-end game localization (i18n / L10n / 汉化 / 韩化) pipeline for PC and indie games, especially for adding languages a game does not natively support (such as adding Chinese or Korean to English-only or Japanese-only games). Supports Unity (including XUnity.AutoTranslator runtime hooks), Unreal, Godot, RPG Maker, Ren'Py, and generic formats (JSON, YAML, CSV, XML, INI, PO) with engine detection, extraction, glossary QA, font fallback guidance, and non-destructive patch generation.
---

# game-localization

A standardized workflow for localizing games and adding missing target languages (for example, adding Chinese or Korean to games that shipped without them) without breaking placeholders, markup tags, fonts, or file encodings.

## When to Use

- The user wants to translate a game into a language the game does not natively include (e.g., Chinese 汉化 or Korean 한국어 패치 for an English/Japanese-only game).
- The user provides a game directory, extracted localization files, or Mod translation files (JSON, YAML, CSV, TSV, XML, INI, PO, or Ren'Py `.rpy`).
- The user needs to check translated game text for broken placeholders (`{0}`, `%s`, `\N[1]`), unclosed rich-text tags (`<color=...>`, `[b]`), or glossary mismatches before packing a patch.
- The user wants to generate a non-destructive localization patch or runtime hook translation file (`XUnity.AutoTranslator`).

## Choosing a Missing-Language Strategy

When a game has no built-in slot for the target language, pick the matching strategy based on `scan_game.py` output:

1. **Source-Locale Override (Default when loose files exist)**: Keep the original filenames/locale key (e.g., `en.json` or `www/data/*.json`) and output translated text in `--mode patch` so the game loads the new language without modifying engine code.
2. **Add New Locale Slot (Ren'Py / Godot / multi-locale configs)**: Create a new locale folder or column (e.g., `game/tl/chinese/` in Ren'Py or a `zh_CN`/`ko` column in Godot `.csv`) and register it as the default language.
3. **Runtime Text Hook (Compiled Unity games with no loose text)**: Export `l10n_bundle.json` into `XUnity.AutoTranslator` format (`--mode xunity`) for `BepInEx/Translation/<lang>/Text/`, bypassing packed `.assets` files.

## Workflow Steps

Follow this 5-stage pipeline in order. Always inspect the project first rather than guessing file formats or encodings.

### 1. Scan and Identify Engine & Files

Run `scripts/scan_game.py` against the target game or workspace directory to detect the engine, list candidate language files, and identify file encodings.

```bash
python3 scripts/scan_game.py /path/to/game --out scan_report.json
```

If no loose text files are found (packed Unity `.assets` or Unreal `.pak`), consult `references/engine-adapters.md` for runtime hook (`XUnity.AutoTranslator`) or unpacking instructions.

### 2. Extract Translatable Strings

Run `scripts/extract_text.py` to convert supported files into a unified intermediate bundle (`l10n_bundle.json`). This preserves key paths, source encodings, context notes, and detected placeholders.

```bash
python3 scripts/extract_text.py --input /path/to/game_or_file --out l10n_bundle.json
```

For CSV/TSV files with specific language columns, pass `--source-col` (for example, `--source-col en`) and `--target-col` (for example, `--target-col ko`). See `references/text-formats.md` for format-specific options.

### 3. Build Glossary and Translate

1. Create or load a terminology sheet using `assets/glossary-template.csv` (`source_term,target_term,case_sensitive,notes`).
2. Translate `target` fields in `l10n_bundle.json` while keeping every placeholder, escape sequence (`\n`, `\t`), and rich-text tag intact.
3. Match tone to the game genre (UI labels concise; dialogue natural; item lore consistent with the glossary).

### 4. Run Automated QA Checks

Never write translations back to game files without passing QA. Run `scripts/qa_check.py` with `--strict` and the glossary file.

```bash
python3 scripts/qa_check.py l10n_bundle.json --glossary glossary.csv --strict --out qa_report.json
```

Review `qa_report.json` and fix all reported errors:

- **Missing or altered placeholders**: `{0}`, `{name}`, `%s`, `%d`, `\N[1]`, `\C[2]`.
- **Unbalanced rich-text tags**: `<color=...>...</color>`, `<b>...</b>`, `[b]...[/b]`, `{i}...{/i}`.
- **Glossary violations**: Inconsistent character names, skills, or UI terms.
- **Length overflow or encoding issues**: Strings exceeding `--max-ratio` or containing characters incompatible with legacy encodings.

See `references/qa-and-glossary.md` for detailed QA rules and CJK/Hangul font adaptation tips.

### 5. Apply Translations as a Patch

Generate an isolated patch directory by default (`--mode patch`) so original game files remain untouched:

```bash
python3 scripts/apply_patch.py l10n_bundle.json --source-root /path/to/game --mode patch --out-dir ./l10n_patch
```

For compiled Unity games using `XUnity.AutoTranslator`, export runtime `原文=译文` translation files instead:

```bash
python3 scripts/apply_patch.py l10n_bundle.json --mode xunity --out-dir ./BepInEx/Translation/zh/Text
```

Only use `--mode inplace` when the user explicitly asks to modify files in place; the script automatically creates `.bak` backups before writing.

## Gotchas

- **Missing CJK / Hangul glyphs (Tofu boxes `□□□`)**: Games built only for English/Latin often ship fonts without Chinese, Japanese, or Korean glyphs. Always check font fallback in `references/engine-adapters.md` when adding a new non-Latin language.
- **Never translate technical keys or asset paths**: Keys like `id`, `sprite`, `prefab`, `sfx`, or `shader` break game logic if modified. Keep `extract_text.py` ignore filters active.
- **Do not alter placeholder order or syntax**: Changing `{0}` to `{ 0 }` or `%s` to `%S` causes runtime crashes in C#, C++, and Python engines.
- **Watch out for legacy encodings**: Older RPG Maker or Japanese visual novels may expect Shift-JIS or GBK instead of UTF-8. Always verify encoding in `scan_report.json`.
