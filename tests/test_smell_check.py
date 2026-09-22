"""Tests for skills/godot/scripts/smell_check.py. Run: python -m unittest discover tests"""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "godot" / "scripts"))

import smell_check  # noqa: E402


def codes(source: str) -> list[str]:
    return [finding.code for finding in smell_check.check_source(Path("x.gd"), source)]


class SmellCheckTest(unittest.TestCase):
    def test_flags_drawn_text_and_fallback_font(self) -> None:
        source = "func _draw() -> void:\n\tdraw_string(ThemeDB.fallback_font, Vector2.ZERO, \"hi\")\n"
        self.assertEqual(codes(source), ["G01", "G02"])

    def test_ignores_patterns_inside_strings_and_comments(self) -> None:
        source = 'func f() -> void:\n\tvar c := Color("#eab93c")  # draw_string(x)\n\tprint("set_meta(")\n'
        self.assertEqual(codes(source), [])

    def test_meta_stylebox_and_ui_in_code(self) -> None:
        source = (
            "func _ready() -> void:\n"
            "\tset_meta(\"selected\", true)\n"
            "\tvar s := StyleBoxFlat.new()\n"
            "\tvar l := Label.new()\n"
        )
        self.assertEqual(codes(source), ["G03", "G04", "G05"])

    def test_rebuild_by_free(self) -> None:
        source = (
            "func rebuild() -> void:\n"
            "\tfor child in hand.get_children():\n"
            "\t\thand.remove_child(child)\n"
            "\t\tchild.queue_free()\n"
        )
        self.assertEqual(codes(source), ["G06"])

    def test_rect_hit_test_and_literal_viewport(self) -> None:
        source = (
            "func hit(p: Vector2) -> bool:\n"
            "\treturn Rect2(Vector2.ZERO, Vector2(1280.0, 600.0)).has_point(p)\n"
        )
        self.assertEqual(codes(source), ["G07", "G10"])

    def test_frame_rules_only_fire_in_their_functions(self) -> None:
        source = (
            "func _physics_process(_delta: float) -> void:\n"
            "\tlabel.text = \"x\"\n"
            "\tqueue_redraw()\n"
            "\n"
            "func _on_changed() -> void:\n"
            "\tlabel.text = \"x\"\n"
            "\tqueue_redraw()\n"
        )
        self.assertEqual(codes(source), ["G11", "G08"])

    def test_untyped_onready(self) -> None:
        source = "@onready var hud = $FarmUI/PlayHud\n@onready var money: Label = %Money\n"
        self.assertEqual(codes(source), ["G09"])

    def test_godot_ok_tag_on_line_or_above(self) -> None:
        source = (
            "func _draw() -> void:\n"
            "\tdraw_string(font, p, t)  # godot-ok: debug overlay\n"
            "\t# godot-ok: grid of 400 cells\n"
            "\tdraw_string(font, p, t)\n"
            "\tdraw_string(font, p, t)\n"
        )
        self.assertEqual(codes(source), ["G01"])

    def test_container_child_offsets_in_scene(self) -> None:
        scene = (
            '[node name="Card" type="PanelContainer"]\n'
            "custom_minimum_size = Vector2(92, 90)\n"
            "\n"
            '[node name="Margin" type="MarginContainer" parent="."]\n'
            "layout_mode = 2\n"
            "\n"
            '[node name="Name" type="Label" parent="Margin"]\n'
            "layout_mode = 2\n"
            "\n"
            '[node name="Pip" type="Panel" parent="."]\n'
            "layout_mode = 0\n"
            "offset_left = 63.0\n"
            "\n"
            '[node name="Cost" type="Label" parent="Pip"]\n'
            "layout_mode = 1\n"
            "\n"
            "; godot-ok: overlay sized by script\n"
            '[node name="Border" type="Panel" parent="."]\n'
            "layout_mode = 1\n"
            "\n"
            '[node name="Glow" type="Panel" parent="."]\n'
            "layout_mode = 1\n"
        )
        findings = smell_check.check_scene(Path("x.tscn"), scene)
        self.assertEqual([(f.code, f.line) for f in findings], [("G12", 10), ("G12", 21)])

    def test_exclude_matches_file_and_folder_names_by_glob(self) -> None:
        parts_debug_file = ("scripts", "ui", "AudioDebugPanel.gd")
        parts_debug_dir = ("scripts", "debug", "Grid.gd")
        parts_game = ("scripts", "ui", "HPBar.gd")
        excludes = {"debug", "*Debug*"}
        self.assertTrue(smell_check.is_excluded(parts_debug_file, excludes))
        self.assertTrue(smell_check.is_excluded(parts_debug_dir, excludes))
        self.assertFalse(smell_check.is_excluded(parts_game, excludes))

    def test_baseline_ignores_known_findings_and_fails_on_new_ones(self) -> None:
        fixture = Path(__file__).with_name("fixture_baseline")
        fixture.mkdir(exist_ok=True)
        baseline = fixture / "baseline.txt"
        source = fixture / "a.gd"
        try:
            source.write_text('func f() -> void:\n\tset_meta("a", 1)\n', encoding="utf-8")
            self.assertEqual(smell_check.main([str(source), "--write-baseline", str(baseline)]), 0)
            self.assertEqual(smell_check.main([str(source), "--baseline", str(baseline)]), 0)
            # A line added above shifts line numbers; the known finding still matches.
            source.write_text(
                'func f() -> void:\n\tpass\n\tset_meta("a", 1)\n\tset_meta("b", 2)\n',
                encoding="utf-8",
            )
            self.assertEqual(smell_check.main([str(source), "--baseline", str(baseline)]), 1)
            new, unused = smell_check.apply_baseline(
                smell_check.check_source(source, source.read_text(encoding="utf-8")),
                smell_check.read_baseline(baseline),
            )
            self.assertEqual([f.line for f in new], [4])
            self.assertEqual(unused, 0)
            source.write_text("func f() -> void:\n\tpass\n", encoding="utf-8")
            new, unused = smell_check.apply_baseline(
                smell_check.check_source(source, source.read_text(encoding="utf-8")),
                smell_check.read_baseline(baseline),
            )
            self.assertEqual((new, unused), ([], 1))
        finally:
            for path in fixture.iterdir():
                path.unlink()
            fixture.rmdir()

    def test_exit_codes(self) -> None:
        fixture = Path(__file__).with_name("fixture_tmp")
        fixture.mkdir(exist_ok=True)
        try:
            (fixture / "clean.gd").write_text("func f() -> void:\n\tpass\n", encoding="utf-8")
            self.assertEqual(smell_check.main([str(fixture)]), 0)
            (fixture / "dirty.gd").write_text("func f() -> void:\n\tset_meta(\"a\", 1)\n", encoding="utf-8")
            self.assertEqual(smell_check.main([str(fixture)]), 1)
            self.assertEqual(smell_check.main([str(fixture), "--report"]), 0)
        finally:
            for path in fixture.iterdir():
                path.unlink()
            fixture.rmdir()


if __name__ == "__main__":
    unittest.main()
