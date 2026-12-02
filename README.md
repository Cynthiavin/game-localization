# game-localization

一套标准化的游戏本地化（汉化 / i18n / L10n）AI Agent Skill 套件，支持主流游戏引擎与常见文本格式的全流程自动化处理：目录扫描、结构化提取、术语表与翻译、占位符/富文本/编码质检，以及非破坏性补丁生成。

## 目录结构

```text
game-localization-skill/
├── README.md
├── LICENSE
├── .gitignore
├── skills/
│   └── game-localization/
│       ├── SKILL.md
│       ├── scripts/
│       │   ├── scan_game.py       # 引擎识别、语言文件发现与编码探测
│       │   ├── extract_text.py    # 统一提取为中间 JSON Bundle
│       │   ├── qa_check.py        # 占位符、标签、术语表、长度与编码质检
│       │   └── apply_patch.py     # 安全写回（Patch 补丁模式 / 备份覆写模式）
│       ├── references/
│       │   ├── engine-adapters.md # Unity / Unreal / Godot / RPG Maker / Ren'Py 适配指南
│       │   ├── text-formats.md    # JSON / YAML / CSV / XML / INI / PO / RPY 规范
│       │   └── qa-and-glossary.md # 质检规则、术语表与 CJK 字体/编码适配
│       └── assets/
│           └── glossary-template.csv
└── tests/
    └── test_game_localization.py
```

## 支持范围

- **游戏引擎**: Unity, Unreal Engine, Godot, RPG Maker (MV / MZ / VX Ace), Ren'Py
- **文件格式**: `.json`, `.yaml` / `.yml`, `.csv` / `.tsv`, `.xml`, `.ini` / `.cfg`, `.po` / `.pot`, `.rpy`
- **运行依赖**: 仅需 Python 3.9+ 标准库（零第三方强制依赖；若安装 `PyYAML` 会自动启用完整 YAML 解析）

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

# 4. 生成独立补丁包（不破坏原游戏文件）
python3 skills/game-localization/scripts/apply_patch.py l10n_bundle.json \
  --source-root /path/to/game --mode patch --out-dir ./l10n_patch
```

## 运行测试

```bash
python3 -m unittest discover -s tests -v
```

## 安装到兼容 Agent

将 `skills/game-localization/` 复制到你的 Agent 技能目录，或上传至 GitHub 后通过技能管理工具导入。

## License

MIT
