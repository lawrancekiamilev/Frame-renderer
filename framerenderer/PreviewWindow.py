# PreviewWindow.py
import h5py
import numpy as np
from typing import Union, List
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QPushButton, QSlider, QSpinBox,
    QProgressDialog, QMessageBox
)
from PyQt6.QtCore import Qt, QTimer
from matplotlib.backends.backend_qtagg import (
    FigureCanvasQTAgg as FigureCanvas,
    NavigationToolbar2QT as NavigationToolbar
)
from matplotlib.figure import Figure

from PreviewWorker import PreviewWorker  # adjust if your path differs

class PreviewWindow(QDialog):
    def __init__(self, frame_rate: float, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Preview")
        self.frame_rate = frame_rate

        # — Matplotlib setup —
        self.figure = Figure()
        self.canvas = FigureCanvas(self.figure)
        self.toolbar = NavigationToolbar(self.canvas, self)

        # — Controls —
        self.play_btn    = QPushButton("▶ Play")
        self.pause_btn   = QPushButton("⏸ Pause")
        self.undo_btn    = QPushButton("📤 Unpack")
        self.slider      = QSlider(Qt.Orientation.Horizontal)
        self.frame_input = QSpinBox()
        for w in (self.play_btn, self.pause_btn, self.undo_btn,
                  self.slider, self.frame_input):
            w.setEnabled(False)
        self.frame_input.setMinimum(1)
        self.frame_input.setPrefix("Go to: ")
        self.frame_input.setSingleStep(1)

        # — Layout —
        layout = QVBoxLayout(self)
        layout.addWidget(self.toolbar)
        layout.addWidget(self.canvas)
        ctrl = QHBoxLayout()
        for w in (self.play_btn, self.pause_btn, self.undo_btn,
                  self.slider, self.frame_input):
            ctrl.addWidget(w)
        layout.addLayout(ctrl)
        self.resize(800, 600)

        # — Internal state —
        self._use_h5 = False
        self._h5f    = None
        self._keys: List[Union[str,int]] = []
        self._show_packed = True
        self._idx = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._next_frame)

        # — Signals —
        self.play_btn.clicked.connect(self.play)
        self.pause_btn.clicked.connect(self.pause)
        self.undo_btn.clicked.connect(self._toggle_restore)
        self.slider.valueChanged.connect(self._seek)
        self.frame_input.valueChanged.connect(self._goto_spin)

    def loadVideo(self, file_path: str):
        """
        Kick off background loading via PreviewWorker, showing a modal progress dialog.
        """
        # disable controls while loading
        for w in (self.play_btn, self.pause_btn,
                  self.slider, self.frame_input, self.undo_btn):
            w.setEnabled(False)

        # count total frames for the dialog
        with h5py.File(file_path, "r") as tmpf:
            total = len(tmpf.keys())

        # create & show progress dialog
        pd = QProgressDialog("Processing video...", "Cancel", 0, total, self)
        pd.setWindowModality(Qt.WindowModality.WindowModal)
        pd.setAutoClose(False)
        pd.setAutoReset(False)
        pd.show()
        self._progress_dialog = pd

        # start the worker
        self._worker = PreviewWorker(file_path)
        self._worker.progressChanged.connect(lambda cur, tot: pd.setValue(cur))
        self._worker.framesLoaded.connect(self._on_worker_done)
        self._worker.errorOccurred.connect(self._on_error)
        pd.canceled.connect(self._worker.stop)
        self._worker.start()


    def _on_worker_done(self, h5_path: str):
        # close the progress dialog
        for dlg in self.findChildren(QProgressDialog):
            dlg.close()
        # now switch into streaming mode
        self.setFrames(h5_path)

    def _on_error(self, msg: str):
        for dlg in self.findChildren(QProgressDialog):
            dlg.close()
        QMessageBox.critical(self, "Error loading video", msg)

    def setFrames(self, source: Union[List[np.ndarray], str]):
        """
        If source is a list, use in-memory frames.
        If it's a string (h5 path), open it and stream on-demand.
        """
        # cleanup any old file
        if self._h5f:
            try: self._h5f.close()
            except: pass
        self._keys.clear()
        self._use_h5 = False

        if isinstance(source, str):
            self._use_h5 = True
            self._h5f = h5py.File(source, "r")
            self._keys = sorted(
                self._h5f.keys(),
                key=lambda k: int("".join(filter(str.isdigit, k)))
            )
        else:
            self._frames = source
            self._keys = list(range(len(source)))

        n = len(self._keys)
        # enable controls
        for w in (self.play_btn, self.pause_btn,
                  self.slider, self.frame_input):
            w.setEnabled(True)
        self.slider.setRange(0, n - 1)
        self.frame_input.setMaximum(n)

        # only enable “Unpack” if this truly is a 512×2048 bitpacked frame
        sample = self._fetch_frame(0)
        if sample.shape == (512, 2048):
            self.undo_btn.setEnabled(True)
            self.undo_btn.setText("📤 Unpack")
        else:
            self.undo_btn.setEnabled(False)

        # show frame #1
        self._idx = 0
        self._show_packed = True
        self.display_frame(0)

    def play(self):
        interval = int(1000 / self.frame_rate) if self.frame_rate > 0 else 100
        self._timer.start(interval)

    def pause(self):
        self._timer.stop()

    def _next_frame(self):
        self._idx = (self._idx + 1) % len(self._keys)
        self.slider.setValue(self._idx)
        self.display_frame(self._idx)

    def _seek(self, idx: int):
        self._idx = idx
        self.display_frame(idx)
        if self.frame_input.value() != idx + 1:
            self.frame_input.blockSignals(True)
            self.frame_input.setValue(idx + 1)
            self.frame_input.blockSignals(False)

    def _goto_spin(self, v: int):
        i = max(0, min(v - 1, len(self._keys) - 1))
        if self.slider.value() != i:
            self.slider.setValue(i)

    def _fetch_frame(self, idx: int) -> np.ndarray:
        if self._use_h5:
            return self._h5f[self._keys[idx]][()]
        else:
            return self._frames[idx]

    def display_frame(self, idx: int):
        arr = self._fetch_frame(idx)
        if not self._show_packed and arr.shape == (512, 2048):
            arr = self.undo_bitpack(arr)
        self._draw(arr)

    def _draw(self, arr: np.ndarray):
        self.figure.clf()
        ax = self.figure.add_subplot(111)
        self.figure.subplots_adjust(.07, .07, .97, .93)
        h, w = arr.shape
        ax.imshow(arr, cmap='gray', origin='upper', extent=[0, w, h, 0])
        ax.set_aspect('equal'); ax.set_xlim(0, w); ax.set_ylim(h, 0)
        ax.set_xlabel("X Pixel"); ax.set_ylabel("Y Pixel")
        ax.spines['top'].set_visible(False); ax.spines['right'].set_visible(False)
        ax.xaxis.set_ticks_position('bottom'); ax.yaxis.set_ticks_position('left')

        def fmt(x, y):
            xi, yi = int(x+0.5), int(y+0.5)
            if 0 <= xi < w and 0 <= yi < h:
                return f"(x,y)=({xi},{yi})  Brightness={int(arr[yi, xi])}"
            return ""
        ax.format_coord = fmt

        # use self._idx for frame numbering
        ax.text(.98, .98, f"Frame: {self._idx+1}",
                ha='right', va='top', transform=ax.transAxes,
                fontsize=12, color='white', backgroundcolor='black')
        self.canvas.draw()

    @staticmethod
    def undo_bitpack(arr: np.ndarray) -> np.ndarray:
        # Step 1: Transpose back from (512, 2048) to (2048, 512)
        p = arr.T  # (2048, 512)

        # Step 2: PDP-reshuffle undo: split into 128x16, then recover top and bottom halves
        r = p.reshape(128, 16, 512)
        t = r[:, :8, :]
        b = r[:, 8:, :]
        pre = np.vstack([t.reshape(1024, 512), b.reshape(1024, 512)])  # shape: (2048, 512)

        # Step 3: PDP-reorder undo
        e1 = np.arange(0, 64, 4)
        o1 = e1 + 1
        e2 = e1 + 2
        o2 = e1 + 3

        ce = np.empty(32, int)
        ce[0::2], ce[1::2] = e1, o1

        co = np.empty(32, int)
        co[0::2], co[1::2] = e2, o2

        reorder64 = np.concatenate((ce, co))
        inv = np.argsort(reorder64)

        # Undo PDP-reorder
        p2 = pre.reshape(32, 64, 512)[:, inv, :].reshape(2048, 512)

        # Step 4: Undo fiber interleave: extract original even/odd columns
        L = p2[0::2]  # left pixels (were odd columns)
        R = p2[1::2]  # right pixels (were even columns)

        out = np.empty((1024, 1024), dtype=p2.dtype)
        out[:, 1::2] = L
        out[:, ::2] = R

        # Step 5: Undo 8-row chunk swap
        out = out.reshape(64, 2, 8, 1024)
        out = out[:, [1, 0], :, :]  # Swap chunks back
        out = out.reshape(1024, 1024)

        return out
    def save_raw_without_chunk_swap(self, frames: np.ndarray, raw_path: str):
        """
        Processes a list or stack of 1024x1024 uint16 frames (without 8-row chunk swap),
        applies fiber bitpack, PDP-reorder, PDP-reshuffle, and transpose,
        then saves the resulting (512x2048) float32 frames to a .raw binary file.
        """
        if isinstance(frames, list):
            frames = np.stack(frames, axis=0)

        processed = []
        for i, frame in enumerate(frames):
            if frame.shape != (1024, 1024):
                raise ValueError(f"Frame {i} is not 1024x1024")
            packed = self.process_frame_no_chunk_swap(frame)
            processed.append(packed)

        result = np.stack(processed, axis=0).astype(np.float32)
        with open(raw_path, 'wb') as f:
            f.write(result.tobytes())

    def _toggle_restore(self):
        self._show_packed = not self._show_packed
        self.undo_btn.setText("📤 Unpack" if self._show_packed else "📥 Pack")
        self.display_frame(0)
