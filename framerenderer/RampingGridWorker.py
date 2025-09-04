import numpy as np
import os
import h5py
import json
from datetime import datetime
from PyQt6.QtCore import QThread, pyqtSignal

class RampingGridWorker(QThread):
    finished = pyqtSignal(str)
    errorOccurred = pyqtSignal(str)
    progressChanged = pyqtSignal(int)
    ramping = pyqtSignal(bool)
    processingH5 = pyqtSignal(str)

    # --- signature: add window params right after blank_frames ---
    def __init__(self, output_folder, output_name, blank_frames,
                spacing_x, spacing_y, pixel_size,
                brightness_start, brightness_stop, brightness_step,
                apply_corrections, correction_path, output_raw: bool,
                win_size_x: int, win_size_y: int, win_pos_x: int, win_pos_y: int,
                parent=None):
        super().__init__(parent)
        self.output_folder = output_folder
        self.output_name = output_name
        self.blank_frames = blank_frames
        self.spacing_x = spacing_x
        self.spacing_y = spacing_y
        self.pixel_size = pixel_size
        self.brightness_start = brightness_start
        self.brightness_stop = brightness_stop
        self.brightness_step = brightness_step
        self.apply_corrections = apply_corrections
        self.correction_path = correction_path
        self.frame_width = 1024
        self.frame_height = 1024
        self.output_raw = output_raw

        # NEW: marching-style window controls
        self.win_size_x = win_size_x
        self.win_size_y = win_size_y
        self.win_pos_x = win_pos_x
        self.win_pos_y = win_pos_y


    def run(self):
        try:
            non_proc_path = os.path.join(self.output_folder, self.output_name + "-nonBitPacked.h5")
            proc_path = os.path.join(self.output_folder, self.output_name + "-BitPacked.h5")

            base_frame = np.zeros((self.frame_height, self.frame_width), dtype=np.uint16)

            # NEW: window bounds (mirror MarchingGrid behavior)
            win_w, win_h = self.win_size_x, self.win_size_y
            win_x, win_y = self.win_pos_x, self.win_pos_y
            if (win_x + win_w > self.frame_width) or (win_y + win_h > self.frame_height):
                raise IOError("Window exceeds frame bounds")

            # place positions only inside the window
            positions = [
                (x, y)
                for x in range(win_x, win_x + win_w, self.spacing_x)
                for y in range(win_y, win_y + win_h, self.spacing_y)
            ]

            non_proc_frames = []
            proc_frames = []

            blank = base_frame.copy()
            if self.apply_corrections:
                blank_proc = self.applyDacCorrection(blank.copy())
            else:
                blank_proc = blank.copy()
            blank_proc = self.process_frame_16bit(blank_proc, 0)

            for _ in range(self.blank_frames):
                non_proc_frames.append(blank.copy())
                proc_frames.append(blank_proc)

            # Build brightness ramp (unchanged) ...
            brightness_values = []
            b = self.brightness_start
            if self.brightness_start <= self.brightness_stop:
                while b <= self.brightness_stop:
                    brightness_values.append(b); b += self.brightness_step
            else:
                while b >= self.brightness_stop:
                    brightness_values.append(b); b -= self.brightness_step

            for i, b in enumerate(brightness_values):
                frame = base_frame.copy()
                for (x, y) in positions:
                    # clamp writes to BOTH the frame and the window region
                    x_end = min(x + self.pixel_size, win_x + win_w, self.frame_width)
                    y_end = min(y + self.pixel_size, win_y + win_h, self.frame_height)
                    if x < x_end and y < y_end:
                        frame[y:y_end, x:x_end] = b

                frame_corr = self.applyDacCorrection(frame.copy()) if self.apply_corrections else frame.copy()
                proc_frames.append(self.process_frame_16bit(frame_corr, i))
                non_proc_frames.append(frame_corr)
                self.progressChanged.emit(i)

            # write outputs (unchanged) ...
            self.processingH5.emit(self.output_name + "-BitPacked.h5")
            os.makedirs(self.output_folder, exist_ok=True)
            if self.output_raw:
                raw_path = os.path.join(self.output_folder, self.output_name + "-bitPacked.raw")
                self.save_raw_without_chunk_swap(non_proc_frames, raw_path)
            self.save_as_h5_16bit(proc_frames, proc_path, prefix="frame")
            self.save_as_h5_16bit(non_proc_frames, non_proc_path, prefix="frame")
            self.finished.emit(proc_path)

        except Exception as e:
            self.errorOccurred.emit(str(e))



    def applyDacCorrection(self, frame):
        with open(self.correction_path, 'r') as f:
            corr = json.load(f)
        offsets = np.array(corr['cse_0_offsets'], dtype=np.int32)
        gains = np.array(corr['cse_0_gains'], dtype=np.float64)

        rows = np.arange(frame.shape[0])
        row_blocks = ((rows % 32) // 2)
        g0_idx = row_blocks * 2
        g1_idx = g0_idx + 1

        cols = np.arange(frame.shape[1])
        col_parity = (cols % 2 == 0)

        gains_mat = np.where(
            col_parity[np.newaxis, :],
            gains[g1_idx][:, None],
            gains[g0_idx][:, None]
        )
        offsets_mat = np.where(
            col_parity[np.newaxis, :],
            offsets[g1_idx][:, None],
            offsets[g0_idx][:, None]
        )

        corrected = frame.astype(np.float64) * gains_mat + offsets_mat
        corrected = np.clip(corrected, 0, 65535).astype(np.uint16)
        return corrected

    def process_frame_16bit(self, frame, i):
        assert frame.shape == (1024, 1024)

        # 0) Swap every two 8-row chunks (rotate each 16-row block by 8)
        f = np.roll(frame.reshape(64, 16, 1024), 8, axis=1).reshape(1024, 1024)

        # 1) Fiber bitpack: interleave left/right columns as successive rows
        #    (even rows = left, odd rows = right)
        packed = np.stack((f[:, 1::2], f[:, ::2]), axis=1).reshape(2048, 512)

        # 2) PDP-reorder: compact index build, then apply in 64-row chunks
        a = np.arange(64).reshape(16, 4)
        reorder64 = np.r_[a[:, [0, 1]].ravel(), a[:, [2, 3]].ravel()]
        packed = packed.reshape(32, 64, 512)[:, reorder64, :].reshape(2048, 512)

        # 3) PDP-reshuffle: merge top/bottom halves in 8-row groups
        packed = np.concatenate(
            (packed[:1024].reshape(128, 8, 512),
            packed[1024:].reshape(128, 8, 512)),
            axis=1
        ).reshape(2048, 512)

        # 4) Final transpose to (512, 2048)
        return packed.T


    def save_as_h5_16bit(self, frames, filename, prefix="frame"):
        with h5py.File(filename, "w") as f:
            for i, frame in enumerate(frames):
                dset = f.create_dataset(f"{prefix}{i:06d}", data=frame, dtype="uint16", compression="gzip")
                dset.dims[0].label = "X"
                dset.dims[1].label = "Y"
            try:
                with open("metaData.txt", "r") as meta_file:
                    created_by = meta_file.read().strip()
            except FileNotFoundError:
                created_by = "Unknown (metaData.txt not found)"
            f.attrs["created_by"] = created_by
            f.attrs["creation_time"] = datetime.now().isoformat()
            f.attrs["frame_count"] = len(frames)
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

            # 1) Fiber bitpack: split even/odd columns and interleave rows
            right = frame[:, ::2]
            left = frame[:, 1::2]
            packed = np.empty((2048, 512), dtype=frame.dtype)
            packed[0::2, :] = left
            packed[1::2, :] = right

            # 2) PDP-reorder within 64-row chunks
            ev1 = np.arange(0, 64, 4)
            od1 = ev1 + 1
            ev2 = ev1 + 2
            od2 = ev1 + 3

            combined_even = np.empty(32, dtype=int)
            combined_even[0::2] = ev1
            combined_even[1::2] = od1

            combined_odd = np.empty(32, dtype=int)
            combined_odd[0::2] = ev2
            combined_odd[1::2] = od2

            reorder64 = np.concatenate((combined_even, combined_odd))

            packed = (
                packed
                .reshape(32, 64, 512)
                [:, reorder64, :]
                .reshape(2048, 512)
            )

            # 3) PDP-reshuffle (top8 / bot8 merge)
            top8 = packed[:1024].reshape(128, 8, 512)
            bot8 = packed[1024:].reshape(128, 8, 512)
            packed = np.concatenate((top8, bot8), axis=1).reshape(2048, 512)

            # 4) Transpose to (512, 2048)
            processed.append(packed.T)

        result = np.stack(processed, axis=0).astype(np.float32)
        with open(raw_path, 'wb') as f:
            f.write(result.tobytes())