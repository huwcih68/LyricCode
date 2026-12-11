"""Decode a looping video on demand; audio is handled separately by Music."""
from __future__ import annotations

import math


VIDEO_EXTENSIONS = {".mp4", ".webm", ".mkv", ".mov", ".avi", ".m4v"}


class VideoFrames:
    def __init__(self, path):
        import cv2

        self.cv2 = cv2
        self.capture = cv2.VideoCapture(str(path))
        self.index = -1
        self.surface = None
        try:
            if not self.capture.isOpened():
                raise ValueError(f"Không mở được video: {path.name}. Kiểm tra file và codec.")
            self.fps = self.capture.get(cv2.CAP_PROP_FPS)
            count = self.capture.get(cv2.CAP_PROP_FRAME_COUNT)
            if not math.isfinite(self.fps) or self.fps <= 0 or not math.isfinite(count) or count < 1:
                raise ValueError(f"Không đọc được thời lượng/FPS video: {path.name}")
            self.count = int(count)
            self.duration = self.count / self.fps
            self.frame_at(0)
        except Exception:
            self.close()
            raise

    def frame_at(self, seconds):
        import pygame as pg

        cv2, cap = self.cv2, self.capture
        # The same timeline drives lyrics, GIF and video, including pause/seek.
        target = min(self.count - 1, int((max(0, seconds) % self.duration) * self.fps))
        if target == self.index:
            return target, self.surface
        if target < self.index or target - self.index > 12:
            cap.set(cv2.CAP_PROP_POS_FRAMES, target)
        else:
            # Decode forward without seeking to a keyframe on every screen refresh.
            for _ in range(target - self.index - 1):
                if not cap.grab():
                    raise ValueError("Không giải mã được khung hình video.")
        ok, frame = cap.read()
        if not ok:
            raise ValueError(f"Không đọc được khung hình video {target}.")
        height, width = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        self.surface = pg.image.frombytes(rgb.tobytes(), (width, height), "RGB").convert()
        self.index = target
        return target, self.surface

    def close(self):
        self.capture.release()
        self.surface = None
