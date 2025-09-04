import numpy as np
import os
import h5py
from PIL import Image, ImageDraw, ImageFont
from datetime import datetime

# ─── Global Parameters ───────────────────────────────────────────────────────────
OUTPUT_FOLDER = "output"
OUTPUT_NAME = "numberVideo_9kDac_0_100_8Riwcrisscross"
FRAME_AMOUNT = 100
BLANK_FRAMES = 5
FRAME_X = 1024
FRAME_Y = 128
FRAME_POS_X = 0
FRAME_POS_Y = 0
NUMBER_BRIGHTNESS = 9000
BACKGROUND = 0

# ─── Save Function ───────────────────────────────────────────────────────────────
def save_as_h5_16bit(frames, filename, prefix="frame"):
    with h5py.File(filename, "w") as f:
        for i, frame in enumerate(frames):
            name = f"{prefix}{i:06d}"
            dset = f.create_dataset(name, data=frame, dtype="uint16", compression="gzip")
            dset.dims[0].label = "X"
            dset.dims[1].label = "Y"
        f.attrs["created_by"] = "CDSImageRenderer(Standalone)"
        f.attrs["creation_time"] = datetime.now().isoformat()
        f.attrs["frame_count"] = len(frames)

# ─── Frame Bitpacking + Reordering ──────────────────────────────────────────────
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




# ─── Main Generator ─────────────────────────────────────────────────────────────
def generate_number_frames():
    frame_w, frame_h = 1024, 1024
    win_w, win_h = FRAME_X, FRAME_Y
    win_x, win_y = FRAME_POS_X, FRAME_POS_Y

    blank = np.full((frame_h, frame_w), BACKGROUND, dtype=np.uint16)
    blank_proc = process_frame_16bit(blank.copy())

    non_processed = []
    processed = []

    for _ in range(BLANK_FRAMES):
        non_processed.append(blank.copy())
        processed.append(blank_proc)

    # Determine font
    text = str(FRAME_AMOUNT - 1)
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

    for i in range(FRAME_AMOUNT):
        frame = blank.copy()
        mask = Image.new("L", (win_w, win_h), 0)
        draw = ImageDraw.Draw(mask)
        txt = str(i)
        bbox = draw.textbbox((0, 0), txt, font=font)
        w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        x0 = (win_w - w) // 2
        y0 = (win_h - h) // 2
        draw.text((x0, y0), txt, fill=255, font=font)
        m = np.array(mask)

        frame[win_y:win_y+win_h, win_x:win_x+win_w][m > 0] = NUMBER_BRIGHTNESS
        non_processed.append(frame.copy())
        processed.append(process_frame_16bit(frame))

    return processed, non_processed

# ─── Main Execution ─────────────────────────────────────────────────────────────
def main():
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    bitpacked, nonbitpacked = generate_number_frames()
    save_as_h5_16bit(bitpacked, os.path.join(OUTPUT_FOLDER, OUTPUT_NAME + "-BitPacked.h5"))
    save_as_h5_16bit(nonbitpacked, os.path.join(OUTPUT_FOLDER, OUTPUT_NAME + "-nonBitPacked.h5"))
    print("Number frames generated.")

if __name__ == "__main__":
    main()
