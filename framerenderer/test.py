import h5py

# <<<--- Edit these two paths to your .h5 files --->
FILE_A = "C:\\Users\\lawra\\Downloads\\oldPackBitpack-BitPacked.h5"
FILE_B = "C:\\Users\\lawra\\Downloads\\simplifyed pack function-BitPacked.h5"
PREFIX = "frame"   # prefix used when saving (default "frame")

def main():
    mismatches_total = 0

    with h5py.File(FILE_A, "r") as hA, h5py.File(FILE_B, "r") as hB:
        # assume per-frame datasets: frame000000, frame000001, ...
        frames_a = sorted([k for k in hA.keys() if k.startswith(PREFIX)])
        frames_b = sorted([k for k in hB.keys() if k.startswith(PREFIX)])

        if len(frames_a) != len(frames_b):
            print("Frame count mismatch")
            return

        for fi, (fa, fb) in enumerate(zip(frames_a, frames_b)):
            a = hA[fa][...]
            b = hB[fb][...]
            if a.shape != b.shape:
                print(f"Shape mismatch at frame {fi}")
                return

            mismatches_frame = 0
            # double for-loop over every pixel
            for i in range(a.shape[0]):
                for j in range(a.shape[1]):
                    if a[i, j] != b[i, j]:
                        mismatches_frame += 1

            mismatches_total += mismatches_frame
            print(f"Frame {fi}: mismatched_pixels={mismatches_frame}")

    print(f"\nTOTAL mismatched_pixels: {mismatches_total}")

if __name__ == "__main__":
    main()
