"""Presentation window with timing and display settings available by shortcut."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import sys
import time
import tomllib

from PySide6.QtCore import Qt, QTimer, QUrl, QThreadPool, Signal, QRectF, QPointF, QObject, QRunnable
from PySide6.QtGui import QColor, QPainter, QPen, QImage, QKeySequence, QShortcut
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QTabWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFileDialog, QTableWidget, QTableWidgetItem,
    QDoubleSpinBox, QCheckBox, QSlider, QScrollArea, QSplitter, QMessageBox,
    QHeaderView, QAbstractItemView, QComboBox, QFormLayout,
)

from lyric_engine import Timeline, lyrics_to_code
from timing_project import TimingProject, update_file_config
from audio_waveform import WaveformJob
from display_settings import DEFAULTS, stage_rect, render_frame, save_display_config
from code_palettes import PALETTES, get_palette


STYLE = """
QWidget { background: #101722; color: #dce6f4; font: 10pt 'Segoe UI'; }
QTabWidget::pane { border: 0; }
QTabBar::tab { background: #172231; padding: 13px 30px; margin-right: 3px; }
QTabBar::tab:selected { background: #263b53; color: #8ed9f7; }
QPushButton { background: #25374c; border: 1px solid #3a506b; border-radius: 5px; padding: 7px 13px; }
QPushButton:hover { background: #334e6b; }
QPushButton:disabled { color: #637086; }
QPushButton#save { background: #216b80; font-weight: bold; }
QDoubleSpinBox { background: #1b293a; padding: 5px; border: 1px solid #3b526d; }
QTableWidget { background: #141e2b; gridline-color: #2a3c51; selection-background-color: #264b69; }
QHeaderView::section { background: #213044; padding: 8px; border: 0; }
QSlider::groove:horizontal { height: 6px; background: #2c4058; }
QSlider::handle:horizontal { background: #79d3ed; width: 13px; margin: -5px 0; border-radius: 5px; }
QLabel#status { color: #98bfd5; padding: 5px; }
"""


def clock_text(seconds):
    return f"{int(seconds // 60):02d}:{seconds % 60:06.3f}"


class ResourceSignals(QObject):
    ready = Signal(object)
    failed = Signal(str)


class ResourceJob(QRunnable):
    def __init__(self, path, speed):
        super().__init__()
        self.path, self.speed = path, speed
        self.signals = ResourceSignals()

    def run(self):
        try:
            from main import Background
            self.signals.ready.emit(Background(self.path, self.speed))
        except Exception as error:
            self.signals.failed.emit(str(error))


class Preview(QWidget):
    def __init__(self, owner, editable=False):
        super().__init__()
        self.owner = owner
        self.editable = editable
        self.drag = None
        self.last_paint = time.perf_counter()
        self.setMouseTracking(editable)
        self.editor = self.background = self.surface = None
        self.setMinimumSize(480, 270)
        self.setAutoFillBackground(False)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#080c16"))
        if self.editor is None or self.background is None:
            painter.setPen(QColor("#a2b8ce"))
            painter.drawText(self.rect(), Qt.AlignCenter, "Đang chuẩn bị nền…")
            return
        import pygame as pg
        try:
            size = max(1, self.width()), max(1, self.height())
            if self.surface is None or self.surface.get_size() != size:
                self.surface = pg.Surface(size)
            now = time.perf_counter()
            dt = min(.1, now - self.last_paint)
            self.last_paint = now
            render_frame(self.surface, self.editor, self.background, self.owner.seconds,
                         not self.owner.playing, dt)
            data = pg.image.tobytes(self.surface, "RGB")
            frame = QImage(data, *size, size[0] * 3, QImage.Format_RGB888)
            painter.drawImage(0, 0, frame)
            if self.editable:
                rect = self.code_rect()
                painter.setPen(QPen(QColor("#79d3ed"), 2, Qt.DashLine))
                painter.drawRect(rect.adjusted(2, 2, -2, -2))
                for handle in self.resize_handles().values():
                    painter.fillRect(handle, QColor("#79d3ed"))
        except Exception as error:
            self.owner.pause()
            painter.setPen(QColor("#ffbc99"))
            painter.drawText(self.rect(), Qt.AlignCenter | Qt.TextWordWrap, str(error))

    def stage(self):
        return QRectF(*stage_rect(self.width(), self.height(), self.owner.display_options["aspect_ratio"]))

    def base_code_rect(self):
        stage = self.stage()
        width = max(720, int(self.owner.config.get("window", {}).get("width", 1280)))
        height = max(1, round(width * stage.height() / stage.width()))
        if self.editor:
            rect = self.editor.code_bounds(width, height)
            return QRectF(rect.x / width, rect.y / height,
                          rect.width / width, rect.height / height)
        return QRectF(.05, .25, .9, .5)

    def code_rect(self):
        stage, opts, base = self.stage(), self.owner.display_options, self.base_code_rect()
        return QRectF(stage.x() + (opts["code_x"] + base.x() * opts["code_scale_x"]) * stage.width(),
                      stage.y() + (opts["code_y"] + base.y() * opts["code_scale_y"]) * stage.height(),
                      opts["code_scale_x"] * base.width() * stage.width(),
                      opts["code_scale_y"] * base.height() * stage.height())

    def resize_handles(self):
        rect = self.code_rect()
        return {name: QRectF(point.x() - 8, point.y() - 8, 16, 16)
                for name, point in (("tl", rect.topLeft()), ("tr", rect.topRight()),
                                    ("bl", rect.bottomLeft()), ("br", rect.bottomRight()))}

    def resize_handle(self):
        return self.resize_handles()["br"]

    def corner_at(self, position):
        for name, handle in self.resize_handles().items():
            if handle.adjusted(-5, -5, 5, 5).contains(position):
                return name
        return None

    def mousePressEvent(self, event):
        if not self.editable or event.button() != Qt.LeftButton:
            return
        corner = self.corner_at(event.position())
        if corner:
            mode = corner
        elif self.code_rect().contains(event.position()):
            mode = "move"
        else:
            return
        self.drag = mode, event.position(), dict(self.owner.display_options)
        self.setCursor(Qt.ClosedHandCursor if mode == "move" else
                       Qt.SizeFDiagCursor if mode in ("tl", "br") else Qt.SizeBDiagCursor)

    def mouseMoveEvent(self, event):
        if not self.editable:
            return
        if not self.drag:
            corner = self.corner_at(event.position())
            self.setCursor(Qt.SizeFDiagCursor if corner in ("tl", "br") else
                           Qt.SizeBDiagCursor if corner else
                           Qt.OpenHandCursor if self.code_rect().contains(event.position()) else Qt.ArrowCursor)
            return
        mode, start, baseline = self.drag
        delta, stage = event.position() - start, self.stage()
        dx, dy = delta.x() / stage.width(), delta.y() / stage.height()
        if mode == "move":
            values = {"code_x": baseline["code_x"] + dx, "code_y": baseline["code_y"] + dy}
        else:
            base = self.base_code_rect()
            sx = max(.2, min(3, baseline["code_scale_x"] + dx / base.width() * (-1 if mode[1] == "l" else 1)))
            sy = max(.2, min(3, baseline["code_scale_y"] + dy / base.height() * (-1 if mode[0] == "t" else 1)))
            # Keep the opposite corner fixed, just like resizing a window.
            anchor_x = base.right() if mode[1] == "l" else base.left()
            anchor_y = base.bottom() if mode[0] == "t" else base.top()
            values = {"code_scale_x": sx, "code_scale_y": sy,
                      "code_x": baseline["code_x"] + (baseline["code_scale_x"] - sx) * anchor_x,
                      "code_y": baseline["code_y"] + (baseline["code_scale_y"] - sy) * anchor_y}
        self.owner.change_display(values)

    def mouseReleaseEvent(self, event):
        self.drag = None

    def wheelEvent(self, event):
        if not self.editable:
            return super().wheelEvent(event)
        factor = 1.1 ** (event.angleDelta().y() / 120)
        opts = self.owner.display_options
        # Zoom around the center of the code frame.
        sx = max(.2, min(3, opts["code_scale_x"] * factor))
        sy = max(.2, min(3, opts["code_scale_y"] * factor))
        self.owner.change_display({"code_scale_x": sx, "code_scale_y": sy,
            "code_x": opts["code_x"] + (opts["code_scale_x"] - sx) / 2,
            "code_y": opts["code_y"] + (opts["code_scale_y"] - sy) / 2})
        event.accept()


class TimingCanvas(QWidget):
    selected = Signal(int)
    seek = Signal(float)
    changed = Signal()

    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.pps = 45
        self.selection = 0
        self.position = 0
        self.peaks = []
        self.audio_duration = 0
        self.drag = None
        self.setMouseTracking(True)
        self.refresh()

    @property
    def duration(self):
        return max(10, self.audio_duration, self.owner.project.end + 2)

    def refresh(self):
        self.setFixedSize(max(800, int(self.duration * self.pps) + 40), 290)
        self.update()

    def lane(self, i):
        # Two staggered lanes expose both handles even for back-to-back phrases.
        line = self.owner.project.lines[i]
        return QRectF(line.at * self.pps, 124 + (i % 2) * 65,
                      max(5, line.duration * self.pps), 50)

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(event.rect(), QColor("#0c1420"))
        clip = event.rect()
        step = 1 if self.pps >= 60 else 5 if self.pps >= 18 else 10
        for second in range(max(0, int(clip.left() / self.pps) // step * step), int(clip.right() / self.pps) + step, step):
            x = second * self.pps
            p.setPen(QColor("#24374c"))
            p.drawLine(QPointF(x, 25), QPointF(x, 270))
            p.setPen(QColor("#91abc1"))
            p.drawText(QPointF(x + 4, 19), clock_text(second)[:-4])
        p.setPen(QColor("#5596ac"))
        if self.peaks and self.audio_duration:
            for i, peak in enumerate(self.peaks):
                x = i / len(self.peaks) * self.audio_duration * self.pps
                if clip.left() - 1 <= x <= clip.right() + 1:
                    p.drawLine(QPointF(x, 75 - peak * 35), QPointF(x, 75 + peak * 35))
        else:
            p.drawText(20, 78, "Import MP3 để nghe và xem sóng âm")
        for i, line in enumerate(self.owner.project.lines):
            rect = self.lane(i)
            if not rect.intersects(QRectF(clip)):
                continue
            p.setPen(QPen(QColor("#a3e8ff" if i == self.selection else "#3d728d"), 2 if i == self.selection else 1))
            p.setBrush(QColor("#2b637c" if i == self.selection else "#19394f"))
            p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 5, 5)
            p.save()
            p.setClipRect(rect.adjusted(8, 3, -8, -3))
            p.setPen(QColor("#ecf6ff"))
            p.drawText(rect.adjusted(10, 5, -8, -5), Qt.AlignVCenter, f"{i+1:02d}  {line.text}")
            p.restore()
            p.setPen(QPen(QColor("#89cce4"), 2))
            for x in (rect.left() + 5, rect.right() - 5):
                p.drawLine(QPointF(x, rect.top() + 16), QPointF(x, rect.bottom() - 16))
        x = self.position * self.pps
        p.setPen(QPen(QColor("#ffc07f"), 2))
        p.drawLine(QPointF(x, 0), QPointF(x, 268))
        p.setPen(QColor("#7894ac"))
        p.drawText(12, 283, "Kéo mép: chỉnh đầu/cuối  •  Kéo giữa: di chuyển câu  •  Bấm sóng âm: tua nhạc")

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        pos = event.position()
        for i in reversed(range(len(self.owner.project.lines))):
            rect = self.lane(i)
            if rect.contains(pos):
                self.selected.emit(i)
                self.owner.pause()
                mode = "start" if pos.x() - rect.left() < 9 else "end" if rect.right() - pos.x() < 9 else "move"
                self.drag = (i, mode, pos.x(), list(self.owner.project.lines))
                return
        self.seek.emit(max(0, min(self.duration, pos.x() / self.pps)))

    def mouseMoveEvent(self, event):
        pos = event.position()
        if not self.drag:
            cursor = Qt.ArrowCursor
            for i in range(len(self.owner.project.lines)):
                rect = self.lane(i)
                if rect.contains(pos):
                    cursor = Qt.SizeHorCursor if min(pos.x()-rect.left(), rect.right()-pos.x()) < 9 else Qt.OpenHandCursor
                    break
            self.setCursor(cursor)
            return
        i, mode, x, baseline = self.drag
        old = baseline[i]
        delta = round((pos.x() - x) / self.pps, 2)
        at, duration = old.at, old.duration
        if mode == "end":
            duration = max(.05, old.duration + delta)
        elif mode == "start":
            at = max(0, min(old.at + old.duration - .05, old.at + delta))
            duration = old.duration + old.at - at
        else:
            at = max(0, old.at + delta)
        try:
            self.owner.project.edit(i, at, duration, self.owner.ripple.isChecked(), baseline, record=False)
            self.owner.refresh_table()
            self.owner.refresh_preview()
            self.changed.emit()
            self.refresh()
        except ValueError as error:
            self.owner.status.setText(str(error))

    def mouseReleaseEvent(self, event):
        if self.drag:
            baseline = self.drag[3]
            if baseline != self.owner.project.lines:
                self.owner.project.checkpoint(baseline)
            self.drag = None
            self.owner.after_edit()


class Studio(QMainWindow):
    def __init__(self, config_path):
        super().__init__()
        self.config_path = Path(config_path).resolve()
        self.config = tomllib.loads(self.config_path.read_text(encoding="utf-8-sig"))
        self.display_options = {**DEFAULTS, **self.config.get("display", {})}
        self.config["display"] = self.display_options
        self.saved_display = dict(self.display_options)
        self.presentation = True
        self.root = self.config_path.parent
        files, playback = self.config.get("files", {}), self.config.get("playback", {})
        self.project = TimingProject.open(self.root / files.get("lyrics", "assets/lyrics.txt"),
                                          playback.get("default_line_seconds", 3), playback.get("default_type_seconds", 1.8))
        self.music_path = (self.root / files["music"]).resolve() if files.get("music") else None
        self.persisted_music = self.music_path
        self.playing = False
        self.seconds = 0.0
        self.last_tick = time.perf_counter()
        self.ready = False
        self.closing = False
        self.jobs = []
        self.audio = QAudioOutput(self)
        self.audio.setVolume(playback.get("music_volume", .8))
        self.player = QMediaPlayer(self)
        self.player.setAudioOutput(self.audio)
        self.player.durationChanged.connect(self.audio_duration_changed)
        self.player.positionChanged.connect(self.audio_position_changed)
        self.player.errorOccurred.connect(lambda *args: self.status.setText("Không phát được nhạc: " + self.player.errorString()))
        self.player.mediaStatusChanged.connect(self.media_status_changed)
        self.setWindowTitle("Lyric Code")
        self.resize(1280, 850)
        self.setMinimumSize(900, 650)
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        main = QWidget()
        main_layout = QVBoxLayout(main)
        main_layout.setContentsMargins(0, 0, 0, 0)
        self.preview = Preview(self)
        main_layout.addWidget(self.preview)
        self.tabs.addTab(main, "Trình diễn")
        settings = QWidget()
        layout = QVBoxLayout(settings)
        toolbar = QHBoxLayout()
        for title, callback in (("Import MP3", self.import_audio), ("Import lyric", self.import_lyrics),
                                ("Hoàn tác", self.undo), ("Làm lại", self.redo), ("Thời gian mặc định", self.defaults)):
            button = QPushButton(title)
            button.clicked.connect(callback)
            toolbar.addWidget(button)
        toolbar.addStretch()
        self.save_button = QPushButton("Lưu JSON && áp dụng")
        self.save_button.setObjectName("save")
        self.save_button.clicked.connect(self.save)
        toolbar.addWidget(self.save_button)
        layout.addLayout(toolbar)
        self.audio_label = QLabel("Chưa chọn MP3")
        layout.addWidget(self.audio_label)
        self.canvas = TimingCanvas(self)
        self.canvas.selected.connect(self.select_row)
        self.canvas.seek.connect(self.seek)
        scroll = QScrollArea()
        scroll.setWidget(self.canvas)
        scroll.setWidgetResizable(False)
        scroll.setMinimumHeight(315)
        self.timeline_scroll = scroll
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Câu lyric", "Bắt đầu lời (s)", "Duration lyric (s)", "Kết thúc lời (s)"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for col in (1, 2, 3):
            self.table.setColumnWidth(col, 160)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self.table_selection)
        splitter = QSplitter(Qt.Vertical)
        splitter.addWidget(scroll)
        splitter.addWidget(self.table)
        splitter.setSizes([315, 350])
        layout.addWidget(splitter, 1)
        row = QHBoxLayout()
        self.ripple = QCheckBox("Dịch các câu sau khi đổi thời gian")
        self.ripple.setChecked(True)
        row.addWidget(self.ripple)
        cue = QPushButton("Đặt đầu câu tại con trỏ")
        cue.clicked.connect(self.cue_selected)
        row.addWidget(cue)
        listen = QPushButton("Nghe từ câu đang chọn")
        listen.clicked.connect(self.listen_selected)
        row.addWidget(listen)
        row.addStretch()
        row.addWidget(QLabel("Zoom timeline"))
        zoom = QSlider(Qt.Horizontal)
        zoom.setRange(10, 180)
        zoom.setValue(45)
        zoom.setMaximumWidth(170)
        zoom.valueChanged.connect(self.zoom)
        row.addWidget(zoom)
        layout.addLayout(row)
        self.tabs.addTab(settings, "Cài đặt thời gian")
        self.build_display_tab()
        self.tabs.currentChanged.connect(lambda _: self.pause())
        # One transport controls both tabs and the same preview clock.
        container = QWidget()
        transport = QHBoxLayout(container)
        self.play_button = QPushButton("▶ Phát")
        self.play_button.clicked.connect(self.toggle_play)
        self.play_button.setEnabled(False)
        restart = QPushButton("↺ Từ đầu")
        restart.clicked.connect(lambda: self.seek(0))
        transport.addWidget(self.play_button)
        transport.addWidget(restart)
        self.position_slider = QSlider(Qt.Horizontal)
        self.position_slider.setRange(0, int(self.total_duration * 1000))
        self.position_slider.sliderPressed.connect(self.pause)
        self.position_slider.sliderMoved.connect(lambda value: self.seek(value / 1000))
        transport.addWidget(self.position_slider, 1)
        self.time_label = QLabel()
        transport.addWidget(self.time_label)
        outer = QWidget()
        outer_layout = QVBoxLayout(outer)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.addWidget(self.tabs, 1)
        outer_layout.addWidget(container)
        self.transport = container
        self.status = QLabel("Đang chuẩn bị nền…")
        self.status.setObjectName("status")
        outer_layout.addWidget(self.status)
        self.setCentralWidget(outer)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self.show_settings)
        QShortcut(QKeySequence("Ctrl+D"), self, activated=self.show_presentation)
        QShortcut(QKeySequence("Ctrl+Shift+S"), self, activated=self.save)
        QShortcut(QKeySequence("Space"), self, activated=self.presentation_play)
        QShortcut(QKeySequence("R"), self, activated=self.presentation_restart)
        QShortcut(QKeySequence("F11"), self, activated=self.toggle_fullscreen)
        QShortcut(QKeySequence.Undo, self, activated=self.undo)
        QShortcut(QKeySequence.Redo, self, activated=self.redo)
        self.refresh_table()
        self.select_row(0)
        if self.music_path:
            self.load_audio(self.music_path)
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.show_presentation()
        QTimer.singleShot(50, self.prepare_preview)

    def build_display_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Kéo trong khung để di chuyển code • Nắm một trong 4 góc để đổi kích thước như cửa sổ • Cuộn chuột để zoom"))
        controls = QHBoxLayout()
        form = QFormLayout()
        self.aspect_combo = QComboBox()
        for label, value in (("Theo cửa sổ", "auto"), ("16:9 — Ngang", "16:9"),
                             ("9:16 — Dọc", "9:16"), ("1:1 — Vuông", "1:1"),
                             ("4:3", "4:3"), ("3:4", "3:4"), ("21:9", "21:9")):
            self.aspect_combo.addItem(label, value)
        self.aspect_combo.setCurrentIndex(max(0, self.aspect_combo.findData(self.display_options["aspect_ratio"])))
        self.aspect_combo.currentIndexChanged.connect(lambda _: self.change_display({"aspect_ratio": self.aspect_combo.currentData()}))
        form.addRow("Tỉ lệ khung hình", self.aspect_combo)
        self.fit_combo = QComboBox()
        for label, value in (("Hiện trọn ảnh", "contain"), ("Phủ kín khung", "cover"), ("Kéo giãn ảnh", "stretch")):
            self.fit_combo.addItem(label, value)
        self.fit_combo.setCurrentIndex(max(0, self.fit_combo.findData(self.display_options.get("background_fit", self.config.get("editor", {}).get("background_fit", "contain")))))
        self.fit_combo.currentIndexChanged.connect(self.change_background_fit)
        form.addRow("Cách đặt ảnh nền", self.fit_combo)
        self.palette_combo = QComboBox()
        for name, (label, colors) in PALETTES.items():
            self.palette_combo.addItem(label, name)
        self.palette_combo.setCurrentIndex(max(0, self.palette_combo.findData(self.display_options["palette"])))
        self.palette_combo.currentIndexChanged.connect(lambda _: self.change_display({"palette": self.palette_combo.currentData()}))
        form.addRow("Bộ màu code", self.palette_combo)
        self.palette_sample = QLabel()
        form.addRow("Màu xem trước", self.palette_sample)
        self.update_palette_sample()
        self.dim_spin = QDoubleSpinBox()
        self.dim_spin.setRange(0, 100)
        self.dim_spin.setSuffix(" %")
        self.dim_spin.setValue(self.display_options.get("background_dim", self.config.get("editor", {}).get("background_dim", .52)) * 100)
        self.dim_spin.valueChanged.connect(lambda value: self.change_display({"background_dim": value / 100}))
        form.addRow("Làm tối nền", self.dim_spin)
        self.display_spins = {}
        for key, label in (("code_x", "Vị trí ngang (%)"), ("code_y", "Vị trí dọc (%)"),
                           ("code_scale_x", "Chiều rộng code (%)"), ("code_scale_y", "Chiều cao code (%)")):
            spin = QDoubleSpinBox()
            spin.setRange(-100 if key in ("code_x", "code_y") else 20, 100 if key in ("code_x", "code_y") else 300)
            spin.setValue(self.display_options[key] * 100)
            spin.setSingleStep(1)
            spin.valueChanged.connect(lambda value, name=key: self.change_display({name: value / 100}))
            self.display_spins[key] = spin
            form.addRow(label, spin)
        controls.addLayout(form)
        buttons = QVBoxLayout()
        for title, callback in (("Khôi phục hiển thị", lambda: self.change_display(DEFAULTS)),
                                ("Lưu hiển thị", self.save_display),
                                ("Trình chiếu (Ctrl+D)", self.show_presentation)):
            button = QPushButton(title)
            button.clicked.connect(callback)
            buttons.addWidget(button)
        buttons.addStretch()
        controls.addLayout(buttons)
        controls_widget = QWidget()
        controls_widget.setLayout(controls)
        controls_scroll = QScrollArea()
        controls_scroll.setWidgetResizable(True)
        controls_scroll.setWidget(controls_widget)
        controls_scroll.setMinimumHeight(160)
        controls_scroll.setMaximumHeight(335)
        layout.addWidget(controls_scroll)
        self.display_preview = Preview(self, editable=True)
        layout.addWidget(self.display_preview, 1)
        self.tabs.addTab(page, "Display Setting")

    def change_background_fit(self):
        fit = self.fit_combo.currentData()
        self.change_display({"background_fit": fit})

    def update_palette_sample(self):
        name = self.display_options.get("palette", "classic")
        colors = get_palette(name)
        background = "#f5f1eb" if name in ("daylight", "forest", "berry") else "#142032"
        self.palette_sample.setStyleSheet(f"background: {background}; padding: 6px; border-radius: 4px;")
        self.palette_sample.setText(' '.join(f'<span style="color:{colors[kind]}">{text}</span>'
            for kind, text in (("keyword", "const"), ("variable", "lyric"), ("operator", "="),
                               ("function", "hello"), ("bracket", "("), ("string", '&quot;Nắng mai&quot;'), ("bracket", ");"))))

    def change_display(self, values):
        for key, value in values.items():
            if key in self.display_spins:
                spin = self.display_spins[key]
                value = max(spin.minimum() / 100, min(spin.maximum() / 100, value))
                spin.blockSignals(True)
                spin.setValue(value * 100)
                spin.blockSignals(False)
            self.display_options[key] = value
        self.aspect_combo.blockSignals(True)
        self.aspect_combo.setCurrentIndex(self.aspect_combo.findData(self.display_options["aspect_ratio"]))
        self.aspect_combo.blockSignals(False)
        self.palette_combo.blockSignals(True)
        self.palette_combo.setCurrentIndex(max(0, self.palette_combo.findData(self.display_options["palette"])))
        self.palette_combo.blockSignals(False)
        self.update_palette_sample()
        self.preview.update()
        self.display_preview.update()
        self.status.setText("Hiển thị đã áp dụng — bấm Lưu hiển thị để dùng cho lần mở sau.")

    def save_display(self):
        try:
            save_display_config(self.config_path, self.display_options)
            self.saved_display = dict(self.display_options)
            self.status.setText("Đã lưu cài đặt hiển thị.")
            return True
        except Exception as error:
            QMessageBox.warning(self, "Chưa lưu được hiển thị", str(error))
            return False

    def show_settings(self):
        self.pause()
        self.presentation = False
        self.tabs.tabBar().show()
        self.transport.show()
        self.status.show()
        self.tabs.setCurrentIndex(getattr(self, "last_settings_tab", 1))
        self.setWindowTitle("Lyric Code")

    def show_presentation(self):
        if self.tabs.currentIndex() > 0:
            self.last_settings_tab = self.tabs.currentIndex()
        self.tabs.setCurrentIndex(0)
        self.tabs.tabBar().hide()
        self.transport.hide()
        self.status.hide()
        self.presentation = True
        self.setWindowTitle("Lyric Code")
        self.preview.setFocus()
        if self.ready and not self.playing:
            self.toggle_play()

    def presentation_play(self):
        if self.presentation and self.ready:
            self.toggle_play()

    def presentation_restart(self):
        if self.presentation and self.ready:
            self.seek(0)

    def toggle_fullscreen(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    @property
    def total_duration(self):
        return max(self.project.end + 1, self.player.duration() / 1000, 1)

    def prepare_preview(self):
        if self.ready or self.closing or getattr(self, "preparing", False):
            return
        self.preparing = True
        try:
            import os
            os.environ["SDL_VIDEODRIVER"] = "dummy"
            import pygame as pg
            from main import Editor
            pg.display.init()
            pg.font.init()
            pg.display.set_mode((1, 1), pg.HIDDEN)
            self.preview.editor = Editor(pg, self.config, self.root, self.make_timeline())
            self.display_preview.editor = self.preview.editor
            files = self.config.get("files", {})
            background = (self.root / files["background"]).resolve() if files.get("background") else None
            playback = self.config.get("playback", {})
            job = ResourceJob(background, playback.get("background_speed", playback.get("gif_speed", 1)))
            job.signals.ready.connect(self.background_ready)
            job.signals.failed.connect(self.background_failed)
            self.jobs.append(job)
            QThreadPool.globalInstance().start(job)
        except Exception as error:
            self.preview.editor = None
            self.status.setText(f"Không chuẩn bị được giao diện: {error}")

    def background_ready(self, background):
        if self.closing:
            background.close()
            return
        self.preview.background = background
        self.display_preview.background = background
        self.ready = True
        self.play_button.setEnabled(True)
        self.status.setText("Sẵn sàng. Mở Cài đặt thời gian để import MP3 và chỉnh từng câu.")
        self.preview.update()
        self.display_preview.update()
        if self.presentation:
            self.toggle_play()

    def background_failed(self, error):
        from main import Background
        self.background_ready(Background(None, 1))
        self.status.setText(f"Không mở được nền, đang dùng nền mặc định: {error}")

    def make_timeline(self):
        auto = self.config.get("auto_code", {})
        # Stable styling across edits: timing changes must not reshuffle code.
        if not hasattr(self, "style_seed"):
            import random
            seed = auto.get("seed", "random")
            self.style_seed = random.randrange(2**32) if seed == "random" else seed
        lines = self.project.lines
        if auto.get("enabled", False):
            lines = lyrics_to_code(lines, self.style_seed, auto.get("random_indent", True))
        return Timeline(lines)

    def refresh_preview(self):
        if self.preview.editor:
            self.preview.editor.timeline = self.make_timeline()
            self.preview.editor.popup_memory = None
            self.preview.update()

    def refresh_table(self):
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.project.lines))
        for i, line in enumerate(self.project.lines):
            self.table.setItem(i, 0, QTableWidgetItem(f"{i+1:02d}  {line.text}"))
            for column, value in ((1, line.at), (2, line.duration)):
                spin = self.table.cellWidget(i, column)
                if spin is None:
                    spin = QDoubleSpinBox()
                    spin.setRange(0 if column == 1 else .05, 86400)
                    spin.setDecimals(3)
                    spin.setSingleStep(.05)
                    spin.setKeyboardTracking(False)
                    spin.valueChanged.connect(lambda value, row=i, col=column: self.numeric_edit(row, col, value))
                    self.table.setCellWidget(i, column, spin)
                spin.blockSignals(True)
                spin.setValue(value)
                spin.blockSignals(False)
            self.table.setItem(i, 3, QTableWidgetItem(clock_text(line.at + line.duration)))
        self.table.blockSignals(False)

    def numeric_edit(self, row, column, value):
        self.pause()
        try:
            self.project.edit(row, at=value if column == 1 else None,
                              duration=value if column == 2 else None, ripple=self.ripple.isChecked())
            self.select_row(row)
            self.after_edit()
        except ValueError as error:
            self.status.setText(str(error))
            self.refresh_table()

    def after_edit(self):
        self.refresh_table()
        self.refresh_preview()
        self.canvas.refresh()
        self.position_slider.setRange(0, int(self.total_duration * 1000))
        self.status.setText("Có thay đổi chưa lưu — Ctrl+Shift+S hoặc Lưu JSON & áp dụng." if self.project.dirty else "Thời gian đã lưu.")
        self.save_button.setText("Lưu JSON && áp dụng *" if self.project.dirty or self.music_path != self.persisted_music else "Lưu JSON && áp dụng")

    def select_row(self, row):
        if 0 <= row < len(self.project.lines):
            self.canvas.selection = row
            self.table.blockSignals(True)
            self.table.selectRow(row)
            self.table.blockSignals(False)
            self.canvas.update()

    def table_selection(self):
        if self.table.currentRow() >= 0:
            self.canvas.selection = self.table.currentRow()
            self.canvas.update()

    def toggle_play(self):
        if self.playing:
            self.pause()
        else:
            if self.seconds >= self.total_duration - .02:
                self.seek(0)
            self.playing = True
            self.last_tick = time.perf_counter()
            if self.music_path:
                self.player.setPosition(round(self.seconds * 1000))
                self.audio_clock = (self.player.position(), time.perf_counter())
                self.player.play()
            self.play_button.setText("⏸ Tạm dừng")

    def pause(self):
        self.playing = False
        self.player.pause()
        if hasattr(self, "play_button"):
            self.play_button.setText("▶ Phát")

    def seek(self, seconds):
        self.seconds = max(0, min(seconds, self.total_duration))
        self.player.setPosition(round(self.seconds * 1000))
        self.audio_clock = (self.player.position(), time.perf_counter())
        self.last_tick = time.perf_counter()
        self.tick()

    def tick(self):
        now = time.perf_counter()
        if self.playing:
            if self.music_path:
                raw = self.player.position()
                last_raw, sampled_at = getattr(self, "audio_clock", (raw, now))
                if raw != last_raw:
                    sampled_at = now
                self.audio_clock = raw, sampled_at
                # Qt audio positions arrive less often than display frames.
                # Interpolate briefly between samples while audio is running.
                elapsed = min(.08, max(0, now - sampled_at)) if (
                    self.player.playbackState() == QMediaPlayer.PlayingState
                    and self.player.mediaStatus() == QMediaPlayer.BufferedMedia) else 0
                estimate = raw / 1000 + elapsed
                self.seconds = estimate if abs(estimate - self.seconds) > .15 else max(self.seconds, estimate)
            else:
                self.seconds += now - self.last_tick
            if self.seconds >= self.total_duration:
                self.pause()
        self.last_tick = now
        self.position_slider.blockSignals(True)
        self.position_slider.setValue(round(self.seconds * 1000))
        self.position_slider.blockSignals(False)
        self.time_label.setText(f"{clock_text(self.seconds)} / {clock_text(self.total_duration)}")
        self.canvas.position = self.seconds
        self.canvas.update()
        if self.ready:
            if self.tabs.currentIndex() == 0:
                self.preview.update()
            elif self.tabs.currentIndex() == 2:
                self.display_preview.update()

    def media_status_changed(self, status):
        if status == QMediaPlayer.EndOfMedia:
            self.seconds = self.player.duration() / 1000
            self.pause()

    def audio_position_changed(self, milliseconds):
        self.audio_clock = milliseconds, time.perf_counter()

    def audio_duration_changed(self, milliseconds):
        self.canvas.audio_duration = milliseconds / 1000
        self.canvas.refresh()
        self.position_slider.setRange(0, int(self.total_duration * 1000))

    def load_audio(self, path):
        self.pause()
        self.music_path = path.resolve()
        self.player.setSource(QUrl.fromLocalFile(str(self.music_path)))
        self.audio_label.setText(f"Nhạc: {self.music_path.name}  ·  Đang đọc sóng âm…")
        self.canvas.peaks = []
        self.canvas.audio_duration = 0
        self.seconds = 0
        job = WaveformJob(self.music_path)
        job.signals.ready.connect(self.wave_ready)
        job.signals.failed.connect(self.wave_failed)
        self.jobs.append(job)
        QThreadPool.globalInstance().start(job)

    def wave_ready(self, path, peaks, duration):
        if str(self.music_path) != path:
            return
        self.canvas.peaks = peaks
        self.canvas.audio_duration = duration
        self.canvas.refresh()
        self.audio_label.setText(f"Nhạc: {Path(path).name}  ·  {clock_text(duration)}")
        self.position_slider.setRange(0, int(self.total_duration * 1000))

    def wave_failed(self, path, error):
        if str(self.music_path) == path:
            self.audio_label.setText(f"Nhạc: {Path(path).name}  ·  Không đọc được sóng âm")
            self.status.setText("Vẫn có thể nghe thử nếu codec phát nhạc hỗ trợ. " + error)

    def import_audio(self):
        path, _ = QFileDialog.getOpenFileName(self, "Chọn nhạc", str(self.root), "Audio (*.mp3 *.wav *.ogg *.flac *.m4a);;Tất cả (*)")
        if path:
            self.load_audio(Path(path))
            self.save_button.setText("Lưu JSON && áp dụng *")
            self.status.setText("Đã chọn nhạc. Bấm Lưu để dùng lại ở lần mở sau.")

    def confirm_discard(self):
        if not self.project.dirty and self.music_path == self.persisted_music:
            return True
        answer = QMessageBox.question(self, "Thay đổi chưa lưu", "Lưu thay đổi trước khi tiếp tục?",
                                      QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if answer == QMessageBox.Cancel:
            return False
        return self.save() if answer == QMessageBox.Save else True

    def import_lyrics(self):
        if not self.confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Chọn lời bình thường", str(self.root), "Lyric (*.txt *.lrc *.json)")
        if not path:
            return
        try:
            playback = self.config.get("playback", {})
            project = TimingProject.open(Path(path), playback.get("default_line_seconds", 3), playback.get("default_type_seconds", 1.8))
            self.pause()
            self.project = project
            self.project.saved_lines = []  # New source requires explicit persistence.
            self.table.setRowCount(0)
            self.select_row(0)
            self.after_edit()
            self.seek(0)
        except Exception as error:
            QMessageBox.warning(self, "Không mở được lyric", str(error))

    def save(self):
        try:
            self.project.save()
            update_file_config(self.config_path, {"lyrics": self.project.target, "music": self.music_path})
            if not self.save_display():
                return False
            self.persisted_music = self.music_path
            self.after_edit()
            self.status.setText(f"Đã lưu {self.project.target} — thời gian được dùng ở lần mở tiếp theo.")
            return True
        except Exception as error:
            self.project.saved_lines = []
            QMessageBox.warning(self, "Chưa lưu được", str(error))
            return False

    def undo(self):
        self.pause()
        self.project.undo()
        self.after_edit()

    def redo(self):
        self.pause()
        self.project.redo()
        self.after_edit()

    def defaults(self):
        if QMessageBox.question(self, "Thời gian mặc định", "Đặt lại thời gian tất cả câu theo cấu hình mặc định?") != QMessageBox.Yes:
            return
        self.pause()
        self.project.checkpoint(self.project.lines)
        playback = self.config.get("playback", {})
        interval = playback.get("default_line_seconds", 3)
        duration = playback.get("default_type_seconds", 1.8)
        self.project.lines = [replace(line, at=i * interval, duration=duration) for i, line in enumerate(self.project.lines)]
        self.after_edit()

    def cue_selected(self):
        self.numeric_edit(self.canvas.selection, 1, round(self.seconds, 3))

    def listen_selected(self):
        self.pause()
        self.seek(self.project.lines[self.canvas.selection].at)
        self.toggle_play()

    def zoom(self, value):
        self.canvas.pps = value
        self.canvas.refresh()

    def closeEvent(self, event):
        self.pause()
        if not self.confirm_discard():
            event.ignore()
            return
        if self.display_options != self.saved_display:
            answer = QMessageBox.question(self, "Lưu hiển thị", "Lưu thay đổi hiển thị trước khi đóng?",
                QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Save)
            if answer == QMessageBox.Cancel or (answer == QMessageBox.Save and not self.save_display()):
                event.ignore()
                return
        self.player.stop()
        self.player.setSource(QUrl())
        self.closing = True
        QThreadPool.globalInstance().waitForDone()
        if self.preview.background:
            self.preview.background.close()
        if self.ready:
            import pygame as pg
            pg.quit()
        event.accept()


def launch(config_path):
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setStyleSheet(STYLE)
    window = Studio(config_path)
    window.showMaximized()
    return app.exec()
