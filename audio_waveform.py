"""Background waveform decoding; the Qt media player handles listening."""
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QRunnable, Signal


class WaveformSignals(QObject):
    ready = Signal(str, object, float)
    failed = Signal(str, str)


class WaveformJob(QRunnable):
    def __init__(self, path: Path):
        super().__init__()
        self.path = path
        self.signals = WaveformSignals()

    def run(self):
        try:
            import miniaudio
            sound = miniaudio.decode_file(str(self.path), nchannels=1, sample_rate=8000,
                                         output_format=miniaudio.SampleFormat.SIGNED16)
            samples = np.asarray(sound.samples, dtype=np.float32) / 32768.0
            bins = min(4000, len(samples))
            peaks = [float(np.max(np.abs(part))) for part in np.array_split(samples, bins)] if bins else []
            self.signals.ready.emit(str(self.path), peaks, len(samples) / 8000.0)
        except Exception as error:
            self.signals.failed.emit(str(self.path), str(error))
