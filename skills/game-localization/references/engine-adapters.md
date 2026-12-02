# Engine Adapters Reference

Use this guide to add a new language (e.g., Chinese or Korean) to games that shipped without it, across major engines.

## Unity

- **Loose text / Modding**: Check `StreamingAssets/`, `BepInEx/plugins/`, or `*_Data/` for `.json`, `.csv`, `.xml`, or `.po` files. If only `en` exists, use `--mode patch` to override `en` files cleanly.
- **No loose text (Runtime hook via XUnity.AutoTranslator)**:
  1. Install `BepInEx` + `XUnity.AutoTranslator` in the game root.
  2. Export `l10n_bundle.json` with `apply_patch.py --mode xunity --out-dir ./BepInEx/Translation/zh/Text` to generate `Translation.txt` (`source=target`).
  3. Set `OverrideFontTextMeshPro` / `FallbackFontTextMeshPro` in `BepInEx/config/AutoTranslatorConfig.ini` to a CJK/Hangul font (e.g., `NotoSansCJKsc-Regular` or `SourceHanSans`) to prevent tofu boxes (`□□□`).
- **Packed assets**: `resources.assets` and `.bundle` files can also be dumped with `UABEA` or `AssetStudio` to extract `TextAsset` or `MonoBehaviour` tables before running `extract_text.py`.

## Unreal Engine

- **Adding/overriding a language**: Unreal packs runtime text into `Content/Paks/*.pak` (`Game.locres`).
- **Workflow**:
  1. Unpack `.pak` with `UnrealPak` or `FModel`.
  2. Export `Game.locres` to `.csv` or `.po` using `UnrealLocres`.
  3. Run `extract_text.py`, translate, run `qa_check.py`, and `apply_patch.py`.
  4. Rebuild `Game.locres` and place it under `Content/Paks/~mods/<modname>_P.pak` (overriding the active locale folder such as `en`) so original paks stay untouched.

## Godot

- **Adding a new language column/file**: Godot natively uses `.csv` (`keys,en,zh_CN,ko`) and `.po` / `.pot` files.
- **Direct support**: `extract_text.py --source-col en --target-col zh_CN` and `apply_patch.py` automatically append the new language column to `.csv`.
- **Packed `.pck`**: Extract with `gdre_tools`, add the new locale `.csv`/`.po` and register it in `project.godot` (`locale/translations`), then repack or load via `--main-pack`.

## RPG Maker (MV / MZ / VX Ace)

- **MV / MZ**: All dialogue, items, skills, and system UI live in `www/data/*.json` (MV) or `data/*.json` (MZ). Overriding these JSONs in `--mode patch` replaces the game language directly.
- **Font fix for Chinese / Korean**: Edit `www/fonts/gamefont.css` (or `fonts/gamefont.css` in MZ) to point `@font-face` to a CJK/Hangul `.ttf`/`.otf` font bundled in `fonts/`.
- **Control codes**: Preserve `\N[1]` (actor), `\C[2]` (color), `\V[5]` (variable), `\I[10]` (icon), `\P[1]` (party), `\.` / `\|` (wait).
- **VX Ace**: Unpack `Game.rgss3a` with `rvpacker` or `Translator++`, translate, and repack.

## Ren'Py

- **Adding a brand-new language**: Ren'Py natively supports adding a new language under `game/tl/<target_lang>/` (for example, `game/tl/chinese/` or `game/tl/korean/`) even if the game shipped in English/Japanese only.
- **Font & default language**: In `game/tl/<target_lang>/common.rpy`, set:
  ```python
  define gui.text_font = "NotoSansCJKsc-Regular.otf"
  ```
  And in `game/options.rpy` (or an init script), set `config.default_language = "chinese"` (or `"korean"`).
- **Tags**: Preserve `[player_name]` and `{b}...{/b}`, `{i}...{/i}`, `{color=#fff}...{/color}`, `{w}`, `{p}` verbatim.
