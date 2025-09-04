import numpy as np
import os
import h5py
from PyQt6.QtCore import QThread, pyqtSignal
import pandas as pd
import json
from datetime import datetime
class MarchingGridWorker(QThread):
    finished = pyqtSignal(str)       # Emits the output file path on success
    errorOccurred = pyqtSignal(str)  # Emits an error message
    progressChanged = pyqtSignal(int)
    marching = pyqtSignal(bool)
    proccesingH5 = pyqtSignal(str)
    def __init__(
            self,
            output_folder: str,
            output_name: str,
            FFFBrightness: int,   
            FrameAmount: int,
            FrameX: int,
            FrameY: int,
            FramePosX: int,
            FramePosY: int,
            MarchingPointsX: int,
            MarchingPointsY: int,
            PointBrightness: int,
            Backround: int,
            genDisPoints: bool,
            renderFFTwice: bool,
            blankFrameAmount: int,
            applayCorrections: bool,
            output_raw: bool = True,
            correctionFilePath: str = None,
            distortionpointFile: str = None,
            distortionpointBrightness: int = None,
            parent=None
    ):
        super().__init__(parent)
        self.running = True
        self.output_folder = output_folder
        self.output_name = output_name
        self.ff_brightness = FFFBrightness
        self.FrameAmount = FrameAmount
        self.FrameX = FrameX
        self.FrameY = FrameY
        self.FramePosX = FramePosX
        self.FramePosY = FramePosY
        self.MarchingPointsX = MarchingPointsX
        self.MarchingPointsY = MarchingPointsY
        self.pointBrightness = PointBrightness
        self.Backround = Backround
        self.genDisPoints = genDisPoints
        self.renderFFTwice = renderFFTwice
        self.blankFrameAmount = blankFrameAmount
        self.applayCorrections = applayCorrections
        self.correctionFilePath = correctionFilePath
        self.distortionpointFile = distortionpointFile
        self.distortionpointBrightness = distortionpointBrightness
        self.output_raw = output_raw
        


    def run(self):
        
        try:
            # Define file names.
            nonProcessedName = self.output_name +"-nonBitPacked"
            nonProccedOutput = os.path.join(self.output_folder, nonProcessedName + ".h5")
            output_h5 = os.path.join(self.output_folder, self.output_name + "-BitPacked"+ ".h5")
            frame_width, frame_height = 1024, 1024

            # Window parameters.
            window_width, window_height = self.FrameX, self.FrameY
            win_x, win_y = self.FramePosX, self.FramePosY
            if win_x + window_width > frame_width or win_y + window_height > frame_height:
                raise IOError("Window exceeds frame bounds")

            # Determine grid dimensions using the marching spacing (each point’s spacing).
            cols = window_width // self.MarchingPointsX
            rows = window_height // self.MarchingPointsY
            base_positions = [
                (col * self.MarchingPointsX, row * self.MarchingPointsY)
                for row in range(rows)
                for col in range(cols)
            ]
            
            processed_frames = []
            non_processed_frames = []
            self.marching.emit(False)
            
            blank_frame = np.full((frame_height, frame_width), self.Backround, dtype=np.uint16)
            processed_blank = self.process_frame_16bit(blank_frame.copy(), 0)

  
            for _ in range(self.blankFrameAmount):
                non_processed_frames.append(blank_frame.copy())
                processed_frames.append(processed_blank)
                
            if self.genDisPoints:
                # Read distortion file. Use pd.read_csv if file extension is .csv, else try Excel.
                if self.distortionpointFile.lower().endswith('.csv'):
                    df_dist = pd.read_csv(self.distortionpointFile)
                else:
                    df_dist = pd.read_excel(self.distortionpointFile)
                
                # Ensure the necessary columns ("Row" and "Col") are present.
                if not {"Row", "Col"}.issubset(df_dist.columns):
                    raise ValueError("The distortion point file must contain 'Row' and 'Col' columns.")
                
                # For each distortion point, create and append a new frame.
                for _, point in df_dist.iterrows():
                    # Create a new frame from a blank template.
                    d_frame = blank_frame.copy()
                    
                    # Extract row (y) and column (x) positions (ensuring they are integers).
                    row_pos = int(point["Row"])
                    col_pos = int(point["Col"])
                    x = win_x + row_pos
                    y = win_y + col_pos
                    # Check that the coordinates fall within the frame bounds.
                    if 0 <= x < frame_height and 0 <= y < frame_width:
                        d_frame[x, y] = self.distortionpointBrightness
                    else:
                        # Optionally, you could skip the point or raise an error.
                        raise ValueError(f"Distortion point ({row_pos}, {col_pos}) is out of bounds.")
                    
                    # Append the distortion frame (for both non-processed and processed lists).
                    non_processed_frames.append(d_frame.copy())
                    processed_frames.append(self.process_frame_16bit(d_frame, 0))

            for frame_num in range(self.FrameAmount):
                frame = np.full((frame_height, frame_width), self.Backround, dtype=np.uint16)

                offset_x = frame_num % self.MarchingPointsX
                vertical_step = frame_num // self.MarchingPointsX

                # CHANGED: choose brightness for this frame
                pb = self.ff_brightness if (frame_num == 0) else self.pointBrightness

                for (bx, by) in base_positions:
                    x = win_x + bx + offset_x
                    y = win_y + by + vertical_step
                    if x < frame_width and y < frame_height:
                        frame[y, x] = pb

                if self.applayCorrections:
                    corr_frame = self.applyDacCorrection(frame)
                    non_processed_frames.append(corr_frame.copy())
                    processed = self.process_frame_16bit(corr_frame, frame_num)
                    processed_frames.append(processed)

                    # CHANGED: if repeating the first frame, regenerate it at NORMAL brightness
                    if frame_num == 0 and self.renderFFTwice:
                        rep = np.full((frame_height, frame_width), self.Backround, dtype=np.uint16)
                        for (bx, by) in base_positions:
                            x = win_x + bx + offset_x
                            y = win_y + by + vertical_step
                            if x < frame_width and y < frame_height:
                                rep[y, x] = self.pointBrightness  # normal brightness
                        rep_corr = self.applyDacCorrection(rep)
                        non_processed_frames.append(rep_corr.copy())
                        processed_frames.append(self.process_frame_16bit(rep_corr, frame_num))
                    self.progressChanged.emit(frame_num)
                else:
                    non_processed_frames.append(frame.copy())
                    processed = self.process_frame_16bit(frame, frame_num)
                    processed_frames.append(processed)

                    # CHANGED: regenerate repeated copy at NORMAL brightness
                    if frame_num == 0 and self.renderFFTwice:
                        rep = np.full((frame_height, frame_width), self.Backround, dtype=np.uint16)
                        for (bx, by) in base_positions:
                            x = win_x + bx + offset_x
                            y = win_y + by + vertical_step
                            if x < frame_width and y < frame_height:
                                rep[y, x] = self.pointBrightness  # normal brightness
                        non_processed_frames.append(rep.copy())
                        processed_frames.append(self.process_frame_16bit(rep, frame_num))
                    self.progressChanged.emit(frame_num)


                
            nonProcessedFrames = np.stack(non_processed_frames, axis=0)
            stacked_frames = np.stack(processed_frames, axis=0)
            if self.output_raw:
                raw_path = os.path.join(self.output_folder, self.output_name + "-bitPacked.raw")
                self.save_raw_without_chunk_swap(nonProcessedFrames, raw_path)

            os.makedirs(self.output_folder, exist_ok=True)
            self.proccesingH5.emit(self.output_name + "-BitPacked" + ".h5")
                    
            self.save_as_h5_16bit(stacked_frames, output_h5, prefix="frame")
            self.save_as_h5_16bit(nonProcessedFrames, nonProccedOutput, prefix="frame")
            

            self.finished.emit(output_h5)
            self.marching.emit(True)
            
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

    import numpy as np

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


                
    def stop(self):
        self.running = False
        self.wait()