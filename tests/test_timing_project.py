import json
from pathlib import Path
import tempfile
import tomllib
import unittest

from lyric_engine import Line, load_lyrics
from timing_project import TimingProject, update_file_config


class TimingProjectTests(unittest.TestCase):
    def test_duration_ripple_preserves_gaps_and_undo_redo(self):
        rows = [Line(0, 2, "Một"), Line(3, 2, "Hai"), Line(6, 2, "Ba")]
        project = TimingProject(rows, Path("unused.json"))
        project.edit(0, duration=4)
        self.assertEqual([x.at for x in project.lines], [0, 5, 8])
        self.assertTrue(project.dirty)
        project.undo()
        self.assertEqual(project.lines, rows)
        project.redo()
        self.assertEqual(project.lines[0].duration, 4)

    def test_invalid_overlap_is_rejected_without_mutation(self):
        rows = [Line(0, 2, "Một"), Line(3, 2, "Hai")]
        project = TimingProject(rows, Path("unused.json"))
        for kwargs in ({"duration": 4, "ripple": False}, {"at": -1}, {"duration": float("nan")}):
            with self.assertRaises(ValueError):
                project.edit(0, **kwargs)
            self.assertEqual(project.lines, rows)

    def test_save_reload_and_config_preserve_other_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "lyrics.txt"
            source.write_text("Một ngày\nNắng mai", encoding="utf-8")
            project = TimingProject.open(source)
            self.assertEqual([x.at for x in project.lines], [0, 3])
            project.edit(0, duration=3.5)
            project.save()
            reopened = TimingProject.open(source)
            self.assertEqual(reopened.lines, project.lines)
            self.assertEqual(load_lyrics(project.target), project.lines)
            config = root / "config.toml"
            config.write_text('[files]\nlyrics="lyrics.txt" # old\nmusic=""\n\n[editor]\nfont_size=23\n', encoding="utf-8")
            audio = root / "nhạc \"mới\".mp3"
            update_file_config(config, {"lyrics": project.target, "music": audio})
            data = tomllib.loads(config.read_text(encoding="utf-8"))
            self.assertEqual(data["files"]["lyrics"], "lyrics.json")
            self.assertEqual(data["files"]["music"], audio.name)
            self.assertEqual(data["editor"]["font_size"], 23)
            self.assertEqual(source.read_text(encoding="utf-8"), "Một ngày\nNắng mai")

    def test_drag_uses_baseline_without_cumulative_ripple(self):
        rows = [Line(0, 2, "Một"), Line(3, 2, "Hai")]
        project = TimingProject(rows, Path("unused.json"))
        project.edit(0, duration=3, baseline=rows, record=False)
        project.edit(0, duration=4, baseline=rows, record=False)
        self.assertEqual(project.lines[1].at, 5)


if __name__ == "__main__":
    unittest.main()
