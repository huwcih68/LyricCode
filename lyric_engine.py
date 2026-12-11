"""Read lyric files and schedule deterministic typing, independently of rendering."""
from __future__ import annotations

import bisect
import json
import random
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Line:
    at: float
    duration: float
    text: str
    indent: int = 0


@dataclass(frozen=True)
class CodeLine(Line):
    # Character ranges carrying the lyric, including words used as identifiers.
    # This metadata exists only in the rendered timeline, never in saved JSON.
    lyric_spans: tuple[tuple[int, int], ...] = ()


def load_lyrics(path: Path, interval: float = 3, duration: float = 1.8) -> list[Line]:
    if interval <= 0 or duration <= 0:
        raise ValueError("Khoảng cách dòng và thời gian gõ phải lớn hơn 0.")
    content = path.read_text(encoding="utf-8-sig")
    lines: list[Line] = []
    if path.suffix.lower() == ".json":
        data = json.loads(content)
        if not isinstance(data, list):
            raise ValueError("File lời .json phải chứa một danh sách các dòng.")
        for i, row in enumerate(data):
            if not isinstance(row, dict) or not isinstance(row.get("text"), str):
                raise ValueError(f"Dòng JSON {i + 1} cần có text là chuỗi.")
            lines.append(Line(float(row.get("at", i * interval)),
                              float(row.get("duration", duration)), row["text"],
                              int(row.get("indent", 0))))
    elif path.suffix.lower() == ".lrc":
        stamp = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")
        offset = 0.0
        for raw in content.splitlines():
            offset_match = re.fullmatch(r"\[offset:([+-]?\d+)\]", raw.strip(), re.I)
            if offset_match:
                offset = int(offset_match[1]) / 1000
            matches = list(stamp.finditer(raw))
            if matches:
                text = stamp.sub("", raw).strip()
                for match in matches:
                    lines.append(Line(int(match[1]) * 60 + float(match[2]), duration, text))
        lines = [Line(max(0, x.at + offset), x.duration, x.text) for x in lines]
    else:
        for i, raw in enumerate(content.splitlines()):
            expanded = raw.expandtabs(4)
            indent = (len(expanded) - len(expanded.lstrip(" "))) // 4
            lines.append(Line(i * interval, duration, expanded.lstrip(" "), indent))
    if not lines:
        raise ValueError(f"File lời bài hát trống hoặc không có mốc thời gian: {path.name}")
    lines.sort(key=lambda x: x.at)
    import math
    for line in lines:
        if not math.isfinite(line.at) or not math.isfinite(line.duration):
            raise ValueError("Mốc thời gian phải là số hữu hạn.")
        if line.at < 0 or line.duration <= 0 or line.indent < 0 or line.indent > 32:
            raise ValueError("at >= 0, duration > 0 và indent từ 0 đến 32.")
        if "\n" in line.text or "\r" in line.text:
            raise ValueError("Mỗi mục lời chỉ được chứa một dòng văn bản.")
    return lines


def lyrics_to_code(lines: list[Line], seed: int | str | None = None, random_indent: bool = True) -> list[Line]:
    """Wrap ordinary lyrics in varied display code, once per loaded song.

    Lyric words used for identifiers are consumed, not repeated in the string.
    Keep one row per phrase and its original schedule; optionally vary indentation.
    """
    rng = random.Random(None if seed == "random" else seed)
    indent_rng = random.Random()
    indent_rng.setstate(rng.getstate())
    indent_level = 0
    previous_style = -1
    result = []
    for i, line in enumerate(lines):
        if not line.text.strip():
            result.append(line)
            continue
        # Consume only leading whole words; punctuation/quotes remain intact.
        words = []
        consumed = 0
        for _ in range(rng.randint(1, 3)):
            match = re.match(r"\s*([^\W\d_]+)", line.text[consumed:])
            if not match:
                break
            word = match[1]
            normalized = unicodedata.normalize("NFD", word.replace("đ", "d").replace("Đ", "D"))
            word = "".join(c for c in normalized if not unicodedata.combining(c))
            # Non-Latin scripts remain readable Unicode identifiers.
            words.append(word)
            consumed += match.end()
        name = words[0].lower() + "".join(w.capitalize() for w in words[1:]) if words else "lyric"
        if name in KEYWORDS | LITERALS:
            name = "lyric" + name.capitalize()
        remainder = line.text[consumed:].lstrip() if consumed else line.text
        value = json.dumps(remainder, ensure_ascii=False)
        # Compact expressions keep the visual rhythm at one row per lyric.
        styles = (
            f"{name}(() => {value});",
            f"const {name}{i + 1:02d} = {{ text: {value} }};",
            f"true && {name}({value});",
            f"{name}({value});",
            f"const {name}{i + 1:02d} = () => [{value}];",
            f"{name}(() => {{ return {value}; }});",
            f"{name}(() => [{value}]);",
            f"{name}([{value}]);",
        )
        # Avoid repeating the same template on adjacent nonempty lines.
        style = rng.choice([n for n in range(len(styles)) if n != previous_style])
        previous_style = style
        if random_indent:
            # Move by at most one tab per phrase, bounded to two extra levels.
            # Compute once on load, so pause/restart/seek never reshuffle rows.
            indent_level = indent_rng.choice([level for level in range(3)
                                             if abs(level - indent_level) == 1])
        text = styles[style]
        name_start = text.index(name)
        value_start = text.index(value) + 1
        spans = []
        if consumed:
            spans.append((name_start, name_start + len(name)))
        if remainder:
            spans.append((value_start, value_start + len(value) - 2))
        result.append(CodeLine(line.at, line.duration, text,
                               min(32, line.indent + indent_level), tuple(spans)))
    return result


TOKEN = re.compile(
    r'(?P<comment>//.*|\#.*)|(?P<string>"(?:\\.|[^"\\])*"?|\'(?:\\.|[^\'\\])*\'?)'
    r'|(?P<number>\b\d+(?:\.\d+)?\b)|(?P<identifier>[^\W\d]\w*)'
    r'|(?P<operator>=>|->|&&|\|\||===|!==|==|!=|<<|>>|[&|!+*/%=<>?:-])'
    r'|(?P<bracket>[{}\[\]()])|(?P<other>.)', re.UNICODE
)
KEYWORDS = {"const", "let", "var", "function", "return", "if", "else", "for", "while", "new", "async", "await", "class", "import", "from", "export", "def"}
LITERALS = {"true", "false", "null", "undefined", "None", "True", "False"}


def colored_tokens(text: str) -> list[tuple[str, str]]:
    """A small display lexer; the input is never executed."""
    result = []
    for m in TOKEN.finditer(text):
        kind = m.lastgroup
        word = m.group()
        if kind == "identifier":
            tail = text[m.end():].lstrip()
            if word in KEYWORDS:
                kind = "keyword"
            elif word in LITERALS:
                kind = "literal"
            elif tail.startswith("("):
                kind = "function"
            else:
                kind = "variable"
        result.append((word, kind or "other"))
    return result


class Timeline:
    def __init__(self, lines: list[Line]):
        self.lines = lines
        # Decorative prefixes get a short lead-in, using only the available gap.
        # Back-to-back phrases keep their lyric windows exactly where they are.
        self.starts = []
        for i, line in enumerate(lines):
            start = line.at
            if isinstance(line, CodeLine) and line.lyric_spans:
                previous_end = min(lines[i - 1].at + lines[i - 1].duration, line.at) if i else float("-inf")
                start = max(previous_end, line.at - .18)
            self.starts.append(start)
        self.events: list[list[float]] = []
        for i, line in enumerate(lines):
            if isinstance(line, CodeLine) and line.lyric_spans:
                self.events.append(self.lyric_events(i, line))
                continue
            # Fit before the next line; punctuation adds small human-like pauses.
            span = line.duration
            if i + 1 < len(lines):
                span = min(span, max(0, lines[i + 1].at - line.at))
            weights = [2.2 if c in ',;:.' else 1.5 if c.isspace() else
                       0.8 + ((j * 17 + i * 7) % 9) / 20 for j, c in enumerate(line.text)]
            total = sum(weights) or 1
            elapsed = 0.0
            events = []
            for weight in weights:
                elapsed += weight
                events.append(line.at + span * elapsed / total)
            self.events.append(events)
        self.end = max((e[-1] if e else x.at) for e, x in zip(self.events, lines))

    def lyric_events(self, index, line):
        spans = line.lyric_spans
        next_start = self.starts[index + 1] if index + 1 < len(self.lines) else float("inf")
        end = min(line.at + line.duration, next_start)
        duration = max(0, end - line.at)
        lyric_count = sum(stop - start for start, stop in spans)
        middle_count = spans[-1][1] - spans[0][0] - lyric_count
        middle_time = min(.12, duration * .12) if middle_count else 0
        lyric_time = max(0, duration - middle_time)
        events = []
        elapsed = line.at
        for char in range(len(line.text)):
            if char < spans[0][0]:
                at = self.starts[index] + (line.at - self.starts[index]) * (char + 1) / spans[0][0]
            elif char < spans[-1][1]:
                is_lyric = any(start <= char < stop for start, stop in spans)
                elapsed += lyric_time / lyric_count if is_lyric else middle_time / middle_count
                at = min(end, elapsed)
                if char == spans[-1][1] - 1:
                    at = end
            else:
                suffix_count = len(line.text) - spans[-1][1]
                # Give short closing expressions a visible typing rhythm;
                # keep lyric timing fixed and fit within the available gap.
                tail_time = min(.32, suffix_count * .045, max(0, next_start - end))
                at = end + tail_time * (char - spans[-1][1] + 1) / suffix_count
            events.append(at)
        return events

    def state(self, seconds: float) -> tuple[int, int, float]:
        index = bisect.bisect_right(self.starts, seconds) - 1
        if index < 0:
            return -1, 0, float("-inf")
        count = bisect.bisect_right(self.events[index], seconds + 1e-9)
        last_tick = self.events[index][count - 1] if count else float("-inf")
        return index, count, last_tick

    def completion(self, index: int, count: int) -> tuple[str, list[str]] | None:
        if index < 0:
            return None
        text = self.lines[index].text
        for m in TOKEN.finditer(text):
            if m.lastgroup != "identifier" or m.group() in KEYWORDS | LITERALS:
                continue
            if m.start() + 2 <= count < m.end():
                prefix = text[m.start():count]
                words = [m.group()]
                for line in self.lines:
                    for token in TOKEN.finditer(line.text):
                        word = token.group()
                        if token.lastgroup == "identifier" and word.startswith(prefix) and word not in words:
                            words.append(word)
                return prefix, words[:5]
        return None
