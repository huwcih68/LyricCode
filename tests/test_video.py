import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import cv2
import numpy as np
import pygame as pg

from main import Background


class VideoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init()
        cls.screen = pg.display.set_mode((320, 240))
        cls.temp = tempfile.TemporaryDirectory()
        cls.path = Path(cls.temp.name) / "short.mp4"
        writer = cv2.VideoWriter(str(cls.path), cv2.VideoWriter_fourcc(*"mp4v"), 10, (64, 48))
        if not writer.isOpened():
            raise RuntimeError("Cannot create test MP4")
        for i in range(10):
            # First half red, second half blue (OpenCV uses BGR).
            frame = np.zeros((48, 64, 3), dtype=np.uint8)
            frame[:] = (0, 0, 255) if i < 5 else (255, 0, 0)
            writer.write(frame)
        writer.release()

    @classmethod
    def tearDownClass(cls):
        pg.quit()
        cls.temp.cleanup()

    def test_loop_pause_seek_and_restart(self):
        bg = Background(self.path, 1)
        try:
            def color(at):
                bg.draw(self.screen, at, 0)
                return self.screen.get_at((160, 120))[:3]

            self.assertGreater(color(0.2)[0], 240)
            self.assertGreater(color(0.7)[2], 240)
            cached = bg.video.surface
            self.assertGreater(color(0.7)[2], 240)
            self.assertIs(bg.video.surface, cached)  # Paused: no extra decode.
            self.assertGreater(color(1.2)[0], 240)   # Loop past duration.
            self.assertGreater(color(60.7)[2], 240)  # Seek many loops forward.
            self.assertGreater(color(0)[0], 240)     # Restart/backward seek.
            self.assertLessEqual(len(bg.frames), 1) # No preload of whole video.
        finally:
            bg.close()
        self.assertFalse(bg.video.capture.isOpened())

    def test_video_speed(self):
        bg = Background(self.path, 2)
        try:
            bg.draw(self.screen, 0.35, 0)
            self.assertGreater(self.screen.get_at((160, 120))[2], 240)
        finally:
            bg.close()

    def test_rejects_invalid_video(self):
        invalid = Path(self.temp.name) / "broken.mp4"
        invalid.write_bytes(b"invalid")
        with self.assertRaises(ValueError):
            Background(invalid, 1)


if __name__ == "__main__":
    unittest.main()
