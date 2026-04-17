import sys
from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel
)
from PyQt6.QtCore import QTimer, Qt, QElapsedTimer
from PyQt6.QtGui import QFont, QFontDatabase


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

        if self.animation_enabled:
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

    # ---------------- LOOP ----------------

    def update_frame(self):
        if not self.animation_enabled:
            return
        if self.row_count == 0:
            self.ensure_rows()
            if self.row_count == 0:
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
