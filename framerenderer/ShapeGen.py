import os
import cv2
import h5py
import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal
import json
from datetime import datetime
class ShapeWorker(QThread):
    finished = pyqtSignal(str)
    errorOccurred = pyqtSignal(str)
    currentFrame = pyqtSignal(int,int)
    processing = pyqtSignal(bool)
    proccesingH5 = pyqtSignal(str)

    def __init__(self, output_folder: str, output_name: str, shapes: list,backroundColor: int, generateMovie: bool, applayCorrections: bool, output_raw: bool, correctionFilePath: str = None, parent=None):
        super().__init__(parent)
        self.running = True
        self.output_folder = output_folder
        self.output_name = output_name  # e.g., "shapes.h5"
        self.backroundColor = backroundColor
        self.shapes = shapes  # list of shape strings as built from the UI
        self.generateMovie = generateMovie
        self.applayCorrections = applayCorrections
        self.correctionFilePath = correctionFilePath
        self.output_raw = output_raw
        
   
        

    def run(self):
        try:
            frame_width, frame_height = 1024, 1024
            blank_base = np.full((frame_height, frame_width), self.backroundColor, dtype=np.uint16)
            self.processing.emit(False)
            # If generateMovie is true, we generate an animation sequence.
            if self.generateMovie:
                # Parse the shapes into an animation configuration list.
                # Each shape string is expected to include the following tokens (colon-separated):
                #  0: ShapeType
                #  1: Brightness (int)
                #  2: "ShapeX,ShapeY" (the starting position)
                #  3: ShapeRotation (float)
                #  4: ShapeMod1 (float, e.g., length/height)
                #  5: ShapeMod2 (float, e.g., width)
                #  6: ShapeMod3 (float)
                #  7: ShapeMod4 (float)
                #  8: FilledShape (boolean as a string)
                #  9: SpinningShapeCheckBox (boolean as a string)
                # 10: "EndShapeX,EndShapeY" (the ending position)
                shape_anims = []
                global_total_frames = 0
                for shape_str in self.shapes:
                    tokens = shape_str.split(":")
                    if len(tokens) < 11:
                        continue  # Skip if missing required tokens.
                    shape_type = tokens[0].strip()
                    try:
                        brightness = int(tokens[1].strip())
                    except Exception:
                        brightness = 0
                    # Starting position
                    pos_tokens = tokens[2].split(",")
                    start_x = int(float(pos_tokens[0].strip()))
                    start_y = int(float(pos_tokens[1].strip()))
                    try:
                        init_rotation = float(tokens[3].strip())
                    except Exception:
                        init_rotation = 0.0
                    try:
                        mod1 = float(tokens[4].strip()) if tokens[4].strip() != "" else 0.0
                        mod2 = float(tokens[5].strip()) if tokens[5].strip() != "" else 0.0
                        mod3 = float(tokens[6].strip()) if tokens[6].strip() != "" else 0.0
                        mod4 = float(tokens[7].strip()) if tokens[7].strip() != "" else 0.0
                    except Exception:
                        mod1 = mod2 = mod3 = mod4 = 0.0
                    filled = tokens[8].strip().lower() in ['true', '1', 'yes']
                    spinning = tokens[9].strip().lower() in ['true', '1', 'yes']
                    # End position (for movement)
                    end_tokens = tokens[10].split(",")
                    end_x = int(float(end_tokens[0].strip()))
                    end_y = int(float(end_tokens[1].strip()))
                    
                    # Compute movement vector and Euclidean distance.
                    dx = end_x - start_x
                    dy = end_y - start_y
                    distance = np.sqrt(dx**2 + dy**2)
                    movement_frames = int(np.ceil(distance)) if distance > 0 else 0
                    
                    # Decide how many frames this shape will animate.
                    if movement_frames == 0:
                        shape_total_frames = 360 if spinning else 1
                    else:
                        shape_total_frames = max(360, movement_frames) if spinning else movement_frames

                    shape_anims.append({
                        'type': shape_type,
                        'brightness': brightness,
                        'start': (start_x, start_y),
                        'init_rotation': init_rotation,
                        'mod1': mod1,
                        'mod2': mod2,
                        'mod3': mod3,
                        'mod4': mod4,
                        'filled': filled,
                        'spinning': spinning,
                        'end': (end_x, end_y),
                        'dx': dx,
                        'dy': dy,
                        'distance': distance,
                        'movement_frames': movement_frames,
                        'total_frames': shape_total_frames
                    })
                    global_total_frames = max(global_total_frames, shape_total_frames)
                
                # Prepare lists to hold the movie’s non-processed and processed frames.
                non_processed_frames = []
                processed_frames = []
                
                # For each frame in the movie:
                for frame_idx in range(global_total_frames):
                    frame = blank_base.copy()
                    # Draw each shape in its current state.
                    for anim in shape_anims:
                        s_x, s_y = anim['start']
                        dx = anim['dx']
                        dy = anim['dy']
                        distance = anim['distance']
                        
                        if anim['movement_frames'] > 0:
                            # Compute how many pixels into the move we are.
                            step = min(frame_idx, anim['movement_frames'])
                            # Compute the fraction of the movement completed.
                            fraction = step / distance if distance > 0 else 0
                            # Linear interpolation along the line.
                            current_x = int(round(s_x + dx * fraction))
                            current_y = int(round(s_y + dy * fraction))
                        else:
                            current_x, current_y = s_x, s_y
                        
                        # Determine current rotation.
                        if anim['spinning']:
                            current_rotation = anim['init_rotation'] + frame_idx  # one degree per frame
                        else:
                            current_rotation = anim['init_rotation']
                        
                        # Create a mask for the current shape.
                        shape_mask = np.zeros((frame_height, frame_width), dtype=np.uint16)
                        
                        # --- Draw the shape based on its type (using current_x, current_y, current_rotation) ---
                        if anim['type'] == "Line":
                            angle_rad = np.deg2rad(current_rotation)
                            half_length = anim['mod1'] / 2.0
                            pt1 = (int(current_x - half_length * np.cos(angle_rad)),
                                   int(current_y - half_length * np.sin(angle_rad)))
                            pt2 = (int(current_x + half_length * np.cos(angle_rad)),
                                   int(current_y + half_length * np.sin(angle_rad)))
                            thickness = int(anim['mod2']) if anim['mod2'] > 0 else 1
                            cv2.line(shape_mask, pt1, pt2, anim['brightness'], thickness=thickness)
                        elif anim['type'] == "Square":
                            half_w = anim['mod2'] / 2.0
                            half_h = anim['mod1'] / 2.0
                            # Define corners relative to center.
                            pts = np.array([
                                [current_x - half_w, current_y - half_h],
                                [current_x + half_w, current_y - half_h],
                                [current_x + half_w, current_y + half_h],
                                [current_x - half_w, current_y + half_h]
                            ], dtype=np.float32)
                            # Always apply rotation (using current_rotation, which is dynamic when spinning is on)
                            M = cv2.getRotationMatrix2D((current_x, current_y), current_rotation, 1.0)
                            pts = cv2.transform(np.array([pts]), M)[0].astype(np.int32)
                            if anim['filled']:
                                cv2.fillPoly(shape_mask, [pts], anim['brightness'])
                                cv2.polylines(shape_mask, [pts], isClosed=True, color=anim['brightness'], thickness=1)
                            else:
                                cv2.polylines(shape_mask, [pts], isClosed=True, color=anim['brightness'], thickness=int(anim['mod3']))

                        elif anim['type'] == "Rhombus":
                            half_h = anim['mod1'] / 2.0
                            half_w = anim['mod2'] / 2.0
                            pts = np.array([
                                [current_x, int(current_y - half_h)],
                                [int(current_x + half_w), current_y],
                                [current_x, int(current_y + half_h)],
                                [int(current_x - half_w), current_y]
                            ], dtype=np.float32)
                            M = cv2.getRotationMatrix2D((current_x, current_y), current_rotation, 1.0)
                            pts = cv2.transform(np.array([pts]), M)[0].astype(np.int32)
                            if anim['filled']:
                                cv2.fillPoly(shape_mask, [pts], anim['brightness'])
                                cv2.polylines(shape_mask, [pts], isClosed=True, color=anim['brightness'], thickness=1)
                            else:
                                cv2.polylines(shape_mask, [pts], isClosed=True, color=anim['brightness'], thickness=int(anim['mod4']))
                        elif anim['type'] == "Right Triangle":
                            width = anim['mod2']
                            height = anim['mod1']
                            # Compute triangle vertices so that the centroid is at (current_x, current_y).
                            rx = current_x - width / 3.0
                            ry = current_y - height / 3.0
                            A = (rx, ry)
                            B = (rx, ry + height)
                            C = (rx + width, ry)
                            pts = np.array([A, B, C], dtype=np.float32)
                            # Apply rotation transformation.
                            M = cv2.getRotationMatrix2D((current_x, current_y), current_rotation, 1.0)
                            pts = cv2.transform(np.array([pts]), M)[0].astype(np.int32)
                            if anim['filled']:
                                cv2.fillPoly(shape_mask, [pts], anim['brightness'])
                                cv2.polylines(shape_mask, [pts], isClosed=True, color=anim['brightness'], thickness=1)
                            else:
                                cv2.polylines(shape_mask, [pts], isClosed=True, color=anim['brightness'], thickness=int(anim['mod3']))

                        elif anim['type'] in ["Equilateral Trigangle"]:
                            side = anim['mod1']
                            h = side * np.sin(np.deg2rad(60))
                            # Compute vertices so that (current_x, current_y) is the centered position.
                            pt1 = (current_x, current_y - 2 * h / 3)
                            pt2 = (current_x - side / 2, current_y + h / 3)
                            pt3 = (current_x + side / 2, current_y + h / 3)
                            pts = np.array([pt1, pt2, pt3], dtype=np.float32)
                            # Apply rotation.
                            M = cv2.getRotationMatrix2D((current_x, current_y), current_rotation, 1.0)
                            pts = cv2.transform(np.array([pts]), M)[0].astype(np.int32)
                            if anim['filled']:
                                cv2.fillPoly(shape_mask, [pts], anim['brightness'])
                                cv2.polylines(shape_mask, [pts], isClosed=True, color=anim['brightness'], thickness=1)
                            else:
                                cv2.polylines(shape_mask, [pts], isClosed=True, color=anim['brightness'], thickness=int(anim['mod2']))

                        elif anim['type'] == "Ellipse":
                            center = (current_x, current_y)
                            axes = (int(anim['mod1']), int(anim['mod2']))
                            if anim['filled']:
                                cv2.ellipse(shape_mask, center, axes, current_rotation, 0, 360, anim['brightness'], thickness=-1)
                                cv2.ellipse(shape_mask, center, axes, current_rotation, 0, 360, anim['brightness'], thickness=1)
                            else:
                                thickness = int(anim['mod3']) if anim['mod3'] > 0 else 1
                                cv2.ellipse(shape_mask, center, axes, current_rotation, 0, 360, anim['brightness'], thickness=thickness)
                        elif anim['type'] == "Star":
                            num_points = int(anim['mod3']) if anim['mod3'] > 0 else 5
                            pts = []
                            angle = np.deg2rad(-90 + current_rotation)
                            step = np.pi / num_points
                            for i in range(num_points * 2):
                                r = anim['mod1'] if i % 2 == 0 else anim['mod2']
                                xi = current_x + r * np.cos(angle)
                                yi = current_y + r * np.sin(angle)
                                pts.append([int(xi), int(yi)])
                                angle += step
                            pts = np.array(pts, np.int32).reshape((-1, 1, 2))
                            if anim['filled']:
                                cv2.fillPoly(shape_mask, [pts], anim['brightness'])
                                cv2.polylines(shape_mask, [pts], isClosed=True, color=anim['brightness'], thickness=1)
                            else:
                                cv2.polylines(shape_mask, [pts], isClosed=True, color=anim['brightness'], thickness=int(anim['mod4']))
                        else:
                            continue
                        
                        # Composite this shape mask with the current frame using maximum intensity.
                        frame = np.maximum(frame, shape_mask)
                    
                    # Append the frame (both non-processed and processed).
                    if self.applayCorrections:
                        corr_frame = self.applyDacCorrection(frame)
                        non_processed_frames.append(corr_frame.copy())
                        processed_frames.append(self.process_frame_16bit(corr_frame, frame_idx))
                        self.currentFrame.emit(frame_idx,global_total_frames)
                    else:
                        non_processed_frames.append(frame.copy())
                        processed_frames.append(self.process_frame_16bit(frame, frame_idx))
                        self.currentFrame.emit(frame_idx,global_total_frames)
                        
                    
                
                # Save the movie frames into HDF5 files.
                os.makedirs(self.output_folder, exist_ok=True)
                self.proccesingH5.emit(self.output_name + ".h5")
                if self.output_raw:
                    raw_path = os.path.join(self.output_folder, self.output_name + "-bitPacked.raw")
                    self.save_raw_without_chunk_swap(non_processed_frames, raw_path)

                nonPackedPath = os.path.join(self.output_folder,  self.output_name + "-nonBitPacked-"+".h5")
                file_path = os.path.join(self.output_folder, self.output_name + "-BitPacked" + ".h5")
                self.save_as_h5_16bit(non_processed_frames, nonPackedPath, prefix="frame")
                self.save_as_h5_16bit(processed_frames, file_path, prefix="frame")
                self.processing.emit(True)
                self.finished.emit(file_path)
            
            else:
                # Static image generation (non-movie) using the original drawing logic.
                output_img = blank_base.copy()
                for shape_str in self.shapes:
                    tokens = shape_str.split(":")
                    if len(tokens) < 9:
                        continue  # Skip if missing info

                    shape_type = tokens[0].strip()
                    try:
                        brightness = int(tokens[1].strip())
                    except Exception:
                        brightness = 0

                    try:
                        pos_tokens = tokens[2].split(",")
                        x = int(float(pos_tokens[0].strip()))
                        y = int(float(pos_tokens[1].strip()))
                    except Exception:
                        x, y = 0, 0

                    try:
                        rotation = float(tokens[3].strip())
                    except Exception:
                        rotation = 0.0

                    try:
                        mod1 = float(tokens[4].strip()) if tokens[4].strip() != "" else 0.0
                        mod2 = float(tokens[5].strip()) if tokens[5].strip() != "" else 0.0
                        mod3 = float(tokens[6].strip()) if tokens[6].strip() != "" else 0.0
                        mod4 = float(tokens[7].strip()) if tokens[7].strip() != "" else 0.0
                    except Exception:
                        mod1 = mod2 = mod3 = mod4 = 0.0

                    filled = tokens[8].strip().lower() in ['true', '1', 'yes']

                    shape_mask = np.zeros((frame_height, frame_width), dtype=np.uint16)
                    if shape_type == "Line":
                        angle_rad = np.deg2rad(rotation)
                        half_length = mod1 / 2.0
                        pt1 = (int(x - half_length * np.cos(angle_rad)),
                               int(y - half_length * np.sin(angle_rad)))
                        pt2 = (int(x + half_length * np.cos(angle_rad)),
                               int(y + half_length * np.sin(angle_rad)))
                        thickness = int(mod2) if mod2 > 0 else 1
                        cv2.line(shape_mask, pt1, pt2, brightness, thickness=thickness)
                    elif shape_type == "Square":
                        half_w = mod2 / 2.0  # Horizontal
                        half_h = mod1 / 2.0  # Vertical

                        x0 = int(x - half_w)
                        y0 = int(y - half_h)
                        x1 = int(x + half_w)
                        y1 = int(y + half_h)

                        # Clamp to image bounds
                        x0 = max(0, min(1023, x0))
                        y0 = max(0, min(1023, y0))
                        x1 = max(0, min(1023, x1))
                        y1 = max(0, min(1023, y1))

                        top_left = (x0, y0)
                        bottom_right = (x1, y1)

                        if filled:
                            cv2.rectangle(shape_mask, top_left, bottom_right, brightness, thickness=-1)
                            cv2.rectangle(shape_mask, top_left, bottom_right, brightness, thickness=1)  # Optional outline
                        else:
                            thickness = int(mod3) if mod3 > 0 else 1
                            cv2.rectangle(shape_mask, top_left, bottom_right, brightness, thickness=thickness)

                    elif shape_type == "Rhombus":
                        half_h = mod1 / 2.0
                        half_w = mod2 / 2.0
                        pts = np.array([
                            [x, int(y - half_h)],
                            [int(x + half_w), y],
                            [x, int(y + half_h)],
                            [int(x - half_w), y]
                        ], dtype=np.float32)
                        M = cv2.getRotationMatrix2D((x, y), rotation, 1.0)
                        pts = cv2.transform(np.array([pts]), M)[0].astype(np.int32)
                        if filled:
                            cv2.fillPoly(shape_mask, [pts], brightness)
                            cv2.polylines(shape_mask, [pts], isClosed=True, color=brightness, thickness=1)
                        else:
                            cv2.polylines(shape_mask, [pts], isClosed=True, color=brightness, thickness=int(mod4))
                    elif shape_type == "Right Triangle":
                        width = mod2
                        height = mod1
                        rx = x - width / 3.0
                        ry = y - height / 3.0
                        A = (int(rx), int(ry))
                        B = (int(rx), int(ry + height))
                        C = (int(rx + width), int(ry))
                        pts = np.array([A, B, C], np.int32)
                        if filled:
                            cv2.fillPoly(shape_mask, [pts], brightness)
                            cv2.polylines(shape_mask, [pts], isClosed=True, color=brightness, thickness=1)
                        else:
                            cv2.polylines(shape_mask, [pts], isClosed=True, color=brightness, thickness=int(mod3))
                    elif shape_type in ["Equilateral Trigangle"]:
                        side = mod1
                        h = side * np.sin(np.deg2rad(60))
                        pt1 = (int(x), int(y - 2 * h / 3))
                        pt2 = (int(x - side / 2), int(y + h / 3))
                        pt3 = (int(x + side / 2), int(y + h / 3))
                        pts = np.array([pt1, pt2, pt3], np.int32)
                        if filled:
                            cv2.fillPoly(shape_mask, [pts], brightness)
                            cv2.polylines(shape_mask, [pts], isClosed=True, color=brightness, thickness=1)
                        else:
                            cv2.polylines(shape_mask, [pts], isClosed=True, color=brightness, thickness=int(mod2))
                    elif shape_type == "Circle":
                        center = (x, y)
                        radius = int(mod1)
                        if filled:
                            cv2.circle(shape_mask, center, radius, brightness, thickness=-1)
                            cv2.circle(shape_mask, center, radius, brightness, thickness=1)
                        else:
                            thickness = int(mod2) if mod2 > 0 else 1
                            cv2.circle(shape_mask, center, radius, brightness, thickness=thickness)
                    elif shape_type == "Ellipse":
                        center = (x, y)
                        axes = (int(mod1), int(mod2))
                        if filled:
                            cv2.ellipse(shape_mask, center, axes, rotation, 0, 360, brightness, thickness=-1)
                            cv2.ellipse(shape_mask, center, axes, rotation, 0, 360, brightness, thickness=1)
                        else:
                            thickness = int(mod3) if mod3 > 0 else 1
                            cv2.ellipse(shape_mask, center, axes, rotation, 0, 360, brightness, thickness=thickness)
                    elif shape_type == "Star":
                        num_points = int(mod3) if mod3 > 0 else 5
                        pts = []
                        angle = np.deg2rad(-90)
                        step = np.pi / num_points
                        for i in range(num_points * 2):
                            r = mod1 if i % 2 == 0 else mod2
                            xi = x + r * np.cos(angle)
                            yi = y + r * np.sin(angle)
                            pts.append([int(xi), int(yi)])
                            angle += step
                        pts = np.array(pts, np.int32).reshape((-1, 1, 2))
                        if filled:
                            cv2.fillPoly(shape_mask, [pts], brightness)
                            cv2.polylines(shape_mask, [pts], isClosed=True, color=brightness, thickness=1)
                        else:
                            cv2.polylines(shape_mask, [pts], isClosed=True, color=brightness, thickness=int(mod4))
                    else:
                        continue
                    
                    output_img = np.maximum(output_img, shape_mask)
                if self.applayCorrections:
                    corr_frame = self.applyDacCorrection(output_img)
                    processed_img = self.process_frame_16bit(corr_frame, 0)
                else:
                    processed_img = self.process_frame_16bit(output_img, 0)
                os.makedirs(self.output_folder, exist_ok=True)
                self.proccesingH5.emit(self.output_name + ".h5")    
                if self.output_raw:
                    raw_path = os.path.join(self.output_folder, self.output_name + "-bitPacked.raw")
                    self.save_raw_without_chunk_swap([output_img], raw_path)


                nonPackedPath = os.path.join(self.output_folder,  self.output_name + "-nonBitPacked-"+".h5")
                file_path = os.path.join(self.output_folder, self.output_name + "-BitPacked" + ".h5")
                self.save_as_h5_16bit(output_img, nonPackedPath, prefix="frame")
                self.save_as_h5_16bit(processed_img, file_path, prefix="frame")
                self.finished.emit(file_path)
                self.processing.emit(True)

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

