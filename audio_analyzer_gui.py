import sys
import os
from PyQt5 import QtWidgets, QtCore, QtGui

class AnalyzerGui(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Audio Analyzer GUI")
        self.resize(800, 300)

        central = QtWidgets.QWidget()
        self.setCentralWidget(central)

        main_layout = QtWidgets.QVBoxLayout(central)

        # File selection
        file_layout = QtWidgets.QHBoxLayout()
        self.file_edit = QtWidgets.QLineEdit()
        self.browse_btn = QtWidgets.QPushButton("Open Video")
        file_layout.addWidget(self.file_edit)
        file_layout.addWidget(self.browse_btn)
        main_layout.addLayout(file_layout)

        # Presets
        form = QtWidgets.QFormLayout()
        self.margin_cb = QtWidgets.QComboBox()
        self.margin_cb.addItems(["fast", "standard", "natural", "slow"])
        self.threshold_cb = QtWidgets.QComboBox()
        self.threshold_cb.addItems(["low", "medium", "high"])
        form.addRow("Margin preset:", self.margin_cb)
        form.addRow("Threshold preset:", self.threshold_cb)
        main_layout.addLayout(form)

        # Numeric display of values
        self.margin_label = QtWidgets.QLabel("margin: - s | min duration: - s")
        self.threshold_label = QtWidgets.QLabel("threshold: - dB")
        main_layout.addWidget(self.margin_label)
        main_layout.addWidget(self.threshold_label)

        # Output filename
        out_layout = QtWidgets.QHBoxLayout()
        self.output_edit = QtWidgets.QLineEdit()
        self.output_edit.setPlaceholderText("Optional output filename (fcpxml)")
        out_layout.addWidget(self.output_edit)
        main_layout.addLayout(out_layout)

        # Buttons
        btn_layout = QtWidgets.QHBoxLayout()
        self.run_btn = QtWidgets.QPushButton("Run Analysis")
        self.open_output_btn = QtWidgets.QPushButton("Open Output File")
        btn_layout.addWidget(self.run_btn)
        btn_layout.addWidget(self.open_output_btn)
        main_layout.addLayout(btn_layout)

        # Log / status
        self.log = QtWidgets.QTextEdit()
        self.log.setReadOnly(True)
        main_layout.addWidget(self.log)

        # Connections
        self.browse_btn.clicked.connect(self.browse_file)
        self.run_btn.clicked.connect(self.run_analysis)
        self.margin_cb.currentTextChanged.connect(self.update_labels)
        self.threshold_cb.currentTextChanged.connect(self.update_labels)
        self.open_output_btn.clicked.connect(self.open_output_file)

        self.process = None
        self.update_labels()

    def browse_file(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Open video file", os.getcwd(), "Video Files (*.mp4 *.mkv *.mov *.avi);;All Files (*)")
        if path:
            self.file_edit.setText(path)


    def update_labels(self):
        margin_preset = self.margin_cb.currentText()
        threshold_preset = self.threshold_cb.currentText()

        margins = {
            'fast': (0.0, 0.2),
            'standard': (0.2, 0.4),
            'natural': (0.5, 0.7),
            'slow': (1.0, 1.2),
        }
        thresholds = {
            'low': -50.0,
            'medium': -40.0,
            'high': -30.0,
        }

        m = margins.get(margin_preset, margins['standard'])
        t = thresholds.get(threshold_preset, thresholds['medium'])
        self.margin_label.setText(f"margin: {m[0]} s | min duration: {m[1]} s")
        self.threshold_label.setText(f"threshold: {t} dB")

    def append_log(self, text):
        self.log.moveCursor(QtGui.QTextCursor.End)
        self.log.insertPlainText(text)
        self.log.insertPlainText("\n")

    def update_threshold_label(self, value):
        current = self.threshold_cb.currentText()
        self.threshold_label.setText(f"threshold: {current} ({value} dB)")
    

    def open_output_file(self):
        out = self.output_edit.text().strip()
        if not out:
            QtWidgets.QMessageBox.information(self, "No output specified", "Please enter the output filename to open.")
            return
        if os.path.exists(out):
            QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(os.path.abspath(out)))
        else:
            QtWidgets.QMessageBox.information(self, "Not found", f"Output file not found: {out}")

    def run_analysis(self):
        video_path = self.file_edit.text().strip()
        if not video_path or not os.path.exists(video_path):
            QtWidgets.QMessageBox.warning(self, "No file", "Please choose a valid video file.")
            return

        margin_preset = self.margin_cb.currentText()
        threshold_preset = self.threshold_cb.currentText()
        output_file = self.output_edit.text().strip()

        args = [sys.executable, os.path.join(os.getcwd(), 'audio_analyzer.py'), video_path, '--margin-preset', margin_preset, '--threshold-preset', threshold_preset]
        if output_file:
            args += ['--output-file', output_file]
        # Use QProcess to run the existing script and capture output
        # If a previous process exists and has a processId, consider it running
        if self.process is not None:
            try:
                pid = self.process.processId()
            except Exception:
                pid = 0
            if pid:
                QtWidgets.QMessageBox.information(self, "Already running", "Analysis is already running.")
                return

        self.process = QtCore.QProcess(self)
        # connect output handlers
        self.process.readyReadStandardOutput.connect(self.handle_stdout)
        self.process.finished.connect(self.handle_finished)
        self.log.clear()
        self.append_log("Starting analysis...")
        self.process.start(args[0], args[1:])

    def handle_stdout(self):
        if not self.process:
            return
        data = self.process.readAllStandardOutput()
        try:
            text = bytes(data).decode('utf-8')
        except Exception:
            text = str(data)
        for line in text.splitlines():
            self.append_log(line)

    def handle_finished(self, exitCode, exitStatus):
        self.append_log(f"Process finished (exit {exitCode}).")


if __name__ == '__main__':
    app = QtWidgets.QApplication(sys.argv)
    win = AnalyzerGui()
    win.show()
    sys.exit(app.exec_())
