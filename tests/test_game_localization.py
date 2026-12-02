import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "skills" / "game-localization" / "scripts"
SKILL_MD = Path(__file__).resolve().parent.parent / "skills" / "game-localization" / "SKILL.md"
GLOSSARY_CSV = Path(__file__).resolve().parent.parent / "skills" / "game-localization" / "assets" / "glossary-template.csv"

sys.path.insert(0, str(SCRIPTS_DIR))
import scan_game
import extract_text
import qa_check
import apply_patch


class TestGameLocalizationSuite(unittest.TestCase):
    def test_skill_md_validation(self):
        text = SKILL_MD.read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertLess(len(lines), 500, "SKILL.md must be under 500 lines")
        self.assertNotIn("—", text, "SKILL.md must not contain em-dashes")
        self.assertNotIn("–", text, "SKILL.md must not contain en-dashes")
        self.assertTrue(text.startswith("---\nname: game-localization\n"))

    def test_end_to_end_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            game_dir = Path(tmp) / "sample_game"
            (game_dir / "www" / "data").mkdir(parents=True)
            (game_dir / "www" / "data" / "System.json").write_text(
                json.dumps({
                    "id": "sys_01",
                    "gameTitle": "Starlight Odyssey",
                    "currencyUnit": "G",
                    "messages": {
                        "actionFailure": "There was no effect on %1!",
                        "levelUp": "{0} is now Level {1}!"
                    }
                }, indent=2),
                encoding="utf-8",
            )
            (game_dir / "dialogue.csv").write_text(
                "key,en\nintro,\"Welcome, <color=#ff0>Hero</color>!\"\n",
                encoding="utf-8",
            )
            (game_dir / "ui.ini").write_text(
                "[Menu]\nStart=New Game\nQuit=Exit\n",
                encoding="utf-8",
            )
            (game_dir / "strings.xml").write_text(
                '<?xml version="1.0" encoding="utf-8"?><strings><item text="Save">Save Progress</item></strings>',
                encoding="utf-8",
            )
            (game_dir / "game.po").write_text(
                'msgid ""\nmsgstr "Content-Type: text/plain; charset=UTF-8\\n"\n\nmsgctxt "UI"\nmsgid "Settings"\nmsgstr ""\n',
                encoding="utf-8",
            )
            (game_dir / "tl_zh.rpy").write_text(
                'translate zh strings:\n    old "Continue"\n    new ""\n',
                encoding="utf-8",
            )
            (game_dir / "quests.yaml").write_text(
                'quest:\n  title: "Lost Relic"\n',
                encoding="utf-8",
            )

            # 1. Scan
            scan_out = Path(tmp) / "scan.json"
            self.assertEqual(scan_game.main([str(game_dir), "--out", str(scan_out)]), 0)
            scan_data = json.loads(scan_out.read_text(encoding="utf-8"))
            self.assertIn("rpgmaker", scan_data["engine"]["detected_engines"])
            self.assertIn("renpy", scan_data["engine"]["detected_engines"])
            self.assertEqual(scan_data["total_candidate_files"], 7)

            # 2. Extract
            bundle_path = Path(tmp) / "bundle.json"
            self.assertEqual(extract_text.main(["--input", str(game_dir), "--out", str(bundle_path)]), 0)
            bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
            sources = {e["source"]: e for e in bundle["entries"]}
            self.assertNotIn("sys_01", sources)
            self.assertIn("Starlight Odyssey", sources)
            self.assertIn("Lost Relic", sources)
            self.assertIn("{0} is now Level {1}!", sources)

            # 3. Translate
            translations = {
                "Starlight Odyssey": "星光奥德赛",
                "G": "金币",
                "There was no effect on %1!": "对 %1 没有效果！",
                "{0} is now Level {1}!": "{0} 升到了 {1} 级！",
                "Welcome, <color=#ff0>Hero</color>!": "欢迎你，<color=#ff0>勇者</color>！",
                "New Game": "新游戏",
                "Exit": "退出",
                "Save Progress": "保存进度",
                "Save": "保存",
                "Settings": "设置",
                "Continue": "继续游戏",
                "Lost Relic": "失落遗物",
            }
            for e in bundle["entries"]:
                e["target"] = translations[e["source"]]
            bundle_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")

            # 4. QA Check (strict pass)
            qa_out = Path(tmp) / "qa.json"
            self.assertEqual(
                qa_check.main([str(bundle_path), "--glossary", str(GLOSSARY_CSV), "--strict", "--out", str(qa_out)]),
                0,
            )
            qa_data = json.loads(qa_out.read_text(encoding="utf-8"))
            self.assertEqual(qa_data["error_count"], 0)
            self.assertEqual(qa_data["warning_count"], 0)

            # 4b. QA Check catches broken placeholder
            broken = json.loads(bundle_path.read_text(encoding="utf-8"))
            for e in broken["entries"]:
                if "{0}" in e["source"]:
                    e["target"] = "升到了 {1} 级！"
            broken_path = Path(tmp) / "broken.json"
            broken_path.write_text(json.dumps(broken, ensure_ascii=False, indent=2), encoding="utf-8")
            self.assertEqual(qa_check.main([str(broken_path), "--strict"]), 1)

            # 5. Apply patch
            patch_dir = Path(tmp) / "patch"
            self.assertEqual(
                apply_patch.main([str(bundle_path), "--source-root", str(game_dir), "--mode", "patch", "--out-dir", str(patch_dir)]),
                0,
            )
            patched_sys = json.loads((patch_dir / "www" / "data" / "System.json").read_text(encoding="utf-8"))
            self.assertEqual(patched_sys["gameTitle"], "星光奥德赛")
            self.assertIn("继续游戏", (patch_dir / "tl_zh.rpy").read_text(encoding="utf-8"))
            self.assertIn("设置", (patch_dir / "game.po").read_text(encoding="utf-8"))
            self.assertIn("新游戏", (patch_dir / "ui.ini").read_text(encoding="utf-8"))
            self.assertIn("失落遗物", (patch_dir / "quests.yaml").read_text(encoding="utf-8"))

            # 6. Export XUnity.AutoTranslator format
            xunity_dir = Path(tmp) / "xunity"
            self.assertEqual(apply_patch.main([str(bundle_path), "--mode", "xunity", "--out-dir", str(xunity_dir)]), 0)
            xunity_txt = (xunity_dir / "Translation.txt").read_text(encoding="utf-8")
            self.assertIn("Starlight Odyssey=星光奥德赛", xunity_txt)


if __name__ == "__main__":
    unittest.main()
