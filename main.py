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
from display_settings import render_frame
from code_palettes import get_palette

BASE = Path(__file__).resolve().parent
COLORS = get_palette("classic")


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

    def draw(self, screen, seconds, dim, fit="contain"):
        import bisect
        import pygame as pg
        w, h = screen.get_size()
        if fit not in ("contain", "cover", "stretch"):
            raise ValueError("background_fit phải là contain, cover hoặc stretch.")
        if self.frames or self.video:
            if self.video:
                index, frame = self.video.frame_at(max(0, seconds) * self.speed)
            else:
                index = min(len(self.frames) - 1, bisect.bisect_right(self.ends, max(0, seconds) * self.speed % self.duration))
                frame = self.frames[index]
            key = index, w, h, dim, fit
            if not self.cache or self.cache[0] != key:
                if fit == "stretch":
                    target_size = (w, h)
                else:
                    ratios = w / frame.get_width(), h / frame.get_height()
                    scale = min(ratios) if fit == "contain" else max(ratios)
                    rounding = math.floor if fit == "contain" else math.ceil
                    target_size = (max(1, rounding(frame.get_width() * scale)),
                                   max(1, rounding(frame.get_height() * scale)))
                bg = pg.transform.smoothscale(frame, target_size)
                canvas = pg.Surface((w, h))
                canvas.fill((8, 12, 22))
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
        self.popup_memory = None
        self.cache = {}
        self.label_cache = {}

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
        self.label_cache = {}

    def label(self, screen, text, pos, color="#a9b4c9", font=None):
        font = font or self.ui
        key = id(font), text, color
        if key not in self.label_cache:
            if len(self.label_cache) >= 2048:
                self.label_cache.clear()
            self.label_cache[key] = font.render(text, True, color)
        image = self.label_cache[key]
        screen.blit(image, pos)
        return image.get_width()

    def draw_text(self, screen, full, count, x, y):
        if full not in self.cache:
            self.cache[full] = colored_tokens(full)
        left = count
        for word, kind in self.cache[full]:
            part = word[:max(0, left)]
            if part:
                x += self.label(screen, part, (x, y), self.colors[kind], self.font)
            left -= len(word)
            if left <= 0:
                break

    def draw(self, screen, seconds, paused, dt):
        settings = self.cfg.get("display", {})
        self.colors = get_palette(settings.get("palette", "classic"))
        x, y = settings.get("code_x", 0), settings.get("code_y", 0)
        sx, sy = settings.get("code_scale_x", 1), settings.get("code_scale_y", 1)
        if (x, y, sx, sy) == (0, 0, 1, 1):
            return self.draw_code(screen, seconds, paused, dt)
        pg = self.pg
        w, h = screen.get_size()
        if not hasattr(self, "code_layer") or self.code_layer.get_size() != (w, h):
            self.code_layer = pg.Surface((w, h), pg.SRCALPHA)
        self.code_layer.fill((0, 0, 0, 0))
        self.draw_code(self.code_layer, seconds, paused, dt)
        scaled = pg.transform.smoothscale(self.code_layer,
                    (max(1, round(w * sx)), max(1, round(h * sy))))
        screen.blit(scaled, (round(w * x), round(h * y)))

    def code_layout(self, w, h):
        # Reserve the final block height from the start, so each newly typed
        # phrase does not move all preceding lines. Long songs scroll within
        # the same centered viewport, with room for the full final row.
        margin = 28
        offset = max(0, min(0.2, float(self.options.get("vertical_offset", 0.05)))) * h
        glyph_h = self.font.get_height()
        capacity = max(1, int((h - 2 * margin - 2 * offset - glyph_h) // self.line_h) + 1)
        block_rows = min(len(self.timeline.lines), capacity)
        block_h = (block_rows - 1) * self.line_h + glyph_h
        top = max(margin, round((h - block_h) / 2 - offset))
        bottom = top + block_h + 4
        gutter = 82
        right = w - 28
        return top, bottom, block_rows, gutter, right

    def code_bounds(self, w, h):
        top, bottom, rows, gutter, right = self.code_layout(w, h)
        indent_size = max(1, int(self.options.get("indent_spaces", 4)))
        width = max((self.font.size(line.text)[0] + line.indent * indent_size * self.space
                     for line in self.timeline.lines), default=120)
        return self.pg.Rect(28, top - 4, max(140, min(w - 56, gutter - 28 + width + 12)), bottom - top + 4)

    def draw_code(self, screen, seconds, paused, dt):
        pg = self.pg
        w, h = screen.get_size()
        index, count, last_tick = self.timeline.state(seconds)
        top, bottom, block_rows, gutter, right = self.code_layout(w, h)
        target = max(0, index - block_rows + 1) * self.line_h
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
        first = max(0, int(self.scroll / self.line_h) - 1)
        for i in range(first, index + 1):
            line = self.timeline.lines[i]
            y = top + i * self.line_h - self.scroll
            if y > bottom or y < top - self.line_h:
                continue
            number = f"{i + 1:02d}"
            self.label(screen, number, (60 - self.small.size(number)[0], y + 5), self.colors["active_line"] if i == index else self.colors["line"], self.small)
            screen.set_clip(pg.Rect(gutter, top - 4, right - gutter, bottom - top))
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
        cursor_x = self.smooth_cursor_x(cursor_x, index, count, seconds, paused or dt == 0)
        if cursor_visible and seconds >= 0:
            pg.draw.rect(screen, self.colors["cursor"], (round(cursor_x), active_y + 1, 2, self.font.get_height()))
        screen.set_clip(None)
        completion = self.timeline.completion(index, count) if not paused and self.options.get("autocomplete", False) else None
        if completion:
            self.popup_memory = (completion, seconds, index)
        elif self.popup_memory:
            old, at, row = self.popup_memory
            if row == index and 0 <= seconds - at < self.options.get("autocomplete_hold_ms", 210) / 1000:
                completion = old
            else:
                self.popup_memory = None
        if completion and self.options.get("autocomplete", False) and seconds >= 0:
            self.draw_popup(screen, completion, cursor_x, active_y, right, bottom)

    def smooth_cursor_x(self, target, index, count, seconds, exact=False):
        """Ease each character step without changing the lyric clock."""
        if exact or index < 0 or count <= 0:
            return target
        events = self.timeline.events[index]
        at = events[count - 1]
        # Instant decorative characters and a new line must not leave a trail.
        previous_at = events[count - 2] if count > 1 else self.timeline.starts[index]
        if at <= previous_at:
            return target
        next_gap = events[count] - at if count < len(events) else .065
        span = min(.065, max(0, next_gap))
        if span <= 0:
            return target
        progress = max(0, min(1, (seconds - at) / span))
        progress = progress * progress * (3 - 2 * progress)
        text = self.timeline.lines[index].text
        step = self.font.size(text[:count])[0] - self.font.size(text[:count - 1])[0]
        return target - step * (1 - progress)

    def draw_popup(self, screen, completion, x, y, right, bottom):
        pg = self.pg
        prefix, words = completion
        width = min(right - 100, max(240, max(self.small.size(word)[0] for word in words) + 80))
        row_h = 29
        height = len(words) * row_h + 30
        x = max(88, min(x - self.font.size(prefix)[0], right - width))
        y = y + self.font.get_height() + 6
        if y + height > bottom:
            y = max(32, y - height - self.line_h - 10)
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

def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=BASE / "config.toml")
    parser.add_argument("--screenshot", type=Path, help="Render a frame to PNG and exit")
    parser.add_argument("--at", type=float, default=8, help="Timeline seconds for --screenshot")
    parser.add_argument("--player", action="store_true", help="Open the standalone presentation without timing tabs")
    args = parser.parse_args()
    if not args.screenshot and not args.player:
        from studio import launch
        return launch(args.config)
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
        lines = lyrics_to_code(lines, seed=auto_code.get("seed", "random"),
                               random_indent=auto_code.get("random_indent", True))
    timeline = Timeline(lines)
    pg.display.init()
    pg.font.init()
    fullscreen = window.get("fullscreen", False) and not args.screenshot
    size = max(720, int(window.get("width", 1280))), max(480, int(window.get("height", 800)))
    window_flags = pg.NOFRAME if window.get("borderless", False) else pg.RESIZABLE
    # GIF decoding/font/audio loading can take seconds. Keep the native window
    # hidden until it has a fully painted frame instead of exposing its blank
    # client area (which Windows may paint white while the main thread loads).
    startup_flags = (pg.FULLSCREEN if fullscreen else window_flags) | pg.HIDDEN
    screen = pg.display.set_mode((0, 0) if fullscreen else size, startup_flags)
    pg.display.set_caption(window.get("title", "Lyric Code"))
    editor = Editor(pg, config, root, timeline)
    background = Background(media_path(root, files.get("background", "")), playback.get("background_speed", playback.get("gif_speed", 1)))
    music = Music(pg, None if args.screenshot else media_path(root, files.get("music", "")), playback.get("music_volume", 0.8))
    last_music_error = music.error
    for note in (music.error, "Chưa có ảnh/video nền: đang dùng nền mặc định." if not background.frames and not background.video else ""):
        if note:
            print(note)
    delay = max(0, playback.get("start_delay", 1.5))
    seconds = -delay
    paused = False

    def paint_startup():
        nonlocal screen
        screen = pg.display.get_surface()
        render_frame(screen, editor, background, seconds, paused, 0)
        pg.display.flip()

    paint_startup()
    if not args.screenshot:
        native_window = pg.Window.from_display_module()
        if window.get("maximized", True) and not fullscreen and not window.get("borderless", False):
            # On Windows maximize() also reveals a hidden SDL window, so do it
            # only after the first frame is ready. Repaint the resized surface
            # immediately, before starting the lyric/music clock.
            native_window.maximize()
            pg.event.pump()
            paint_startup()
        native_window.show()
        pg.event.pump()
        paint_startup()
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
                elif event.key == pg.K_F5:
                    background.close()
                    pg.quit()
                    return "reload"
                elif event.key == pg.K_F11:
                    fullscreen = not fullscreen
                    screen = pg.display.set_mode((0, 0) if fullscreen else size, pg.FULLSCREEN if fullscreen else window_flags)
                elif event.mod & pg.KMOD_CTRL and event.key in (pg.K_EQUALS, pg.K_PLUS, pg.K_MINUS, pg.K_KP_PLUS, pg.K_KP_MINUS):
                    editor.font_size = max(12, min(60, editor.font_size + (-1 if event.key in (pg.K_MINUS, pg.K_KP_MINUS) else 1)))
                    editor.reload_fonts()
            elif event.type == pg.VIDEORESIZE and not fullscreen:
                size = max(720, event.w), max(480, event.h)
                # SDL already resized the display surface. Recreating the window
                # here would discard the native maximized state.
                screen = pg.display.get_surface()
        if args.screenshot:
            seconds = args.at
        music.sync(seconds, paused, seek)
        render_frame(screen, editor, background, seconds, paused, 0 if args.screenshot else dt)
        if music.error and music.error != last_music_error:
            print(music.error, file=sys.stderr)
        last_music_error = music.error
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
