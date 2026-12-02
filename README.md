# game-localization

一套标准化的游戏本地化（汉化 / 韩化 / i18n / L10n）AI Agent Skill 套件，专门解决**游戏未内置目标语言**（例如英文/日文游戏无中文或韩文）的本地化难题。

## 三种无内置语言落地方案

1. **源语言覆写补丁（`--mode patch`）**：保持原语言文件名与槽位（如 `en.json`、`www/data/*.json`），在独立补丁目录输出译文，不修改游戏源代码。
2. **原生新增语言槽**：为支持多语言扩展的引擎（如 Ren'Py `game/tl/<lang>/`、Godot `.csv`/`.po`）新增全新语言列或目录，并配置默认字体。
3. **运行时文本拦截（`--mode xunity`）**：针对无散装文本的编译型 Unity 游戏，导出 `XUnity.AutoTranslator` 格式的 `Translation.txt`（`原文=译文`），配合 BepInEx 运行时注入。

## 支持范围

- **游戏引擎**: Unity, Unreal Engine, Godot, RPG Maker (MV / MZ / VX Ace), Ren'Py
- **文件格式**: `.json`, `.yaml` / `.yml`, `.csv` / `.tsv`, `.xml`, `.ini` / `.cfg`, `.po` / `.pot`, `.rpy`, `XUnity.AutoTranslator` (`Translation.txt`)
- **运行依赖**: 仅需 Python 3.9+ 标准库

## 快速开始

```bash
# 1. 扫描游戏目录与编码
python3 skills/game-localization/scripts/scan_game.py /path/to/game --out scan_report.json

# 2. 提取待翻译文本
python3 skills/game-localization/scripts/extract_text.py --input /path/to/game --out l10n_bundle.json

# 3. 翻译完成后执行严格质检
python3 skills/game-localization/scripts/qa_check.py l10n_bundle.json \
  --glossary skills/game-localization/assets/glossary-template.csv \
  --strict --out qa_report.json

# 4a. 生成独立补丁包（不破坏原游戏文件）
python3 skills/game-localization/scripts/apply_patch.py l10n_bundle.json \
  --source-root /path/to/game --mode patch --out-dir ./l10n_patch

# 4b. 或导出 Unity 运行时拦截文件 (XUnity.AutoTranslator)
python3 skills/game-localization/scripts/apply_patch.py l10n_bundle.json \
  --mode xunity --out-dir ./BepInEx/Translation/zh/Text
```

## 运行测试

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT
