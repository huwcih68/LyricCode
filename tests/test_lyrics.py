import tempfile
import json
import unittest
from pathlib import Path

from lyric_engine import Line, Timeline, colored_tokens, load_lyrics, lyrics_to_code


class LyricsTests(unittest.TestCase):
    def load(self, name, content):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / name
            path.write_text(content, encoding="utf-8-sig")
            return load_lyrics(path)

    def test_json_retains_vietnamese_and_indent(self):
        rows = self.load("song.json", '[{"at":2,"duration":1,"indent":2,"text":"nụ cười"}]')
        self.assertEqual(rows, [Line(2, 1, "nụ cười", 2)])

    def test_lrc_multiple_timestamps_offset_and_metadata(self):
        rows = self.load("song.lrc", "[ti:Title]\n[offset:-500]\n[00:01.00][00:04.00]Nắng mai\n")
        self.assertEqual([x.at for x in rows], [0.5, 3.5])
        self.assertEqual([x.text for x in rows], ["Nắng mai", "Nắng mai"])

    def test_txt_preserves_indentation_and_empty_lines(self):
        rows = self.load("song.txt", "hello\n\n\t    world")
        self.assertEqual([x.at for x in rows], [0, 3, 6])
        self.assertEqual(rows[2].indent, 2)

    def test_timeline_fits_lines_before_next_and_supports_seeking(self):
        timeline = Timeline([Line(1, 9, "hello"), Line(3, 1, "world")])
        self.assertEqual(timeline.state(0)[:2], (-1, 0))
        self.assertEqual(timeline.state(2.999)[0], 0)
        self.assertAlmostEqual(timeline.events[0][-1], 3)
        self.assertEqual(timeline.state(4)[:2], (1, 5))
        self.assertLess(timeline.state(1.5)[1], 5)
        self.assertEqual(timeline.state(4)[:2], (1, 5))

    def test_no_completion_inside_strings_or_comments(self):
        text = 'heart.remember("remember"); // remember'
        timeline = Timeline([Line(0, 2, text)])
        self.assertEqual(timeline.completion(0, 9)[0], "rem")
        self.assertIsNone(timeline.completion(0, 18))
        self.assertIsNone(timeline.completion(0, len(text) - 2))

    def test_lexer_preserves_text_and_strings_with_comment_markers(self):
        text = 'const link = "https://example.test/ấm"; // ghi nhớ'
        tokens = colored_tokens(text)
        self.assertEqual("".join(word for word, _ in tokens), text)
        self.assertIn(('"https://example.test/ấm"', "string"), tokens)
        self.assertEqual(tokens[-1][1], "comment")

    def test_rejects_invalid_schedule_and_multiline_entries(self):
        for content in ('[]', '[{"text":"x","duration":0}]',
                        '[{"text":"x","at":-1}]', '[{"text":"x","at":NaN}]',
                        '[{"text":"a\\nb"}]'):
            with self.subTest(content=content), self.assertRaises(ValueError):
                self.load("song.json", content)

    def test_auto_code_preserves_schedule_and_escapes_remaining_lyrics(self):
        original = 'Nói "xin chào" \\ rồi đi // nhé 😊'
        lines = [Line(i * 3, 2, original) for i in range(50)]
        converted = lyrics_to_code(lines, seed=42)
        self.assertEqual(len(converted), len(lines))
        for before in lines:
            rows = [row for row in converted if before.at <= row.at < before.at + before.duration]
            self.assertEqual(rows[0].at, before.at)
            self.assertAlmostEqual(rows[-1].at + rows[-1].duration, before.at + before.duration)
            strings = [word for row in rows for word, kind in colored_tokens(row.text) if kind == "string"]
            self.assertEqual([json.loads(word) for word in strings], [original[len("Nói "):]])
            self.assertIn("noi", "\n".join(row.text for row in rows))
        self.assertGreater(len({line.text for line in converted}), 5)

    def test_identifier_words_are_not_repeated_in_literal(self):
        for seed in range(40):
            converted = lyrics_to_code([Line(0, 2, "Một ngày thật đẹp")], seed)
            strings = [json.loads(word) for row in converted for word, kind in colored_tokens(row.text) if kind == "string"]
            self.assertEqual(len(strings), 1)
            remainder = strings[0]
            expected = {"ngày thật đẹp": "mot", "thật đẹp": "motNgay", "đẹp": "motNgayThat"}
            self.assertIn(remainder, expected)
            identifiers = [word for row in converted for word, kind in colored_tokens(row.text)
                           if kind in ("function", "variable")]
            self.assertEqual(sum(word == expected[remainder] or
                                 word == expected[remainder] + "01" for word in identifiers), 1)

    def test_short_and_nonword_lyrics_keep_punctuation(self):
        for text in ("Ơi!", "123 hello", "😊", '"Xin chào"', "..."):
            for seed in range(5):
                result = lyrics_to_code([Line(0, 1, text)], seed)
                strings = [json.loads(word) for row in result for word, kind in colored_tokens(row.text) if kind == "string"]
                self.assertEqual(strings, ["!" if text == "Ơi!" else text])

    def test_auto_code_seed_replays_and_does_not_mutate_input(self):
        lines = [Line(0, 1, "Nắng mai"), Line(3, 1, ""), Line(6, 2, "Ngày mới")]
        self.assertEqual(lyrics_to_code(lines, 42), lyrics_to_code(lines, 42))
        self.assertNotEqual(lyrics_to_code(lines, 42), lyrics_to_code(lines, 43))
        self.assertIn(lines[1], lyrics_to_code(lines, 42))
        self.assertEqual(lines[0].text, "Nắng mai")

    def test_auto_code_works_after_importing_lrc(self):
        lines = self.load("song.lrc", "[00:01.50]Ngày mới\n[00:04.00]Nắng mai")
        converted = lyrics_to_code(lines, 7)
        timeline = Timeline(converted)
        self.assertEqual(timeline.starts[0], 1.5)
        self.assertIn(4, timeline.starts)
        self.assertEqual(timeline.state(6)[:2], (len(converted) - 1, len(converted[-1].text)))

    def test_single_line_code_balances_brackets_and_keeps_indent(self):
        seen_operators = set()
        for seed in range(50):
            rows = lyrics_to_code([Line(0, 3, "Một ngày thật đẹp", 1)], seed, random_indent=False)
            self.assertEqual(len(rows), 1)
            self.assertNotIn("\n", rows[0].text)
            self.assertNotIn("\r", rows[0].text)
            stack = []
            for row in rows:
                self.assertEqual(row.indent, 1)
                for word, kind in colored_tokens(row.text):
                    if kind == "operator":
                        seen_operators.add(word)
                    if kind != "bracket":
                        continue
                    if word in "([{":
                        stack.append(word)
                    else:
                        self.assertTrue(stack)
                        self.assertEqual(stack.pop(), {")": "(", "]": "[", "}": "{"}[word])
            self.assertFalse(stack)
        self.assertTrue({"=>", "&&", "&"}.issubset(seen_operators))

    def test_single_row_schedule_preserved_even_when_phrases_overlap(self):
        lines = [Line(1, 10, "Một ngày thật đẹp"), Line(2, 1, "Nắng mai")]
        rows = lyrics_to_code(lines, 42)
        self.assertEqual([(row.at, row.duration) for row in rows],
                         [(line.at, line.duration) for line in lines])
        timeline = Timeline(rows)
        self.assertAlmostEqual(timeline.events[0][-1], 2)

    def test_random_indent_is_bounded_repeatable_and_keeps_schedule(self):
        lines = [Line(i * 3, 2, "Một ngày thật đẹp", 1) for i in range(40)]
        rows = lyrics_to_code(lines, 42)
        self.assertEqual(rows, lyrics_to_code(lines, 42))
        self.assertEqual({row.indent for row in rows}, {1, 2, 3})
        for before, after in zip(lines, rows):
            self.assertEqual((before.at, before.duration), (after.at, after.duration))
        for left, right in zip(rows, rows[1:]):
            self.assertEqual(abs(left.indent - right.indent), 1)
        plain = lyrics_to_code(lines, 42, random_indent=False)
        self.assertEqual([row.text for row in rows], [row.text for row in plain])
        self.assertEqual({row.indent for row in plain}, {1})


if __name__ == "__main__":
    unittest.main()
