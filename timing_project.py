"""Editable lyric timing and atomic JSON/config persistence, independent of UI."""
from __future__ import annotations

from dataclasses import asdict, replace
import json
import math
import os
from pathlib import Path
import re
import tempfile

from lyric_engine import Line, load_lyrics


def atomic_text(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as output:
            output.write(content)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def update_file_config(config_path: Path, values: dict[str, Path | None]):
    """Change only requested [files] entries, preserving other settings/comments."""
    content = config_path.read_text(encoding="utf-8-sig")
    section = re.search(r"(?m)^\[files\][^\n]*\n", content)
    if not section:
        content += "\n[files]\n"
        section = re.search(r"(?m)^\[files\][^\n]*\n", content)
    following = re.search(r"(?m)^\[", content[section.end():])
    end = section.end() + following.start() if following else len(content)
    body = content[section.end():end]
    for key, path in values.items():
        if path is None:
            value = ""
        else:
            try:
                value = Path(os.path.relpath(path, config_path.parent)).as_posix()
            except ValueError:  # Different drive on Windows.
                value = path.as_posix()
        entry = f"{key} = {json.dumps(value, ensure_ascii=False)}"
        pattern = rf"(?m)^{re.escape(key)}\s*=[^\n]*"
        if re.search(pattern, body):
            body = re.sub(pattern, lambda _: entry, body)
        else:
            body = body.rstrip() + "\n" + entry + "\n\n"
    atomic_text(config_path, content[:section.end()] + body + content[end:])


class TimingProject:
    def __init__(self, lines: list[Line], target: Path):
        self.validate(lines)
        self.lines = list(lines)
        self.target = target
        self.saved_lines = list(lines)
        self.undo_stack: list[list[Line]] = []
        self.redo_stack: list[list[Line]] = []

    @classmethod
    def open(cls, path: Path, interval=3.0, duration=1.8):
        lines = load_lyrics(path, interval, duration)
        target = path.with_suffix(".json")
        # Reuse matching timings previously hand-edited next to a TXT/LRC.
        if path.suffix.lower() != ".json" and target.exists():
            saved = load_lyrics(target, interval, duration)
            if [line.text for line in saved] == [line.text for line in lines]:
                lines = saved
        return cls(lines, target)

    @staticmethod
    def validate(lines):
        if not lines:
            raise ValueError("Cần ít nhất một câu lyric.")
        for i, line in enumerate(lines):
            if not math.isfinite(line.at) or not math.isfinite(line.duration) or line.at < 0 or line.duration <= 0:
                raise ValueError("Bắt đầu phải ≥ 0 và duration phải > 0 (giây).")
            if i and line.at < lines[i - 1].at:
                raise ValueError("Thời gian bắt đầu phải tăng theo thứ tự câu.")

    @property
    def dirty(self):
        return self.lines != self.saved_lines

    @property
    def end(self):
        return max(line.at + line.duration for line in self.lines)

    def edit(self, index, at=None, duration=None, ripple=True, baseline=None, record=True):
        original = list(self.lines if baseline is None else baseline)
        old = original[index]
        at = old.at if at is None else round(float(at), 3)
        duration = old.duration if duration is None else round(float(duration), 3)
        new = replace(old, at=at, duration=duration)
        changed = list(original)
        changed[index] = new
        delta = new.at + new.duration - old.at - old.duration
        if ripple:
            for i in range(index + 1, len(changed)):
                changed[i] = replace(changed[i], at=round(changed[i].at + delta, 3))
        # A single active lyric at a time: reject edits that would truncate typing.
        if index and new.at < changed[index - 1].at + changed[index - 1].duration - 0.0001:
            raise ValueError("Câu này đang đè lên câu trước. Hãy chỉnh câu trước hoặc chọn mốc muộn hơn.")
        if index + 1 < len(changed) and new.at + new.duration > changed[index + 1].at + 0.0001:
            raise ValueError("Câu này đang đè lên câu sau. Bật ‘Dịch các câu sau’ hoặc giảm duration.")
        self.validate(changed)
        if record and changed != self.lines:
            self.checkpoint(self.lines)
        self.lines = changed

    def checkpoint(self, previous):
        self.undo_stack.append(list(previous))
        self.undo_stack = self.undo_stack[-100:]
        self.redo_stack.clear()

    def undo(self):
        if self.undo_stack:
            self.redo_stack.append(list(self.lines))
            self.lines = self.undo_stack.pop()

    def redo(self):
        if self.redo_stack:
            self.undo_stack.append(list(self.lines))
            self.lines = self.redo_stack.pop()

    def save(self):
        self.validate(self.lines)
        atomic_text(self.target, json.dumps([asdict(line) for line in self.lines], ensure_ascii=False, indent=2) + "\n")
        self.saved_lines = list(self.lines)
