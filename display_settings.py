"""Shared presentation geometry and display-only configuration persistence."""
import json
import re

from timing_project import atomic_text


DEFAULTS = {"aspect_ratio": "auto", "code_x": 0.0, "code_y": 0.0,
            "code_scale_x": 1.0, "code_scale_y": 1.0, "palette": "classic"}


def stage_rect(width, height, aspect="auto"):
    """Fit the requested canvas into the window without distorting it."""
    if aspect == "auto":
        return 0, 0, width, height
    a, b = map(float, aspect.split(":"))
    ratio = a / b
    w, h = min(width, round(height * ratio)), min(height, round(width / ratio))
    w, h = max(1, w), max(1, h)
    return (width - w) // 2, (height - h) // 2, w, h


def render_frame(screen, editor, background, seconds, paused, dt):
    """Use the same canvas in Studio, the player and exported screenshots."""
    rect = stage_rect(*screen.get_size(), editor.cfg.get("display", {}).get("aspect_ratio", "auto"))
    screen.fill((8, 12, 22))
    import pygame as pg
    # A fixed logical width keeps placement and text size identical between
    # the smaller settings preview and a maximized presentation.
    width = max(720, int(editor.cfg.get("window", {}).get("width", 1280)))
    size = width, max(1, round(width * rect[3] / rect[2]))
    if not hasattr(editor, "stage_surface") or editor.stage_surface.get_size() != size:
        editor.stage_surface = pg.Surface(size)
    stage = editor.stage_surface
    opts = editor.options
    background.draw(stage, seconds, max(0, min(1, editor.cfg.get("display", {}).get("background_dim", opts.get("background_dim", .52)))),
                    editor.cfg.get("display", {}).get("background_fit", opts.get("background_fit", "contain")))
    editor.draw(stage, seconds, paused, dt)
    screen.blit(pg.transform.smoothscale(stage, rect[2:]), rect[:2])
    return rect


def save_display_config(path, values):
    content = path.read_text(encoding="utf-8-sig")
    section = re.search(r"(?m)^\[display\][^\n]*\n", content)
    if not section:
        content = content.rstrip() + "\n\n[display]\n"
        section = re.search(r"(?m)^\[display\][^\n]*\n", content)
    following = re.search(r"(?m)^\[", content[section.end():])
    end = section.end() + following.start() if following else len(content)
    body = content[section.end():end]
    for key, value in values.items():
        entry = f"{key} = {json.dumps(value, ensure_ascii=False)}"
        pattern = rf"(?m)^{re.escape(key)}\s*=[^\n]*"
        if re.search(pattern, body):
            body = re.sub(pattern, lambda _: entry, body)
        else:
            body = body.rstrip() + "\n" + entry + "\n"
    atomic_text(path, content[:section.end()] + body + "\n" + content[end:])
