# QA Rules, Glossary, and CJK Adaptation

## Glossary (`glossary.csv`)

Use `assets/glossary-template.csv` as the starting point. Columns:

- `source_term`: Exact term in the source language (e.g., `Mana Potion`).
- `target_term`: Standardized translation (e.g., `魔力药水`).
- `case_sensitive`: `true` or `false` (default `false`).
- `notes`: Context or gender/tone notes for translators.

## QA Checks (`qa_check.py`)

Run with `--strict` before generating the final patch:

- **Errors (blocking)**:
  - `empty_target`: Translation is blank.
  - `placeholder_mismatch`: Missing, extra, or altered placeholders (`{0}`, `%s`, `\N[1]`, `<color=...>`, `[b]`).
  - `control_char`: Unexpected ASCII control characters (`0x00`-`0x1F` excluding `\n`, `\r`, `\t`).
  - `encoding_error`: Characters that cannot be encoded in `--target-encoding` (for example, `shift_jis` or `gbk`).
- **Warnings (reviewable)**:
  - `untranslated`: Target is identical to source for alphabetic strings.
  - `length_overflow`: Target length exceeds `--max-ratio` (default `2.5x` source length). Note: CJK translations are usually shorter than English, so `--max-ratio 1.5` is recommended for tight UI buttons.
  - `glossary_mismatch`: Source contains a glossary term, but target omits the required translation.

## CJK Font & Encoding Checklist

1. **Tofu boxes (`□□□`)**: Caused by missing CJK glyphs in bitmap/SDF fonts. Bundle a permissive CJK font (such as `Noto Sans CJK` or `Source Han Sans`) or configure engine font fallback.
2. **Legacy encodings**: If an older engine requires `gbk` or `shift_jis`, run `qa_check.py --target-encoding gbk` and `apply_patch.py --target-encoding gbk` (or `preserve`).
3. **Line wrapping**: English wraps on spaces; CJK wraps per character. Verify long dialogue boxes in-game after patching.
