import sys
import random
import json
import math
from pathlib import Path
from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QFrame, QSlider
)
from PyQt6.QtCore import QTimer, Qt, QElapsedTimer
from PyQt6.QtGui import QFont, QFontDatabase, QColor


class StandbyWindow(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Standby")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint |
                            Qt.WindowType.WindowStaysOnTopHint)
        self.setStyleSheet("background-color: black;")

        # ---------------- main label ----------------
        self.base_size = 48
        self.label = QLabel("STANDBY", self)
        self.label.setStyleSheet(
            "color: white; font-weight: bold; background-color: rgba(0, 0, 0, 160);"
            "border: 2px solid white; border-radius: 10px; padding: 8px 18px;"
        )
        self.apply_standby_size(3.0)
        self.animation_enabled = True

        # ---------------- fullscreen marquees ----------------
        self.bystander_rows = []
        self.train_rows = []
        self.row_count = 0

        self.bystander_msg = "THIS IS JUST A BYSTANDER LOOKING FOR YOU   "
        self.train_msg = r"====<|o o|====-o-o-o-"
        self.bystander_cycle = 1
        self.train_cycle = 1

        self.bystander_positions = []
        self.train_positions = []
        self.last_width = 0
        self.last_height = 0
        self.row_font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        self.row_font.setStyleHint(QFont.StyleHint.TypeWriter)
        self.row_font.setKerning(False)
        self.effect_font = QFont(self.row_font)
        self.effect_font.setPointSize(max(8, self.row_font.pointSize() - 1))

        # ---------------- randomized overlay effects ----------------
        self.effect_count = 128
        self.matrix_effect_count = 220
        self.effect_modes = ["marquee", "matrix_rain", "water_bubbles"]
        self.effect_mode = None
        self.effect_labels = []
        self.effect_data = []
        self.effect_initialized = False
        self.matrix_chars = "01ABCDEFGHIJKLMNOPQRSTUVWXYZ#$%&*+-"
        self.effect_tick = 0
        self.char_cell_w = 12
        self.char_cell_h = 18
        self.matrix_color_saturation = 0.85
        self.matrix_speed_multiplier = 1.0
        self.bubble_amount = 140
        self.effect_state_path = Path.home() / ".standby_effect_state.json"
        self.effect_history = self.load_effect_history()
        self.create_matrix_adjust_box()
        self.create_bubble_adjust_box()

        # ---------------- timer ----------------
        self.timer = QTimer()
        self.timer.setInterval(16)  # ~60 FPS for smoother scrolling
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.update_frame)
        self.clock = QElapsedTimer()

    def apply_standby_size(self, scale):
        self.label.setStyleSheet(
            f"color: white; font-weight: bold; background-color: rgba(0, 0, 0, 160); "
            f"border: 2px solid white; border-radius: 10px; padding: 8px 18px; "
            f"font-size: {int(self.base_size * scale)}px;"
        )
        self.label.adjustSize()
        self.center_label()

    # ---------------- MARQUEE RESET ----------------

    def reset_animations(self):
        self.bystander_positions = [-(i * 120.0) for i in range(self.row_count)]
        self.train_positions = [-(i * 170.0) for i in range(self.row_count)]

        if self.animation_enabled and self.effect_mode == "marquee":
            self.apply_tiled_texts()
        else:
            for label in self.bystander_rows + self.train_rows:
                label.setVisible(False)

    # ---------------- LAYOUT ----------------

    def center_label(self):
        self.label.move(
            (self.width() - self.label.width()) // 2,
            (self.height() - self.label.height()) // 2
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.center_label()
        self.ensure_rows()
        self.position_adjust_boxes()
        if self.effect_initialized:
            self.setup_effects(randomize_mode=False)

    def ensure_rows(self):
        width_changed = (self.width() != self.last_width)
        height_changed = (self.height() != self.last_height)
        target_rows = max(1, self.height() // 32)
        if (target_rows == self.row_count) and not width_changed and not height_changed:
            return

        # Remove old labels before creating a new screen-wide grid.
        for label in self.bystander_rows + self.train_rows:
            label.deleteLater()

        self.bystander_rows = []
        self.train_rows = []
        self.row_count = target_rows
        self.bystander_positions = [-(i * 120.0) for i in range(self.row_count)]
        self.train_positions = [-(i * 170.0) for i in range(self.row_count)]
        self.last_width = self.width()
        self.last_height = self.height()

        for _ in range(self.row_count):
            bystander = QLabel("", self)
            bystander.setStyleSheet("color: white; font-family: monospace; background: transparent;")
            bystander.setFont(self.row_font)
            self.bystander_rows.append(bystander)

            train = QLabel("", self)
            train.setStyleSheet("color: white; font-family: monospace; background: transparent;")
            train.setFont(self.row_font)
            self.train_rows.append(train)

        # Measure cycle width with the actual row label fonts to avoid wrap seams.
        bystander_width = self.bystander_rows[0].fontMetrics().horizontalAdvance(self.bystander_msg)
        train_width = self.train_rows[0].fontMetrics().horizontalAdvance(self.train_msg)
        self.bystander_cycle = max(1, int(bystander_width))
        self.train_cycle = max(1, int(train_width))
        self.apply_tiled_texts()

    def apply_tiled_texts(self):
        bystander_repeat = max(3, (self.width() // self.bystander_cycle) + 4)
        train_repeat = max(3, (self.width() // self.train_cycle) + 4)
        tiled_bystander = self.bystander_msg * bystander_repeat
        tiled_train = self.train_msg * train_repeat

        for label in self.bystander_rows:
            label.setText(tiled_bystander)
            label.adjustSize()
            label.setVisible(True)
        for label in self.train_rows:
            label.setText(tiled_train)
            label.adjustSize()
            label.setVisible(True)

    def set_marquee_visible(self, visible):
        for label in self.bystander_rows + self.train_rows:
            label.setVisible(visible)

    def set_effect_labels_visible(self, visible):
        for label in self.effect_labels:
            label.setVisible(visible)

    def create_matrix_adjust_box(self):
        self.matrix_box = QFrame(self)
        self.matrix_box.setStyleSheet(
            "QFrame { background-color: rgba(0, 0, 0, 170); border: 1px solid #88ff88; border-radius: 8px; }"
            "QLabel { color: #b8ffb8; background: transparent; font-weight: bold; }"
            "QSlider::groove:horizontal { height: 6px; background: #1c1c1c; border-radius: 3px; }"
            "QSlider::handle:horizontal { width: 14px; margin: -4px 0; border-radius: 7px; background: #66ff66; }"
        )
        self.matrix_box.setGeometry(20, 20, 300, 110)

        self.color_label = QLabel("Color: 85%", self.matrix_box)
        self.color_label.move(12, 10)
        self.color_slider = QSlider(Qt.Orientation.Horizontal, self.matrix_box)
        self.color_slider.setRange(0, 100)
        self.color_slider.setValue(85)
        self.color_slider.setGeometry(12, 30, 276, 20)
        self.color_slider.valueChanged.connect(self.on_matrix_color_changed)

        self.speed_label = QLabel("Speed: 100%", self.matrix_box)
        self.speed_label.move(12, 56)
        self.speed_slider = QSlider(Qt.Orientation.Horizontal, self.matrix_box)
        self.speed_slider.setRange(40, 220)
        self.speed_slider.setValue(100)
        self.speed_slider.setGeometry(12, 76, 276, 20)
        self.speed_slider.valueChanged.connect(self.on_matrix_speed_changed)

        self.matrix_box.hide()

    def create_bubble_adjust_box(self):
        self.bubble_box = QFrame(self)
        self.bubble_box.setStyleSheet(
            "QFrame { background-color: rgba(0, 12, 24, 180); border: 1px solid #66ccff; border-radius: 8px; }"
            "QLabel { color: #b8ecff; background: transparent; font-weight: bold; }"
            "QSlider::groove:horizontal { height: 6px; background: #132033; border-radius: 3px; }"
            "QSlider::handle:horizontal { width: 14px; margin: -4px 0; border-radius: 7px; background: #66ccff; }"
        )
        self.bubble_box.setGeometry(20, 20, 300, 64)

        self.bubble_label = QLabel(f"Bubble amount: {self.bubble_amount}", self.bubble_box)
        self.bubble_label.move(12, 10)
        self.bubble_slider = QSlider(Qt.Orientation.Horizontal, self.bubble_box)
        self.bubble_slider.setRange(30, 320)
        self.bubble_slider.setValue(self.bubble_amount)
        self.bubble_slider.setGeometry(12, 30, 276, 20)
        self.bubble_slider.valueChanged.connect(self.on_bubble_amount_changed)
        self.bubble_box.hide()

    def position_adjust_boxes(self):
        self.matrix_box.move(20, 20)
        self.bubble_box.move(20, 20)

    def update_adjust_boxes_visibility(self):
        self.matrix_box.setVisible(self.effect_mode == "matrix_rain")
        if self.effect_mode == "matrix_rain":
            self.matrix_box.raise_()
        self.bubble_box.setVisible(self.effect_mode == "water_bubbles")
        if self.effect_mode == "water_bubbles":
            self.bubble_box.raise_()

    def on_matrix_color_changed(self, value):
        self.matrix_color_saturation = value / 100.0
        self.color_label.setText(f"Color: {value}%")

    def on_matrix_speed_changed(self, value):
        self.matrix_speed_multiplier = value / 100.0
        self.speed_label.setText(f"Speed: {value}%")

    def on_bubble_amount_changed(self, value):
        self.bubble_amount = int(value)
        self.bubble_label.setText(f"Bubble amount: {self.bubble_amount}")
        if self.effect_mode == "water_bubbles":
            self.setup_effects(randomize_mode=False)

    def setup_effects(self, randomize_mode):
        if randomize_mode or self.effect_mode is None:
            self.effect_mode = self.pick_effect_mode()
            self.save_effect_history()

        for label in self.effect_labels:
            label.deleteLater()
        self.effect_labels = []
        self.effect_data = []
        self.effect_tick = 0

        grid_cols = 16
        grid_rows = 8
        cell_w = max(1.0, self.width() / float(grid_cols))
        cell_h = max(1.0, self.height() / float(grid_rows))

        active_count = self.effect_count
        if self.effect_mode == "matrix_rain":
            active_count = self.matrix_effect_count
        elif self.effect_mode == "water_bubbles":
            active_count = self.bubble_amount
        for idx in range(active_count):
            fx = QLabel("", self)
            if self.effect_mode == "matrix_rain":
                fx.setStyleSheet("color: rgba(120, 255, 120, 210); background: transparent;")
            elif self.effect_mode == "water_bubbles":
                fx.setStyleSheet("color: rgba(140, 220, 255, 190); background: transparent;")
            else:
                fx.setStyleSheet("color: rgba(255, 255, 255, 170); background: transparent;")
            fx.setFont(self.effect_font)
            fx.setVisible(True)
            self.effect_labels.append(fx)

            if self.effect_mode == "matrix_rain":
                x = random.uniform(0.0, float(max(1, self.width() - 20)))
                y = random.uniform(-float(self.height()), float(self.height()))
                speed = random.uniform(1.2, 5.2)
                trail_len = random.randint(6, 18)
                self.effect_data.append({
                    "x": x,
                    "y": y,
                    "speed": speed,
                    "trail_len": trail_len,
                    "hue": random.uniform(0.0, 360.0),
                    "hue_speed": random.uniform(0.8, 2.8),
                })
            elif self.effect_mode == "water_bubbles":
                x = random.uniform(0.0, float(max(1, self.width() - 20)))
                y = random.uniform(0.0, float(max(1, self.height())))
                speed = random.uniform(0.7, 2.4)
                drift = random.uniform(-0.5, 0.5)
                glyph = random.choice(["o", "O", "0", "Q", "@"])
                bubble_size = random.randint(14, 30)
                bubble_font = QFont(self.effect_font)
                bubble_font.setPointSize(bubble_size)
                fx.setFont(bubble_font)
                self.effect_data.append({
                    "x": x,
                    "y": y,
                    "speed": speed,
                    "drift": drift,
                    "glyph": glyph,
                    "phase": random.uniform(0.0, 6.28),
                    "size": bubble_size,
                })
        self.effect_initialized = True

        if self.effect_mode == "marquee":
            self.set_effect_labels_visible(False)
            self.set_marquee_visible(True)
            self.apply_tiled_texts()
        else:
            self.set_effect_labels_visible(True)
            self.set_marquee_visible(False)

        self.update_adjust_boxes_visibility()
        self.label.raise_()

    def load_effect_history(self):
        default_state = {"history": []}
        try:
            if not self.effect_state_path.exists():
                return default_state
            data = json.loads(self.effect_state_path.read_text(encoding="utf-8"))
            history = data.get("history", [])
            if not isinstance(history, list):
                return default_state
            clean_history = [m for m in history if m in self.effect_modes]
            return {"history": clean_history[-32:]}
        except (OSError, json.JSONDecodeError):
            return default_state

    def save_effect_history(self):
        self.effect_history["history"].append(self.effect_mode)
        self.effect_history["history"] = self.effect_history["history"][-32:]
        try:
            self.effect_state_path.write_text(
                json.dumps(self.effect_history, ensure_ascii=True, indent=2),
                encoding="utf-8",
            )
        except OSError:
            # Non-fatal: continue even if persistence fails.
            pass

    def pick_effect_mode(self):
        history = self.effect_history.get("history", [])
        recent = history[-3:]
        recent_set = set(recent)
        last_mode = history[-1] if history else None

        # First try modes not seen in recent launches.
        candidates = [m for m in self.effect_modes if m not in recent_set]
        if not candidates:
            # If all were used recently, avoid immediate repeat when possible.
            candidates = [m for m in self.effect_modes if m != last_mode]
        if not candidates:
            candidates = list(self.effect_modes)

        # Prefer least-used modes to avoid streaks.
        counts = {mode: history.count(mode) for mode in candidates}
        min_count = min(counts.values()) if counts else 0
        least_used = [mode for mode in candidates if counts.get(mode, 0) == min_count]
        return random.choice(least_used if least_used else candidates)

    def update_effects(self):
        if not self.effect_initialized:
            return
        if self.effect_mode == "marquee":
            return
        self.effect_tick += 1

        if self.effect_mode == "matrix_rain":
            max_y = float(self.height() + 60)
            max_x = float(max(1, self.width() - 20))
            for i, fx in enumerate(self.effect_labels):
                d = self.effect_data[i]
                d["y"] += d["speed"] * self.matrix_speed_multiplier
                d["hue"] = (d["hue"] + (d["hue_speed"] * self.matrix_speed_multiplier)) % 360.0
                if d["y"] > max_y:
                    d["y"] = random.uniform(-float(self.height()), -40.0)
                    d["x"] = random.uniform(0.0, max_x)
                    d["speed"] = random.uniform(1.2, 5.2)
                    d["trail_len"] = random.randint(6, 18)
                    d["hue_speed"] = random.uniform(0.8, 2.8)
                trail = "\n".join(random.choice(self.matrix_chars) for _ in range(d["trail_len"]))
                rgb = QColor.fromHsvF(d["hue"] / 360.0, self.matrix_color_saturation, 1.0)
                fx.setStyleSheet(
                    f"color: rgba({rgb.red()}, {rgb.green()}, {rgb.blue()}, 210); background: transparent;"
                )
                fx.setText(trail)
                fx.adjustSize()
                fx.move(int(d["x"]), int(d["y"]))
        elif self.effect_mode == "water_bubbles":
            max_x = float(max(1, self.width() - 20))
            for i, fx in enumerate(self.effect_labels):
                d = self.effect_data[i]
                d["phase"] += 0.08
                d["y"] -= d["speed"]
                d["x"] += d["drift"] + (0.4 * random.uniform(-0.5, 0.5))

                if d["y"] < -20:
                    d["y"] = float(self.height() + random.uniform(0.0, 60.0))
                    d["x"] = random.uniform(0.0, max_x)
                    d["speed"] = random.uniform(0.7, 2.4)
                    d["drift"] = random.uniform(-0.5, 0.5)
                    d["glyph"] = random.choice(["o", "O", "0", "Q", "@"])
                    d["size"] = random.randint(14, 30)
                    bubble_font = QFont(self.effect_font)
                    bubble_font.setPointSize(d["size"])
                    fx.setFont(bubble_font)

                if d["x"] < -20:
                    d["x"] = max_x
                elif d["x"] > max_x:
                    d["x"] = 0.0

                pulse = 170 + int(60 * ((1 + math.sin(d["phase"])) * 0.5))
                fx.setStyleSheet(f"color: rgba(140, 220, 255, {pulse}); background: transparent;")
                fx.setText(d["glyph"])
                fx.adjustSize()
                fx.move(int(d["x"]), int(d["y"]))

        # Keep STANDBY text above effect particles.
        self.label.raise_()

    # ---------------- LOOP ----------------

    def update_frame(self):
        if not self.animation_enabled:
            return
        if self.row_count == 0:
            self.ensure_rows()
            if self.row_count == 0:
                return

        self.update_effects()

        if self.effect_mode != "marquee":
            return

        # Fixed pixel step per frame removes variable dt jitter.
        bystander_step = 2.0
        train_step = 1.5

        for i in range(self.row_count):
            y = i * 32
            bystander = self.bystander_rows[i]
            train = self.train_rows[i]

            self.bystander_positions[i] += bystander_step
            self.train_positions[i] += train_step

            bystander_offset = self.bystander_positions[i] % self.bystander_cycle
            train_offset = self.train_positions[i] % self.train_cycle

            bystander.move(-round(bystander_offset), y)
            train.move(-round(train_offset), y + 16)

    # ---------------- START ----------------

    def showEvent(self, event):
        super().showEvent(event)
        self.center_label()
        self.ensure_rows()
        self.reset_animations()
        self.setup_effects(randomize_mode=True)
        self.clock.start()
        self.timer.start()


class Controller:
    def __init__(self):
        self.app = QApplication(sys.argv)
        self.win = StandbyWindow()
        self.win.showFullScreen()

    def run(self):
        sys.exit(self.app.exec())


if __name__ == "__main__":
    Controller().run()
