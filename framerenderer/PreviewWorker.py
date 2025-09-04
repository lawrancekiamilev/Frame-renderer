import re
import h5py
import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal

class PreviewWorker(QThread):
    progressChanged = pyqtSignal(int, int)
    framesLoaded    = pyqtSignal(list)
    errorOccurred   = pyqtSignal(str)
    metadataFound   = pyqtSignal(dict)  # New signal for metadata

    def __init__(self, file_path: str, parent=None):
        super().__init__(parent)
        self.file_path = file_path
        self._running  = True

    def run(self):
        try:
            with h5py.File(self.file_path, 'r') as f:
                datasets = []

                def visitor(name, obj):
                    if isinstance(obj, h5py.Dataset):
                        datasets.append(name)

                f.visititems(visitor)

                def idx_from_name(n):
                    m = re.search(r'(\d+)$', n)
                    return int(m.group(1)) if m else 0

                datasets.sort(key=idx_from_name)
                total = len(datasets)
                frames = []

                for i, dset_name in enumerate(datasets, start=1):
                    if not self._running:
                        break
                    arr = f[dset_name][()]
                    frames.append(arr)
                    self.progressChanged.emit(i, total)

                if self._running:
                    self.framesLoaded.emit(frames)

                    # Emit metadata if available
                    metadata = {
                        "created_by": f.attrs.get("created_by", "Unknown"),
                        "creation_time": f.attrs.get("creation_time", "Unknown"),
                        "frame_count": f.attrs.get("frame_count", total)
                    }
                    self.metadataFound.emit(metadata)

        except Exception as e:
            self.errorOccurred.emit(str(e))

    def stop(self):
        self._running = False
        self.quit()
        self.wait()
