"""Run: python main.py. Configuration and media paths live in config.toml."""
from __future__ import annotations

import argparse
import math
import os
from pathlib import Path
import sys
import time
import tomllib

from lyric_engine import Timeline, colored_tokens, load_lyrics, lyrics_to_code
from video_background import VIDEO_EXTENSIONS, VideoFrames

BASE = Path(__file__).resolve().parent
COLORS = {
    "comment": "#86a778", "string": "#e9bb96", "number": "#b5cea8",
    "keyword": "#c792ea", "literal": "#75baff", "function": "#82d9ef",
    "variable": "#e69aa5", "other": "#d4d9e3",
}


def media_path(root: Path, value: str) -> Path | None:
    return (root / value).resolve() if value.strip() else None


class Background:
    def __init__(self, path, speed):
        import pygame as pg
        from PIL import Image
        self.frames = []
        self.ends = []
        self.duration = 0
        self.speed = max(0.01, speed)
        self.cache = None
        self.video = None
        if path is None or not path.is_file():
            return
        if path.suffix.lower() in VIDEO_EXTENSIONS:
            self.video = VideoFrames(path)
            self.duration = self.video.duration
            return
        with Image.open(path) as source:
            count = getattr(source, "n_frames", 1)
            # Bound the decoded frame memory to about 120 MB, even for long GIFs.
            limit = min(960 * 540, max(1, 30_000_000 // count))
            scale = min(1, math.sqrt(limit / (source.width * source.height)))
            size = (max(1, int(source.width * scale)), max(1, int(source.height * scale)))
            for i in range(count):
                source.seek(i)
                frame = source.convert("RGBA")
                frame = frame.resize(size, Image.Resampling.LANCZOS)
                self.frames.append(pg.image.frombytes(frame.tobytes(), size, "RGBA").convert_alpha())
                self.duration += max(20, int(source.info.get("duration", 100) or 100)) / 1000
                self.ends.append(self.duration)

    def draw(self, screen, seconds, dim):
        import bisect
        import pygame as pg
        w, h = screen.get_size()
        if self.frames or self.video:
            if self.video:
                index, frame = self.video.frame_at(max(0, seconds) * self.speed)
            else:
                index = min(len(self.frames) - 1, bisect.bisect_right(self.ends, max(0, seconds) * self.speed % self.duration))
                frame = self.frames[index]
            key = index, w, h, dim
            if not self.cache or self.cache[0] != key:
                scale = max(w / frame.get_width(), h / frame.get_height())
                bg = pg.transform.smoothscale(frame, (math.ceil(frame.get_width() * scale), math.ceil(frame.get_height() * scale)))
                canvas = pg.Surface((w, h))
                canvas.blit(bg, ((w - bg.get_width()) // 2, (h - bg.get_height()) // 2))
                shade = pg.Surface((w, h), pg.SRCALPHA)
                shade.fill((8, 12, 22, int(255 * dim)))
                canvas.blit(shade, (0, 0))
                self.cache = key, canvas
            screen.blit(self.cache[1], (0, 0))
        else:
            key = "fallback", w, h
            if not self.cache or self.cache[0] != key:
                canvas = pg.Surface((w, h))
                for y in range(h):
                    mix = y / max(1, h)
                    pg.draw.line(canvas, (int(21 - 9 * mix), int(30 - 12 * mix), int(47 - 20 * mix)), (0, y), (w, y))
                self.cache = key, canvas
            screen.blit(self.cache[1], (0, 0))

    def close(self):
        if self.video:
            self.video.close()


class Music:
    def __init__(self, pg, path, volume):
        self.pg = pg
        self.ready = False
        self.started = False
        self.error = ""
        if path:
            try:
                pg.mixer.init()
                pg.mixer.music.load(str(path))
                pg.mixer.music.set_volume(max(0, min(1, volume)))
                self.ready = True
            except (pg.error, OSError) as exc:
                self.error = f"Không mở được nhạc: {exc}"

    def sync(self, seconds, paused, seek=False):
        if not self.ready:
            return
        music = self.pg.mixer.music
        if seconds < 0:
            if self.started:
                music.stop()
            self.started = False
            return
        if seek or not self.started:
            try:
                music.play(start=max(0, seconds))
                self.started = True
                self.error = ""
            except (self.pg.error, NotImplementedError):
                # Do not silently restart music at 0 when a codec cannot seek.
                music.stop()
                self.error = "Định dạng nhạc này không hỗ trợ tua. Nhấn R để phát lại từ đầu."
                self.started = True
        if paused:
            music.pause()
        else:
            music.unpause()


class Editor:
    def __init__(self, pg, config, root, timeline):
        self.pg, self.cfg, self.root, self.timeline = pg, config, root, timeline
        self.options = config.get("editor", {})
        self.font_size = max(12, min(60, int(self.options.get("font_size", 23))))
        self.reload_fonts()
        self.scroll = 0.0
        self.help = False
        self.popup_memory = None
        self.cache = {}

    def reload_fonts(self):
        pg = self.pg
        font_path = media_path(self.root, self.options.get("font", ""))
        if font_path:
            self.font = pg.font.Font(str(font_path), self.font_size)
        else:
            font_path = pg.font.match_font("Cascadia Code,Consolas,DejaVu Sans Mono,Courier New")
            self.font = pg.font.Font(font_path, self.font_size)
        self.small = pg.font.Font(font_path, 14)
        self.ui = pg.font.SysFont("Segoe UI,DejaVu Sans", 14)
        self.line_h = int(self.font_size * max(1.1, self.options.get("line_spacing", 1.65)))
        self.space = self.font.size(" ")[0]
        self.cache = {}

    def label(self, screen, text, pos, color="#a9b4c9", font=None):
        image = (font or self.ui).render(text, True, color)
        screen.blit(image, pos)
        return image.get_width()

    def draw_text(self, screen, full, count, x, y):
        if full not in self.cache:
            self.cache[full] = colored_tokens(full)
        left = count
        for word, kind in self.cache[full]:
            part = word[:max(0, left)]
            if part:
                x += self.label(screen, part, (x, y), COLORS[kind], self.font)
            left -= len(word)
            if left <= 0:
                break

    def draw(self, screen, seconds, paused, dt, message=""):
        pg = self.pg
        w, h = screen.get_size()
        index, count, last_tick = self.timeline.state(seconds)
        top, bottom, gutter = 122, h - 29, 94
        minimap = bool(self.options.get("show_minimap", True)) and w >= 950
        right = w - (100 if minimap else 20)
        visible_rows = max(1, (bottom - top) // self.line_h)
        target = max(0, index - visible_rows + 3) * self.line_h
        if dt == 0 or abs(self.scroll - target) > h:
            self.scroll = float(target)
        else:
            self.scroll += (target - self.scroll) * min(1, dt * 12)
        active_y = top + max(0, index) * self.line_h - self.scroll
        current = self.timeline.lines[index] if index >= 0 else None
        indent_size = max(1, int(self.options.get("indent_spaces", 4)))
        prefix = " " * ((current.indent * indent_size) if current else 0)
        typed = prefix + (current.text[:count] if current else "")
        cursor_width = self.font.size(typed)[0]
        horizontal = max(0, cursor_width - (right - gutter - 45))
        screen.set_clip(pg.Rect(0, top - 4, w, bottom - top))
        band = pg.Surface((right - 10, self.line_h), pg.SRCALPHA)
        band.fill((135, 170, 215, 15))
        screen.blit(band, (10, active_y - 5))
        pg.draw.line(screen, "#334052", (76, top - 4), (76, bottom))
        first = max(0, int(self.scroll / self.line_h) - 1)
        for i in range(first, index + 1):
            line = self.timeline.lines[i]
            y = top + i * self.line_h - self.scroll
            if y > bottom or y < top - self.line_h:
                continue
            number = f"{i + 1:02d}"
            self.label(screen, number, (60 - self.small.size(number)[0], y + 5), "#dce5f4" if i == index else "#718099", self.small)
            screen.set_clip(pg.Rect(82, top - 4, right - 82, bottom - top))
            for level in range(line.indent):
                gx = gutter + level * indent_size * self.space - horizontal
                pg.draw.line(screen, "#354052", (gx, y - 5), (gx, y + self.line_h - 5))
            x = gutter + line.indent * indent_size * self.space - horizontal
            self.draw_text(screen, line.text, count if i == index else len(line.text), x, y)
            screen.set_clip(pg.Rect(0, top - 4, w, bottom - top))
        # Solid while typing, blinking only once typing has stopped.
        now_ms = seconds * 1000
        is_actively_typing = index >= 0 and 0 <= now_ms - last_tick * 1000 < self.options.get("active_typing_ms", 420)
        blink_ms = max(100, int(self.options.get("cursor_blink_ms", 530)))
        idle_ms = max(0, now_ms - last_tick * 1000 - self.options.get("active_typing_ms", 420)) if math.isfinite(last_tick) else max(0, now_ms)
        cursor_visible = is_actively_typing or int(idle_ms / blink_ms) % 2 == 0
        cursor_x = gutter + cursor_width - horizontal
        if cursor_visible and seconds >= 0:
            pg.draw.rect(screen, "#e7edf8", (cursor_x, active_y + 1, 2, self.font.get_height()))
        screen.set_clip(None)
        completion = self.timeline.completion(index, count) if not paused else None
        if completion:
            self.popup_memory = (completion, seconds, index)
        elif self.popup_memory:
            old, at, row = self.popup_memory
            if row == index and 0 <= seconds - at < self.options.get("autocomplete_hold_ms", 210) / 1000:
                completion = old
            else:
                self.popup_memory = None
        if completion and self.options.get("autocomplete", True) and seconds >= 0:
            self.draw_popup(screen, completion, cursor_x, active_y, right, bottom)
        if minimap:
            self.draw_minimap(screen, index, count, w, top, bottom)
        # Editor chrome stays opaque for readability over any background.
        pg.draw.rect(screen, "#151b26", (0, 0, w, 40))
        self.label(screen, "LYRIC / CODE", (20, 11), "#d9e4f4")
        self.label(screen, "File    Edit    View    Run", (165, 11), "#8594ad")
        self.label(screen, "F1  Help", (w - 80, 11))
        pg.draw.rect(screen, "#111722", (0, 40, w, 42))
        tab_name = self.options.get("tab_name", "our_story.js")
        tab_w = min(w - 30, max(215, self.ui.size(tab_name)[0] + 65))
        pg.draw.rect(screen, "#202a39", (0, 40, tab_w, 42))
        pg.draw.line(screen, "#7dd3fc", (0, 40), (tab_w, 40), 2)
        self.label(screen, "JS", (20, 54), "#f2ce75", self.small)
        self.label(screen, tab_name, (50, 53), "#e6edf8")
        pg.draw.rect(screen, "#18202d", (0, 82, w, 28))
        self.label(screen, f"lyrics  >  {tab_name}  >  ourStory", (22, 87), "#8e9eb8")
        pg.draw.rect(screen, "#172333", (0, h - 29, w, 29))
        state = "PAUSED" if paused else "READY" if seconds < 0 else "FINISHED" if seconds > self.timeline.end + 1 else "PLAYING"
        self.label(screen, f"> {state}    {max(0, seconds):06.1f}s", (16, h - 22), "#a9d8ee", self.small)
        self.label(screen, f"Ln {max(1, index + 1)}, Col {len(typed) + 1}    UTF-8    JavaScript", (max(260, w - 370), h - 22), "#a9b9cf", self.small)
        if message:
            self.label(screen, message[:110], (100, h - 55), "#eac18a")
        if self.help:
            self.draw_help(screen)

    def draw_popup(self, screen, completion, x, y, right, bottom):
        pg = self.pg
        prefix, words = completion
        width = min(right - 100, max(240, max(self.small.size(word)[0] for word in words) + 80))
        row_h = 29
        height = len(words) * row_h + 30
        x = max(88, min(x - self.font.size(prefix)[0], right - width))
        y = y + self.font.get_height() + 6
        if y + height > bottom:
            y = max(113, y - height - self.line_h - 10)
        shadow = pg.Surface((width + 10, height + 10), pg.SRCALPHA)
        shadow.fill((0, 0, 0, 80))
        screen.blit(shadow, (x + 3, y + 3))
        pg.draw.rect(screen, "#202a39", (x, y, width, height), border_radius=4)
        pg.draw.rect(screen, "#44566f", (x, y, width, height), 1, border_radius=4)
        for i, word in enumerate(words):
            if i == 0:
                pg.draw.rect(screen, "#235b86", (x + 2, y + 2, width - 4, row_h))
            self.label(screen, "f", (x + 12, y + 6 + row_h * i), "#c7a4f1", self.small)
            self.label(screen, word, (x + 34, y + 6 + row_h * i), "#e4edf8", self.small)
        self.label(screen, "suggestion", (x + 12, y + height - 23), "#899bb4", self.small)

    def draw_minimap(self, screen, index, count, w, top, bottom):
        pg = self.pg
        pg.draw.line(screen, "#344052", (w - 91, top), (w - 91, bottom - 8))
        step = min(6, (bottom - top - 20) / max(1, len(self.timeline.lines)))
        for i in range(index + 1):
            line = self.timeline.lines[i]
            x = w - 80 + min(20, line.indent * 4)
            length = len(line.text) if i < index else count
            pg.draw.line(screen, "#91b6d2" if i == index else "#54647c", (x, top + i * step), (x + min(55, length), top + i * step), 2)

    def draw_help(self, screen):
        pg = self.pg
        w, h = screen.get_size()
        rect = pg.Rect((w - 540) // 2, (h - 310) // 2, 540, 310)
        veil = pg.Surface((w, h), pg.SRCALPHA)
        veil.fill((0, 0, 0, 160))
        screen.blit(veil, (0, 0))
        pg.draw.rect(screen, "#202a39", rect, border_radius=10)
        items = ["LYRIC CODE / SHORTCUTS", "Space        Pause / resume", "R            Restart", "Left / Right Seek -5s / +5s", "F11          Fullscreen", "Ctrl + +/-   Font size", "F5           Reload config and lyrics", "Esc          Close help / exit", "F1           Toggle this panel"]
        for i, item in enumerate(items):
            self.label(screen, item, (rect.x + 28, rect.y + 22 + i * 30), "#dce7f5" if i == 0 else "#a9bbd3", self.small)


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=BASE / "config.toml")
    parser.add_argument("--screenshot", type=Path, help="Render a frame to PNG and exit")
    parser.add_argument("--at", type=float, default=8, help="Timeline seconds for --screenshot")
    args = parser.parse_args()
    if args.screenshot:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        os.environ["SDL_AUDIODRIVER"] = "dummy"
    import pygame as pg
    config_path = args.config.resolve()
    config = tomllib.loads(config_path.read_text(encoding="utf-8-sig"))
    root = config_path.parent
    files, window, playback = (config.get(k, {}) for k in ("files", "window", "playback"))
    path = media_path(root, files.get("lyrics", "assets/lyrics.json"))
    if path is None:
        raise ValueError("Hãy điền files.lyrics trong config.toml.")
    lines = load_lyrics(path, playback.get("default_line_seconds", 3), playback.get("default_type_seconds", 1.8))
    auto_code = config.get("auto_code", {})
    if auto_code.get("enabled", False):
        lines = lyrics_to_code(lines, seed=auto_code.get("seed", "random"))
    timeline = Timeline(lines)
    pg.display.init()
    pg.font.init()
    fullscreen = window.get("fullscreen", False) and not args.screenshot
    size = max(720, int(window.get("width", 1280))), max(480, int(window.get("height", 800)))
    screen = pg.display.set_mode(size, pg.FULLSCREEN if fullscreen else pg.RESIZABLE)
    pg.display.set_caption(window.get("title", "Lyric Code"))
    editor = Editor(pg, config, root, timeline)
    background = Background(media_path(root, files.get("background", "")), playback.get("background_speed", playback.get("gif_speed", 1)))
    music = Music(pg, None if args.screenshot else media_path(root, files.get("music", "")), playback.get("music_volume", 0.8))
    for note in (music.error, "Chưa có ảnh/video nền: đang dùng nền mặc định." if not background.frames and not background.video else ""):
        if note:
            print(note)
    delay = max(0, playback.get("start_delay", 1.5))
    seconds = -delay
    paused = False
    clock = pg.time.Clock()
    last_time = time.perf_counter()
    running = True
    while running:
        now = time.perf_counter()
        dt = now - last_time
        last_time = now
        if not paused:
            seconds += dt
        seek = False
        for event in pg.event.get():
            if event.type == pg.QUIT:
                running = False
            elif event.type == pg.KEYDOWN:
                if event.key == pg.K_ESCAPE:
                    if editor.help:
                        editor.help = False
                    else:
                        running = False
                elif event.key == pg.K_SPACE:
                    paused = not paused
                elif event.key == pg.K_r:
                    seconds, seek = -delay, True
                    editor.scroll, editor.popup_memory = 0, None
                elif event.key in (pg.K_LEFT, pg.K_RIGHT):
                    seconds = max(-delay, min(timeline.end + 3, seconds + (5 if event.key == pg.K_RIGHT else -5)))
                    seek = True
                    editor.popup_memory = None
                elif event.key == pg.K_F1:
                    editor.help = not editor.help
                elif event.key == pg.K_F5:
                    background.close()
                    pg.quit()
                    return "reload"
                elif event.key == pg.K_F11:
                    fullscreen = not fullscreen
                    screen = pg.display.set_mode((0, 0) if fullscreen else size, pg.FULLSCREEN if fullscreen else pg.RESIZABLE)
                elif event.mod & pg.KMOD_CTRL and event.key in (pg.K_EQUALS, pg.K_PLUS, pg.K_MINUS, pg.K_KP_PLUS, pg.K_KP_MINUS):
                    editor.font_size = max(12, min(60, editor.font_size + (-1 if event.key in (pg.K_MINUS, pg.K_KP_MINUS) else 1)))
                    editor.reload_fonts()
            elif event.type == pg.VIDEORESIZE and not fullscreen:
                size = max(720, event.w), max(480, event.h)
                screen = pg.display.set_mode(size, pg.RESIZABLE)
        if args.screenshot:
            seconds = args.at
        music.sync(seconds, paused, seek)
        background.draw(screen, seconds, max(0, min(1, editor.options.get("background_dim", 0.52))))
        editor.draw(screen, seconds, paused, 0 if args.screenshot else dt, music.error)
        pg.display.flip()
        if args.screenshot:
            args.screenshot.parent.mkdir(parents=True, exist_ok=True)
            pg.image.save(screen, str(args.screenshot))
            running = False
        clock.tick(max(15, min(144, int(window.get("fps", 60)))))
    background.close()
    pg.quit()
    return 0


if __name__ == "__main__":
    try:
        result = run()
        while result == "reload":
            result = run()
        sys.exit(result)
    except (ValueError, OSError, KeyError) as error:
        print(f"Lỗi: {error}", file=sys.stderr)
        sys.exit(1)
