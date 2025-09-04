import numpy as np
import os
import h5py
from PyQt6.QtCore import QThread, pyqtSignal
from PIL import Image, ImageDraw, ImageFont
import json
from datetime import datetime
class NumberWorker(QThread):
    finished = pyqtSignal(str)       
    errorOccurred = pyqtSignal(str)  
    progressChanged = pyqtSignal(int)
    numbering = pyqtSignal(bool)     
    processingH5 = pyqtSignal(str)
    def __init__(
            self,
            output_name: str,
            output_folder: str,
            FrameAmount: int,
            blankFrames: int,
            FrameX: int,
            FrameY: int,
            FramePosX: int,
            FramePosY: int,
            NumberBrightness: int,
            Backround: int,
            applayCorrections: bool,
            output_raw: bool,
            correctionFilePath: str = None,
            parent=None
    ):
        super().__init__(parent)
        self.running = True
        self.output_name = output_name
        self.output_folder = output_folder
        self.FrameAmount = FrameAmount
        self.blankFrames = blankFrames
        self.FrameX = FrameX
        self.FrameY = FrameY
        self.FramePosX = FramePosX
        self.FramePosY = FramePosY
        self.NumberBrightness = NumberBrightness
        self.Backround = Backround
        self.applayCorrections = applayCorrections
        self.correctionFilePath = correctionFilePath
        self.output_raw = output_raw
    
    def run(self):
        try:
            # Setup
            frame_w, frame_h = 1024, 1024
            win_w, win_h = self.FrameX, self.FrameY
            win_x, win_y = self.FramePosX, self.FramePosY
            if win_x + win_w > frame_w or win_y + win_h > frame_h:
                raise IOError("Window exceeds frame bounds")

            # Prepare blank frame
            blank = np.full((frame_h, frame_w), self.Backround, dtype=np.uint16)
            blank_p = self.process_frame_16bit(blank.copy(), 0)

            non_processed = []
            processed = []
            self.numbering.emit(False)

            # Insert blank frames
            for _ in range(self.blankFrames):
                non_processed.append(blank.copy())
                processed.append(blank_p)

            # Determine font size to fit largest number
            max_num = self.FrameAmount - 1
            text = str(max_num)
            try:
                font_path = "arial.ttf"
                dummy = Image.new("L", (win_w, win_h))
                dummy_draw = ImageDraw.Draw(dummy)
                low, high, best = 1, win_h, 1
                while low <= high:
                    mid = (low + high) // 2
                    font = ImageFont.truetype(font_path, mid)
                    bbox = dummy_draw.textbbox((0, 0), text, font=font)
                    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
                    if tw <= win_w and th <= win_h:
                        best = mid
                        low = mid + 1
                    else:
                        high = mid - 1
                font = ImageFont.truetype(font_path, best)
            except Exception:
                font = ImageFont.load_default()

            # Number frames
            for i in range(self.FrameAmount):
                frame = blank.copy()
                mask = Image.new("L", (win_w, win_h), 0)
                draw = ImageDraw.Draw(mask)
                txt = str(i)
                bbox2 = draw.textbbox((0, 0), txt, font=font)
                w, h = bbox2[2] - bbox2[0], bbox2[3] - bbox2[1]
                x0 = (win_w - w) // 2
                y0 = (win_h - h) // 2
                draw.text((x0, y0), txt, fill=255, font=font)
                m = np.array(mask)
                sub = frame[win_y:win_y+win_h, win_x:win_x+win_w]
                sub[m > 0] = self.NumberBrightness
                if self.applayCorrections:
                    corr_frame = self.applyDacCorrection(frame)
                    non_processed.append(corr_frame.copy())
                    proc = self.process_frame_16bit(corr_frame, i)
                    processed.append(proc)
                    self.progressChanged.emit(i)
                else:
                    non_processed.append(frame.copy())
                    proc = self.process_frame_16bit(frame, i)
                    processed.append(proc)
                    self.progressChanged.emit(i)
                        
                


            # Stack and save
            non_stack = np.stack(non_processed, axis=0)
            proc_stack = np.stack(processed, axis=0)
            os.makedirs(self.output_folder, exist_ok=True)
            self.processingH5.emit(self.output_name + ".h5")
            if self.output_raw:
                raw_path = os.path.join(self.output_folder, self.output_name + "-bitPacked.raw")
                self.save_raw_without_chunk_swap(non_stack, raw_path)
            out_main = os.path.join(self.output_folder, self.output_name + "-BitPacked" +".h5")
            out_non = os.path.join(self.output_folder, self.output_name + "-nonBitPacked.h5")
            self.save_as_h5_16bit(proc_stack, out_main, prefix="frame")
            self.save_as_h5_16bit(non_stack, out_non, prefix="frame")

            self.finished.emit(out_main)
            self.numbering.emit(True)

        except Exception as e:
            self.errorOccurred.emit(str(e))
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

    def process_frame_no_chunk_swap(self, frame: np.ndarray) -> np.ndarray:
        """
        Processes a 1024x1024 frame without the initial 8-row chunk swap,
        but includes bitpack, PDP-reorder, PDP-reshuffle, and transpose.
        Returns a (512, 2048) result.
        """
        assert frame.shape == (1024, 1024)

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
        return packed.T

            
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