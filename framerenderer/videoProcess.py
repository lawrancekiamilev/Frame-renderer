import os
import cv2
import h5py
import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal
import json
from datetime import datetime
class RenderWorker(QThread):
    # Signals for communicating with the main thread
    progressChanged = pyqtSignal(int, int)   # frame_index, total_frames
    finished = pyqtSignal(str)               # output file path
    errorOccurred = pyqtSignal(str)          # error message
    lock = pyqtSignal(bool)                  # locked/unlocked
    processingH5 = pyqtSignal(str)           # h5 file path

    def __init__(
        self,
        input_path: str,
        output_folder: str,
        output_name: str,
        applayCorrections: bool,
        output_raw: bool,
        scale_factor: float = 1.0,
        correctionFilePath: str = None,
        replace: bool = False,
        old_val_to_replace: int = None,
        new_val: int = None,
        parent=None
    ):
        super().__init__(parent)
        self.running = True
        self.input_path = input_path
        self.output_folder = output_folder
        self.output_name = output_name
        self.scale_factor = scale_factor
        self.replace = replace
        self.old_val_to_replace = old_val_to_replace
        self.new_val = new_val
        self.applayCorrections = applayCorrections
        self.correctionFilePath = correctionFilePath
        self.output_raw = output_raw

    def run(self):
        try:

            non_processed_frames = []  # Store original 1024x1024 frames for RAW saving
            os.makedirs(self.output_folder or ".", exist_ok=True)
            output_h5 = os.path.join(self.output_folder, self.output_name + "-BitPacked" +".h5")
            frames = []
            total_frames = 0

            # Determine file type and process accordingly
            if self.is_video_file(self.input_path):
                cap = cv2.VideoCapture(self.input_path)
                if not cap.isOpened():
                    raise IOError(f"Could not open video: {self.input_path}")

                total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                self.lock.emit(False)
                idx = 0
                while self.running:
                    ret, frame = cap.read()
                    if not ret:
                        break
                    img = self.load_16bit_grayscale_1024(frame)
                    assert img.shape == (1024, 1024)
                    
                    if self.applayCorrections:
                        img16 = self.applyDacCorrection(img)
                        img16 = self.process_frame_16bit(img16, idx)
                        non_processed_frames.append(img.copy())
                        frames.append(img16)
                    else:
                        img16 = self.process_frame_16bit(img, idx)
                        non_processed_frames.append(img.copy())
                        frames.append(img16)
                    
                    idx += 1
                    if total_frames > 0:
                        self.progressChanged.emit(idx, total_frames)
                    
                cap.release()
                
            else:
                img = cv2.imread(self.input_path, cv2.IMREAD_UNCHANGED)
                if img is None:
                    raise IOError(f"Could not read image: {self.input_path}")
                img = self.load_16bit_grayscale_1024(img)
                assert img.shape == (1024, 1024)
                
                if self.applayCorrections:
                    img16 = self.applyDacCorrection(img)
                    img16 = self.process_frame_16bit(img16, 0)
                    non_processed_frames.append(img.copy())
                    frames.append(img16)
                else:
                    img16 = self.process_frame_16bit(img, 0)
                    non_processed_frames.append(img.copy())
                    frames.append(img16)
                    
                

            # Save all processed frames to HDF5
            if frames:
                self.processingH5.emit(output_h5)
                self.save_as_h5_16bit(frames, output_h5)
                if self.output_raw and frames:
                    raw_path = os.path.join(self.output_folder, self.output_name + "-bitPacked.raw")
                    self.save_raw_without_chunk_swap(non_processed_frames, raw_path)

                self.finished.emit(output_h5)
            self.lock.emit(True)
        except Exception as e:
            self.errorOccurred.emit(str(e))

    def is_video_file(self, filename: str) -> bool:
        ext = os.path.splitext(filename)[1].lower()
        return ext in [".mp4", ".avi", ".mov", ".mkv", ".wmv", ".m4v"]


    def save_as_h5_16bit(self, frames, filename, prefix="frame"):
        # --- normalize to a list of 2D arrays ---
        if isinstance(frames, np.ndarray):
            if frames.ndim == 2:
                frames_to_save = [frames]
            elif frames.ndim == 3:
                frames_to_save = [frames[i] for i in range(frames.shape[0])]
            else:
                raise ValueError(f"Cannot interpret array with ndim={frames.ndim}")
        else:
            frames_to_save = list(frames)

        # --- load created_by from metaData.txt ---
        try:
            with open("metaData.txt", "r") as meta_file:
                created_by = meta_file.read().strip()
        except FileNotFoundError:
            created_by = "Unknown (metaData.txt not found)"

        # --- write them out ---
        with h5py.File(filename, "w") as f:
            for i, frame in enumerate(frames_to_save):
                name = f"{prefix}{i:06d}"
                dset = f.create_dataset(
                    name,
                    data=frame,
                    dtype="uint16",
                    compression="gzip"
                )
                dset.dims[0].label = "X"  # row
                dset.dims[1].label = "Y"  # column

            # --- add metadata ---
            f.attrs["created_by"] = created_by
            f.attrs["creation_time"] = datetime.now().isoformat()
            f.attrs["frame_count"] = len(frames_to_save)

            
    def load_16bit_grayscale_1024(self, img: np.ndarray):
        # Convert to grayscale
        if img.ndim == 3 and img.shape[2] >= 3:
            img = (cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                   if img.shape[2] == 3
                   else cv2.cvtColor(img, cv2.COLOR_BGRA2GRAY))
        # To uint16
        if img.dtype != np.uint16:
            img = (img.astype(np.uint16) * 257
                   if img.dtype == np.uint8
                   else img.astype(np.uint16))
        # Scale
        if self.scale_factor != 1.0:
            f = np.clip(img.astype(np.float32) * self.scale_factor, 0, 65535)
            img = np.rint(f).astype(np.uint16)
        # Replace
        if self.replace and self.old_val_to_replace is not None and self.new_val is not None:
            new_clamped = max(0, min(65535, self.new_val))
            img[img == self.old_val_to_replace] = new_clamped
        # Resize to 1024x1024
        if img.shape[:2] != (1024, 1024):
            img = cv2.resize(img, (1024, 1024), interpolation=cv2.INTER_AREA)
        return img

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



    def applyDacCorrection(self, frame: np.ndarray) -> np.ndarray:
        with open(self.correctionFilePath, 'r') as f:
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

    def stop(self):
        self.running = False
        self.wait()