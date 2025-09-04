This application is a PyQt6-based GUI tool for generating and previewing 16-bit grayscale image sequences and storing them in HDF5 format. It supports multiple rendering modes including:

- **Image/Video Frame Processing**
- **Marching Grid Animation**
- **Geometric Shape Animation**
- **Frame Numbering**
- **Ramping Brightness Grid**

Each output mode can optionally apply DAC (Digital-to-Analog Converter) correction to account for hardware nonlinearities.

---

## 🗂 Project Structure

| File                     | Description |
|--------------------------|-------------|
| `main.py`                | Main application entry point that wires the GUI logic, handles events, and dispatches workers. |
| `GUI.py`                 | PyQt6 UI layout file converted from `.ui` with `pyuic6`. Defines widgets and layouts. |
| `marchingGridGenerator.py` | Defines `MarchingGridWorker`, which renders animated grid patterns over time. |
| `NumberGen.py`           | Defines `NumberWorker`, which overlays incrementing numbers on frames. |
| `ShapeGen.py`            | Defines `ShapeWorker`, which renders user-defined animated shapes. |
| `RampingGridWorker.py`   | Defines `RampingGridWorker`, which generates frames with gradually increasing or decreasing brightness. |
| `videoProcess.py`        | Defines `RenderWorker`, which processes image or video files into HDF5. |
| `PreviewWorker.py`       | Loads and parses HDF5 files in the background, used by the preview system. |
| `PreviewWindow.py`       | A dialog window for visualizing HDF5-rendered sequences using Matplotlib. |

---

## 🧠 Core Features

### 1. Render from Image or Video
- Processes input into 1024×1024 grayscale frames.
- Supports pixel value replacement and DAC correction.
- Outputs `.h5` file with metadata.

### 2. Marching Grid Generator
- Renders animated grid of bright points in a defined region.
- Supports distortion points, blank preframes, and DAC correction.

### 3. Animated Shape Renderer
- Renders moving and spinning shapes (square, line, rhombus, triangle).
- Full control of brightness, position, rotation, etc.

### 4. Number Frame Generator
- Centers incrementing numbers in a defined window.
- Dynamically sizes font to fit and supports DAC correction.

### 5. Ramping Grid Generator
- Builds frames with ramping brightness across blocks.
- Fully configurable step size, brightness range, spacing, and correction.

### 6. HDF5 Previewer
- Loads and streams `.h5` frames.
- Playback, seeking, and metadata display with Matplotlib.

---

## ⚙ Usage Instructions

1. **Run** `python main.py` (or use the compiled executable).
2. **Select** a tab for the desired rendering operation.
3. **Configure** parameters, input, and output paths.
4. **Click** render and wait for completion.
5. **Preview** output files using the built-in viewer.

---

## 🛠 Build Instructions

To package using PyInstaller:

```bash
pyinstaller --onefile --add-data "CDSLOGObackRoundRemoved.png;." --add-data "qustionmarkIcon.png;." --icon=CDSLOGObackRoundRemoved.ico main.py
```

---

## 📝 HDF5 Metadata

Each `.h5` file includes:

- `created_by`: generator name (e.g., `CDSImageRenderer(FP_v1.5)`)
- `creation_time`: ISO 8601 timestamp
- `frame_count`: number of frames saved

---

## ✅ Requirements

- Python 3.8+
- PyQt6
- numpy
- h5py
- opencv-python
- matplotlib
- pillow
- pandas

