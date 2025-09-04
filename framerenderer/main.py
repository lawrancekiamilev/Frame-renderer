import sys
import os
from PyQt6 import QtWidgets, QtCore
from GUI import Ui_MainWindow
from videoProcess import RenderWorker
from marchingGridGenerator import MarchingGridWorker
from ShapeGen import ShapeWorker
from PreviewWorker import PreviewWorker
from PreviewWindow import PreviewWindow
from NumberGen import NumberWorker
import h5py
from RampingGridWorker import RampingGridWorker

#pyinstaller --onefile --add-data "CDSLOGObackRoundRemoved.png;." --add-data "qustionmarkIcon.png;." --add-data "metaData.txt;." --icon=CDSLOGObackRoundRemoved.ico main.py
""" import os
import sys

def resource_path(relative_path):
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except AttributeError:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path) 
    
    resource_path("CDSLOGObackRoundRemoved.png")"""

class MainApp(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.renderWorker = None
        self.marchingWroker = None
        self.shapeWorker = None
        self.previewWorker = None 
        self.previewWindow = None
        self.NumberGenWorker = None
        self.rampingWorker = None
        self.setup_connections()
        self.setup_tooltips() 
        self.setupShapeBox()
        self.toggle_replace_controls(False)
        self.toggleDistortionPoint(False)
        self.shapeMovieToggle(False)
    def setup_connections(self):
        self.ui.RenderFilePath.clicked.connect(self.RenderFileClick)
        self.ui.SaveFilePath.clicked.connect(self.savePathClick)
        self.ui.RenderButton.clicked.connect(self.renderImage)
        self.ui.ValueReplace.toggled.connect(self.toggle_replace_controls)
        self.ui.MarchingGridSaveFilePath.clicked.connect(self.marchingGridfileClick)
        self.ui.RenderMarchingGrid.clicked.connect(self.RenderMarchingGrid)
        self.ui.AddShape.clicked.connect(self.AddShapeClicked)
        self.ui.RemoveShape.clicked.connect(self.RemoveShapeClicked)
        self.ui.ShapeSaveFile.clicked.connect(self.ShapeFileClicked)
        self.ui.RenderShape.clicked.connect(self.RenderShapeClicked)
        self.ui.PreviewFilePath_2.clicked.connect(self.previewFileClicked)
        self.ui.PlayVideoButton.clicked.connect(self.playVideoClicked)
        self.ui.DistortionPointCheckbox.toggled.connect(self.toggleDistortionPoint)
        self.ui.ShapeMovieCheckBox.toggled.connect(self.shapeMovieToggle)
        self.ui.DistortionpointPath.clicked.connect(self.disPointPath)
        self.ui.NumberSaveFile.clicked.connect(self.saveNumberPathClick)
        self.ui.RenderNumber.clicked.connect(self.RenderNumberFrames)
        self.ui.DacCorrectionC.toggled.connect(self.DacCorrectionCToggled)
        self.ui.DacCorrectionMG.toggled.connect(self.DacCorrectionMGToggled)
        self.ui.DacCorrectionSG.toggled.connect(self.DacCorrectionSGToggled)
        self.ui.DacCorrectionNG.toggled.connect(self.DacCorrectionNGToggled)
        self.ui.CorrectionPathC.clicked.connect(self.CorrectionPathC)
        self.ui.CorrectionPathMG.clicked.connect(self.CorrectionPathMG)
        self.ui.CorrectionPathSG.clicked.connect(self.CorrectionPathSG)
        self.ui.CorrectionPathNG.clicked.connect(self.CorrectionPathNG)
        self.ui.RGSaveFilePath.clicked.connect(self.RampingGridSavePathClick)
        self.ui.CorrectionPathRG.clicked.connect(self.RampingGridCorrectionPathClick)
        self.ui.RenderRG.clicked.connect(self.RenderRampingGrid)
        self.ui.DacCorrectionRG.toggled.connect(self.on_dac_correction_toggled)
        self.ui.MGReapatFirstFrame.toggled.connect(self.toggleMGFFBrightness)


    def on_dac_correction_toggled(self, checked: bool):
        self.ui.CorrectionPathRG.setEnabled(checked)
    def DacCorrectionCToggled(self, checked: bool):
        self.ui.CorrectionPathC.setEnabled(checked)
    def DacCorrectionMGToggled(self, checked: bool):
        self.ui.CorrectionPathMG.setEnabled(checked)
    def DacCorrectionSGToggled(self, checked: bool):
        self.ui.CorrectionPathSG.setEnabled(checked)
    def DacCorrectionNGToggled(self, checked: bool):
        self.ui.CorrectionPathNG.setEnabled(checked)
        
        
    def CorrectionPathC(self):
        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Select .JSON correction File","",".JSON l Files (*.json)"
        )
        if file_path:
            self.ui.CorrectionFilePathC.setText(file_path)
    def CorrectionPathMG(self):
        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Select .JSON correction File","",".JSON l Files (*.json)"
        )
        if file_path:
            self.ui.CorrectionFilePathMG.setText(file_path)
    def CorrectionPathSG(self):
        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Select .JSON correction File","",".JSON l Files (*.json)"
        )
        if file_path:
            self.ui.CorrectionFilePathSG.setText(file_path)
    def CorrectionPathNG(self):
        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Select .JSON correction File","",".JSON l Files (*.json)"
        )
        if file_path:
            self.ui.CorrectionFilePathNG.setText(file_path)
            
    def setup_tooltips(self):
        self.ui.MarchingGridBlankFrameQuestion.setToolTip(
            "Amount of blank frames before the grid starts"
            "Framse will be the brightness value of background brightness"
        )
        # Detailed tooltip for Window Size (FrameX, FrameY) associated with MarchingGridWindowSizeQuestion
        self.ui.MarchingGridWindowSizeQuestion.setToolTip(
            "The window size, defined by FrameX (width) and FrameY (height), specifies the dimensions of the active \n"
            "area within the 1024×1024 array where the marching grid effect is applied. Changing these values alters \n"
            "the size of the animated region."
        )

        # Detailed tooltip for Window Position (FramePosX, FramePosY) associated with MarchingGridWindowPosQuestion
        self.ui.MarchingGridWindowPosQuestion.setToolTip(
            "FramePosX and FramePosY set the top‐left position of the window within the full 1024×1024 frame. \n"
            "This controls where the grid animation appears; adjusting these values repositions the grid horizontally \n"
            "and vertically."
        )

        # Detailed tooltip for MarchingPoint (MarchingPointAmountQuestion)
        self.ui.MarchingPointAmountQuestion.setToolTip(
            "Specifiys the row and column spacing between marching points.\n"
            "If row is 33 and column is 33 a point will be set at 0,0 with the next two points being\n"
            "generated at points 0,33 and 33,0"
        )

        # Detailed tooltip for PointBrightness (MarchingGridPointBrightnessQuestion)
        self.ui.MarchingGridPointBrightnessQuestion.setToolTip(
            "PointBrightness determines the intensity (brightness) of each grid point. \n"
            "The maximum brightness value is 65535"
        )

        # Detailed tooltip for Backround (MarchingGridBackroundQuestion)
        self.ui.MarchingGridBackroundQuestion.setToolTip(
            "Backround sets the intensity for every pixel that is not occupied by a grid point. \n"
            "The maximum brightness value is 65535"
        )
        # Convert → “?” help
        self.ui.ConvertQuestion.setToolTip(
            "Convert (Image/Video → H5/RAW)\n"
            "\n"
            "What it does:\n"
            "• Loads a single image or a video, converts to 16-bit 1024×1024,\n"
            "  optionally scales pixels and replaces a value, optionally applies DAC correction,\n"
            "  then runs the full bit-pack pipeline and saves:\n"
            "   – <name>-BitPacked.h5 (always)\n"
            "   – <name>-bitPacked.raw (optional)\n"
            "\n"
            "How to use:\n"
            "1) Select Input: Click the folder button next to ‘Input File’ and choose an image or video.\n"
            "   Supported videos: .mp4, .avi, .mov, .mkv, .wmv, .m4v\n"
            "2) Select Output Folder & Name.\n"
            "3) Options (optional):\n"
            "   • Scale Factor – multiply all pixels before processing.\n"
            "   • Replace Value – toggle on, then set ‘Old’ → ‘New’ 16-bit value substitution.\n"
            "   • DAC Correction – check it and choose a JSON correction file.\n"
            "   • Save RAW – also write a .raw of the processed frames.\n"
            "4) Click ‘Render’. Progress shows frames processed; a dialog will appear during H5 save.\n"
            "\n"
            "Outputs & metadata:\n"
            "• H5 file contains 16-bit frames named frame000000, frame000001, …\n"
            "• H5 attrs include created_by (from metaData.txt), creation_time, frame_count.\n"
            "• RAW (if enabled) is the processed 512×2048 float32 frame stack written binary.\n"
            "\n"
            "Notes:\n"
            "• Videos: every frame is processed; images: processed once.\n"
            "• The processing pipeline is: 8-row swap → fiber bitpack → PDP reorder →\n"
            "  PDP reshuffle → transpose to 512×2048.\n"
        )
        # Shape Generator → “?” help
        self.ui.SGQustion.setToolTip(
            "Shape Generator (Static or Animated)\n"
            "\n"
            "Overview:\n"
            "• Generate one or many shapes per frame. All shapes are drawn from their CENTER.\n"
            "• Shapes can move (start→end), rotate, be filled or outlined, and have per-shape brightness.\n"
            "\n"
            "Workflow:\n"
            "1) Configure a shape (type, brightness, center X/Y, rotation, size mods, filled/outline, spin, optional end X/Y).\n"
            "2) Click “Add” to put the shape into the list. Repeat to stack multiple shapes.\n"
            "   • Remove: select a shape in the list and press “Remove”.\n"
            "3) Choose background, output folder & name, and whether to make a movie or a single image.\n"
            "4) (Optional) Enable DAC correction or RAW save. Then click Render.\n"
            "\n"
            "Multiple shapes & layering:\n"
            "• You can have multiple shapes in the same frame or across frames.\n"
            "• The brighter shape wins per pixel (max-blend), so brighter shapes appear on top of darker ones.\n"
            "\n"
            "Rotation & video length:\n"
            "• If a shape is set to spin, it keeps rotating (≈1°/frame) until the video ends.\n"
            "• The video ends when the shape that needs the most frames (spin or movement distance) is finished.\n"
            "\n"
            "Outputs:\n"
            "• Saves <name>-nonBitPacked.h5, <name>-BitPacked.h5, and optional <name>-bitPacked.raw.\n"
        )
        # RampingGrid help tooltips

        self.ui.RGqustionBlankFrame.setToolTip(
            "Blank Frames:\n"
            "Adds a number of empty frames at the start of the sequence before any ramping points are drawn."
        )

        self.ui.RGwindowSizeQuestion.setToolTip(
            "Window Size (X,Y):\n"
            "Defines the width and height of the active area in which points are generated."
        )

        self.ui.RGWindowPosQustion.setToolTip(
            "Window Position (X,Y):\n"
            "Sets the top-left corner of the active area inside the 1024×1024 frame."
        )

        self.ui.RGpixelSpaceingQuestion.setToolTip(
            "Pixel Spacing (X,Y):\n"
            "Controls the horizontal and vertical distance between ramping points in the grid."
        )

        self.ui.RGPixelSizeQuestion.setToolTip(
            "Pixel Size:\n"
            "Controls how large each point block is (drawn as squares of this many pixels)."
        )

        self.ui.RGbrightnessQuestion.setToolTip(
            "Brightness Start/Stop:\n"
            "Defines the initial and final intensity values used for ramping."
        )

        self.ui.RGBrightnessStepQuestion.setToolTip(
            "Brightness Step:\n"
            "Controls how much the brightness increases or decreases between frames."
        )
        # NumberGen help tooltips

        self.ui.NGnumberQuestion.setToolTip(
            "Number of Frames:\n"
            "How many sequential numbers will be generated (0 → N-1)."
        )

        self.ui.NGblankFrameQuestion.setToolTip(
            "Blank Frames:\n"
            "Adds a number of empty frames at the start before numbering begins."
        )

        self.ui.NGwindowSizeQuestion.setToolTip(
            "Window Size (X,Y):\n"
            "Defines the area where the number is drawn.\n"
            "The font size is automatically scaled so the largest number fits inside this window."
        )

        self.ui.NGwindowPosQustiong.setToolTip(
            "Window Position (X,Y):\n"
            "Sets the top-left corner where the numbering window is placed inside the 1024×1024 frame."
        )

        self.ui.NGbrightnessQuestoin.setToolTip(
            "Number Brightness:\n"
            "Controls the pixel intensity of the drawn numbers (higher = brighter)."
        )
        # Preview → “?” help
        self.ui.PreviewQuestion.setToolTip(
            "Preview Window\n"
            "\n"
            "What it does:\n"
            "• Opens a pop-up to play back H5 video frames in a grayscale viewer.\n"
            "• Frames are loaded in the background with a progress bar; once ready, you can play, pause, seek, and toggle bit-packed view.\n"
            "\n"
            "Controls & Buttons:\n"
            "• ▶ Play — starts playback at the chosen frame rate.\n"
            "• ⏸ Pause — stops playback. (Tip: Zoom/Pan works best while paused.)\n"
            "• 📤 Unpack / 📥 Pack — toggles between 512×2048 bit-packed view and reconstructed 1024×1024 view (only enabled for bit-packed data).\n"
            "• Slider — scrub through frames; updates the image immediately.\n"
            "• “Go to:” spin box — jump to an exact frame number.\n"
            "• Matplotlib toolbar (top) — zoom, pan, reset view, save image; zoom only works reliably when the video is paused.\n"
            "\n"
            "On-screen info & stats:\n"
            "• Cursor readout shows (x,y) pixel and brightness at the top right.\n"
            "• A frame counter appears in the top-right (1-based indexing).\n"
            "• Axes labels: X Pixel / Y Pixel.\n"
            "• If present in the H5 file, metadata such as created_by, creation_time, and frame_count may also be shown in the UI.\n"
            "\n"
            "How it works (behind the scenes):\n"
            "• Frames are enumerated and loaded from the H5 datasets in order; a progress dialog tracks loading.\n"
            "• Playback uses a timer; the interval is derived from the frame rate.\n"
            "• The ‘Unpack’ toggle reconstructs 1024×1024 images from bit-packed 512×2048 frames.\n"
            "\n"
            "Notes:\n"
            "• The number of frames that can be handled in memory at once depends on your computer’s RAM.\n"
            "• Very large H5 files may stream directly from disk rather than fully loading into memory.\n"
        )




    def RampingGridSavePathClick(self):
        folder = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Output Folder")
        if folder:
            self.ui.RGSaveFile.setText(folder)

    def RampingGridCorrectionPathClick(self):
        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Select .JSON correction File", "", ".JSON Files (*.json)"
        )
        if file_path:
            self.ui.RGDacCorrectionPath.setText(file_path)
    def RenderRampingGrid(self):
        save_file_name = self.ui.RGSaveFileName.text().strip()
        output_folder = self.ui.RGSaveFile.text().strip()
        correction_path = self.ui.RGDacCorrectionPath.text().strip()
        apply_corrections = self.ui.DacCorrectionRG.isChecked()
        output_raw = self.ui.RGOutputRawChecckBox.isChecked()

        # existing checks ...

        # ─── Read Parameters from UI ─────────────────────────────
        blank_frames = self.ui.RGBlankFrames.value()
        spacing_x = self.ui.RGspacingX.value()
        spacing_y = self.ui.RGspacingY.value()
        pixel_size = self.ui.RGPixelSize.value()
        brightness_start = self.ui.RGBrightnessStart.value()
        brightness_stop = self.ui.RGBrightnessStop.value()
        brightness_step = self.ui.RGBrightnessStep.value()

        # NEW: window controls for RG
        win_size_x = self.ui.RGWinSizeX.value()
        win_size_y = self.ui.RGWinSizeY.value()
        win_pos_x  = self.ui.RGwinPosX.value()
        win_pos_y  = self.ui.RGwinPosY.value()

        # basic bounds check (like MarchingGrid)
        if win_pos_x + win_size_x > 1024 or win_pos_y + win_size_y > 1024:
            QtWidgets.QMessageBox.warning(self, "Window Out of Bounds",
                "RampingGrid window exceeds 1024×1024 frame.")
            return

        self.ui.RGprogress.setValue(0)

        # ─── Start Worker ────────────────────────────────────────
        self.rampingWorker = RampingGridWorker(
            output_folder=output_folder,
            output_name=save_file_name,
            blank_frames=blank_frames,
            spacing_x=spacing_x,
            spacing_y=spacing_y,
            pixel_size=pixel_size,
            brightness_start=brightness_start,
            brightness_stop=brightness_stop,
            brightness_step=brightness_step,
            apply_corrections=apply_corrections,
            correction_path=correction_path,
            output_raw=output_raw,
            win_size_x=win_size_x,
            win_size_y=win_size_y,
            win_pos_x=win_pos_x,
            win_pos_y=win_pos_y
        )

        self.rampingWorker.progressChanged.connect(self.RampingGridProgress)
        self.rampingWorker.processingH5.connect(self.h5Proccesing)
        self.rampingWorker.finished.connect(self.onRGRenderFinished)
        self.rampingWorker.errorOccurred.connect(self.onRenderError)
        self.RampingGridRenderInputs(False)  # Disable inputs during rendering
        self.rampingWorker.start()

    def onRGRenderFinished(self, output_path: str):
        QtWidgets.QMessageBox.information(
            self,
            "Render Complete",
            f"Processing finished.\nSaved to: {output_path}"
        )
        self.ui.progressBar.setValue(100)
        self.RampingGridRenderInputs(True)
        
    
    def RampingGridProgress(self, frame: int):
        total_steps = ((abs(self.ui.RGBrightnessStop.value() - self.ui.RGBrightnessStart.value()) // 
                        self.ui.RGBrightnessStep.value()) + 1)
        progress = round((frame / total_steps) * 100)
        self.ui.RGprogress.setValue(progress)


    def RampingGridRenderInputs(self, enabled: bool):
        self.ui.RGBlankFrames.setEnabled(enabled)
        self.ui.RGspacingX.setEnabled(enabled)
        self.ui.RGspacingY.setEnabled(enabled)
        self.ui.RGPixelSize.setEnabled(enabled)
        self.ui.RGBrightnessStart.setEnabled(enabled)
        self.ui.RGBrightnessStop.setEnabled(enabled)
        self.ui.RGBrightnessStep.setEnabled(enabled)
        self.ui.RGSaveFileName.setEnabled(enabled)
        self.ui.RGSaveFilePath.setEnabled(enabled)
        self.ui.RenderRG.setEnabled(enabled)

        self.ui.DacCorrectionRG.setEnabled(enabled)
        if self.ui.DacCorrectionRG.isChecked():
            self.ui.CorrectionPathRG.setEnabled(enabled)

    def RenderNumberFrames(self):
        # Get the output folder from the text field (set by ShapeFileClicked)
        save_file_name = self.ui.NumberFileName.text().strip()
        output_folder = self.ui.NumberFilePath.text().strip()
        frameAmount = self.ui.NumberFrameInput.value()
        blankFrames = self.ui.NumberBlankFrameInput.value()
        windowX = self.ui.NumberWindowSizeX.value()
        winowY = self.ui.NumberWindowSizeY.value()
        windowPosX = self.ui.NumberWindowPosX.value()
        wingowPosY = self.ui.NumberWindowPosX.value()
        nC = self.ui.NumberBrightness.value()
        bgC = self.ui.NumberBackRound.value()
        applayCorrections = self.ui.DacCorrectionNG.isChecked()
        correctionFilePath = self.ui.CorrectionFilePathNG.text().strip()
        output_raw = self.ui.NGOutputRawChecckBox.isChecked()
        
        if applayCorrections and not correctionFilePath:
            QtWidgets.QMessageBox.warning(
                self, "Missing Correction File",
                "DAC correction is enabled, but no correction file was selected."
            )
            return  

        
        if not output_folder:
            QtWidgets.QMessageBox.warning(self, "Missing Output Folder", "Please select a folder to save Number output.")
            return

        if not save_file_name:
            QtWidgets.QMessageBox.warning(self, "Missing Output Name", "Please enter a file name to save.")
            return
        save_file_name = save_file_name
        self.ui.NumberRenderProgressBar.setValue(0)
        # Retrieve the shape strings from the shapeList widget.
        frame_count = self.ui.NumberFrameInput.value()
        if frame_count == 0:
            QtWidgets.QMessageBox.warning(self, "No Frames to Render", "Please set Frame Count to at least one.")
            return


        # Import and create the worker from ShapeGen.py.
        self.NumberGenWorker = NumberWorker(
            save_file_name,
            output_folder,  
            frameAmount, 
            blankFrames,
            windowX,
            winowY,
            windowPosX,
            wingowPosY,
            nC,
            bgC,
            applayCorrections,
            output_raw,
            correctionFilePath
            )
        self.NumberGenWorker.finished.connect(self.onRenderFinished)
        self.NumberGenWorker.errorOccurred.connect(self.onRenderError)
        self.NumberGenWorker.progressChanged.connect(self.NumberRenderProgress)
        self.NumberGenWorker.numbering.connect(self.NumberRenderInputs)
        self.NumberGenWorker.processingH5.connect(self.h5Proccesing)
     
        # Start the background process.
        
        self.NumberGenWorker.start()
    def NumberRenderProgress(self, Frame: int):
        progress = round((Frame/self.ui.NumberFrameInput.value())*100)
        self.ui.NumberRenderProgressBar.setValue(progress)
    def NumberRenderInputs(self, Enable: bool):
        self.ui.NumberFrameInput.setEnabled(Enable)
        self.ui.NumberBlankFrameInput.setEnabled(Enable)
        self.ui.NumberWindowSizeX.setEnabled(Enable)
        self.ui.NumberWindowSizeY.setEnabled(Enable)
        self.ui.NumberWindowPosX.setEnabled(Enable)
        self.ui.NumberWindowPosY.setEnabled(Enable)
        self.ui.NumberBrightness.setEnabled(Enable)
        self.ui.NumberBackRound.setEnabled(Enable)
        self.ui.NumberSaveFile.setEnabled(Enable)
        self.ui.NumberFileName.setEnabled(Enable)
        self.ui.RenderNumber.setEnabled(Enable)
        self.ui.DacCorrectionNG.setEnabled(Enable)
        if(self.ui.DacCorrectionNG.isChecked()):
                 self.ui.CorrectionPathNG.setEnabled(Enable)
        
    def setupShapeBox(self):
        shapeOptions = ["Line", "Square", "Rhombus", "Right Triangle", "Equilateral Trigangle" ,"Circle", "Ellipse", "Star"]
        self.ui.shapeChoice.addItems(shapeOptions)
        self.ui.ShapeMod1Txt.setText("Line Length:")
        self.ui.ShapeMod2Txt.setText("Line Thickness:")
        self.ui.ShapeMod3Txt.setText("")
        self.ui.ShapeMod4Txt.setText("")
        self.ui.ShapeMod1.setEnabled(True)
        self.ui.ShapeMod2.setEnabled(True)
        self.ui.ShapeMod3.setEnabled(False)
        self.ui.ShapeMod4.setEnabled(False)
        self.ui.FilledShape.setEnabled(False)
        self.ui.shapeChoice.currentTextChanged.connect(self.onShapeChange)
    def previewFileClicked(self):
        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Select an H5 File", "", "HDF5 Files (*.h5)"
        )
        if file_path:
            self.ui.H5imagePath.setText(file_path)
    def disPointPath(self):
        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Select Excel File","","Excel Files (*.xls *.xlsx *.csv)"
        )
        if file_path:
            self.ui.DistorTionPointFilePath.setText(file_path)
    def AddShapeClicked(self):
        shape = self.ui.shapeChoice.currentText().strip() + ":" + str(self.ui.ShapeBrightness.value()) + ":" + str(self.ui.StartShapeX.value()) +"," + str(self.ui.StartShapeY.value()) + ":" + str(self.ui.ShapeRoatation.value()) + ":" + str(self.ui.ShapeMod1.value()) + ":" + str(self.ui.ShapeMod2.value())+ ":" + str(self.ui.ShapeMod3.value())+ ":" + str(self.ui.ShapeMod4.value()) + ":" + str(self.ui.FilledShape.isChecked()) + ":" +str(self.ui.SpinningShapeCheckBox.isChecked())+ ":" + str(self.ui.EndShapeX.value()) +","+ str(self.ui.EndShapeY.value())
        self.ui.shapeList.addItem(shape) 
        
    def RemoveShapeClicked(self):
        shape = self.ui.shapeList.currentRow()
        if shape != -1:
            selectedShape = self.ui.shapeList.takeItem(shape)
            del selectedShape
        else:
            QtWidgets.QMessageBox.warning(self, "No shape selected to Remove", "Please select a shape in the list")
            return
    def onShapeChange(self, shape: str):
        if shape == "Line":
            # Example: Change label text and disable another control
            self.ui.ShapeMod1Txt.setText("Line Length:")
            self.ui.ShapeMod2Txt.setText("Line Thickness:")
            self.ui.ShapeMod3Txt.setText("")
            self.ui.ShapeMod4Txt.setText("")
            self.ui.ShapeMod1.setEnabled(True)
            self.ui.ShapeMod2.setEnabled(True)
            self.ui.ShapeMod3.setEnabled(False)
            self.ui.ShapeMod4.setEnabled(False)
            self.ui.FilledShape.setEnabled(False)
        elif shape == "Square":
            self.ui.ShapeMod1Txt.setText("Height:")
            self.ui.ShapeMod2Txt.setText("Width:")
            self.ui.ShapeMod3Txt.setText("Outline Thickness:")
            self.ui.ShapeMod4Txt.setText("")
            self.ui.ShapeMod1.setEnabled(True)
            self.ui.ShapeMod2.setEnabled(True)
            self.ui.ShapeMod3.setEnabled(True)
            self.ui.ShapeMod4.setEnabled(False)
            self.ui.FilledShape.setEnabled(True)
        elif shape == "Rhombus":
            self.ui.ShapeMod1Txt.setText("Height:")
            self.ui.ShapeMod2Txt.setText("Width:")
            self.ui.ShapeMod3Txt.setText("Major Angle:")
            self.ui.ShapeMod4Txt.setText("Outline Thickness:")
            self.ui.ShapeMod1.setEnabled(True)
            self.ui.ShapeMod2.setEnabled(True)
            self.ui.ShapeMod3.setEnabled(True)
            self.ui.ShapeMod4.setEnabled(True)
            self.ui.FilledShape.setEnabled(True)
        elif shape == "Right Triangle":
            self.ui.ShapeMod1Txt.setText("Height:")
            self.ui.ShapeMod2Txt.setText("Width:")
            self.ui.ShapeMod3Txt.setText("Outline Thickness:")
            self.ui.ShapeMod4Txt.setText("")
            self.ui.ShapeMod1.setEnabled(True)
            self.ui.ShapeMod2.setEnabled(True)
            self.ui.ShapeMod3.setEnabled(True)
            self.ui.ShapeMod4.setEnabled(False)
            self.ui.FilledShape.setEnabled(True)
        elif shape == "Equilateral Trigangle":
            self.ui.ShapeMod1Txt.setText("Side Length:")
            self.ui.ShapeMod2Txt.setText("Outline Thickness:")
            self.ui.ShapeMod3Txt.setText("")
            self.ui.ShapeMod4Txt.setText("")
            self.ui.ShapeMod1.setEnabled(True)
            self.ui.ShapeMod2.setEnabled(True)
            self.ui.ShapeMod3.setEnabled(False)
            self.ui.ShapeMod4.setEnabled(False)
            self.ui.FilledShape.setEnabled(True)
        elif shape == "Circle":
            self.ui.ShapeMod1Txt.setText("Radius:")
            self.ui.ShapeMod2Txt.setText("Outline Thickness:")
            self.ui.ShapeMod3Txt.setText("")
            self.ui.ShapeMod4Txt.setText("")
            self.ui.ShapeMod1.setEnabled(True)
            self.ui.ShapeMod2.setEnabled(True)
            self.ui.ShapeMod3.setEnabled(False)
            self.ui.ShapeMod4.setEnabled(False)
            self.ui.FilledShape.setEnabled(True)
        elif shape == "Ellipse":
            self.ui.ShapeMod1Txt.setText("Major Radius:")
            self.ui.ShapeMod2Txt.setText("Minor Radius:")
            self.ui.ShapeMod3Txt.setText("Outline Thickness:")
            self.ui.ShapeMod4Txt.setText("")
            self.ui.ShapeMod1.setEnabled(True)
            self.ui.ShapeMod2.setEnabled(True)
            self.ui.ShapeMod3.setEnabled(True)
            self.ui.ShapeMod4.setEnabled(False)
            self.ui.FilledShape.setEnabled(True)
        elif shape == "Star":
            self.ui.ShapeMod1Txt.setText("Major Radius:")
            self.ui.ShapeMod2Txt.setText("Minor Radius:")
            self.ui.ShapeMod3Txt.setText("Number of points")
            self.ui.ShapeMod4Txt.setText("Outline Thickness:")
            self.ui.ShapeMod1.setEnabled(True)
            self.ui.ShapeMod2.setEnabled(True)
            self.ui.ShapeMod3.setEnabled(True)
            self.ui.ShapeMod4.setEnabled(True)
            self.ui.FilledShape.setEnabled(True)
    def RenderShapeClicked(self):
        # Get the output folder from the text field (set by ShapeFileClicked)
        save_file_name = self.ui.shapeFileName.text().strip()
        output_folder = self.ui.ShapeFilePath.text().strip()
        bgC = self.ui.BackRoundBrightness.value()
        GenerateMovie = self.ui.ShapeMovieCheckBox.isChecked()
        applayCorrections = self.ui.DacCorrectionSG.isChecked()
        correctionFilePath = self.ui.CorrectionFilePathSG.text().strip()
        output_raw = self.ui.SGOutputRawChecckBox.isChecked()
        if applayCorrections and not correctionFilePath:
            QtWidgets.QMessageBox.warning(self, "Missing Correction File path", "Please select a Correction File.")
        if not output_folder:
            QtWidgets.QMessageBox.warning(self, "Missing Output Folder", "Please select a folder to save shape output.")
            return

        if not save_file_name:
            QtWidgets.QMessageBox.warning(self, "Missing Output Name", "Please enter a file name to save.")
            return
        save_file_name = save_file_name
        self.ui.ShapeRenderProgressBar.setValue(0)
        # Retrieve the shape strings from the shapeList widget.
        shape_count = self.ui.shapeList.count()
        if shape_count == 0:
            QtWidgets.QMessageBox.warning(self, "No Shapes to Render", "Please add at least one shape to the list before rendering.")
            return

        shapes = [self.ui.shapeList.item(i).text() for i in range(shape_count)]

        # Import and create the worker from ShapeGen.py.
        self.shapeWorker = ShapeWorker(output_folder, save_file_name, shapes, bgC, GenerateMovie, applayCorrections, output_raw, correctionFilePath)

        # Connect signals to corresponding slot functions.
        self.shapeWorker.finished.connect(self.onShapeRenderFinished)
        self.shapeWorker.errorOccurred.connect(self.onRenderError)
        self.shapeWorker.currentFrame.connect(self.ShapeRenderProgress)
        self.shapeWorker.processing.connect(self.ShapeRenderInputs)
        self.shapeWorker.proccesingH5.connect(self.h5Proccesing)
        # Start the background process.
        self.shapeWorker.start()
        
    def ShapeRenderProgress(self, frame: int, frames: int):
        progress = round((frame/frames)*100)
        self.ui.ShapeRenderProgressBar.setValue(progress)
    def ShapeRenderInputs(self, rendering: bool):
        if(self.ui.SpinningShapeCheckBox.isChecked()):
            if self.ui.shapeChoice.currentText().strip() == "Line":
                self.ui.ShapeMod1.setEnabled(rendering)
                self.ui.ShapeMod2.setEnabled(rendering)
                self.ui.ShapeMod3.setEnabled(False)
                self.ui.ShapeMod4.setEnabled(False)
                self.ui.FilledShape.setEnabled(rendering)
            elif self.ui.shapeChoice.currentText().strip() == "Square":
                self.ui.ShapeMod1.setEnabled(rendering)
                self.ui.ShapeMod2.setEnabled(rendering)
                self.ui.ShapeMod3.setEnabled(rendering)
                self.ui.ShapeMod4.setEnabled(False)
                self.ui.FilledShape.setEnabled(rendering)
            elif self.ui.shapeChoice.currentText().strip() == "Rhombus":
                self.ui.ShapeMod1.setEnabled(rendering)
                self.ui.ShapeMod2.setEnabled(rendering)
                self.ui.ShapeMod3.setEnabled(rendering)
                self.ui.ShapeMod4.setEnabled(rendering)
                self.ui.FilledShape.setEnabled(rendering)
            elif self.ui.shapeChoice.currentText().strip() == "Right Triangle":
                self.ui.ShapeMod1.setEnabled(rendering)
                self.ui.ShapeMod2.setEnabled(rendering)
                self.ui.ShapeMod3.setEnabled(rendering)
                self.ui.ShapeMod4.setEnabled(False)
                self.ui.FilledShape.setEnabled(rendering)
            elif self.ui.shapeChoice.currentText().strip() == "Equilateral Trigangle":
                self.ui.ShapeMod1.setEnabled(rendering)
                self.ui.ShapeMod2.setEnabled(rendering)
                self.ui.ShapeMod3.setEnabled(False)
                self.ui.ShapeMod4.setEnabled(False)
                self.ui.FilledShape.setEnabled(rendering)
            elif self.ui.shapeChoice.currentText().strip() == "Circle":
                self.ui.ShapeMod1.setEnabled(rendering)
                self.ui.ShapeMod2.setEnabled(rendering)
                self.ui.ShapeMod3.setEnabled(False)
                self.ui.ShapeMod4.setEnabled(False)
                self.ui.FilledShape.setEnabled(rendering)
            elif self.ui.shapeChoice.currentText().strip() == "Ellipse":
                self.ui.ShapeMod1.setEnabled(rendering)
                self.ui.ShapeMod2.setEnabled(rendering)
                self.ui.ShapeMod3.setEnabled(rendering)
                self.ui.ShapeMod4.setEnabled(False)
                self.ui.FilledShape.setEnabled(rendering)
            elif self.ui.shapeChoice.currentText().strip() == "Star":
                self.ui.ShapeMod1.setEnabled(rendering)
                self.ui.ShapeMod2.setEnabled(rendering)
                self.ui.ShapeMod3.setEnabled(rendering)
                self.ui.ShapeMod4.setEnabled(rendering)
                self.ui.FilledShape.setEnabled(rendering)
            self.ui.shapeChoice.setEnabled(rendering)
            self.ui.ShapeSaveFile.setEnabled(rendering)
            self.ui.shapeFileName.setEnabled(rendering)
            self.ui.SpinningShapeCheckBox.setEnabled(rendering)
            self.ui.ShapeMovieCheckBox.setEnabled(rendering)
            self.ui.AddShape.setEnabled(rendering)
            self.ui.RemoveShape.setEnabled(rendering)
            self.ui.RenderShape.setEnabled(rendering)
            self.ui.StartShapeX.setEnabled(rendering)
            self.ui.StartShapeY.setEnabled(rendering)
            self.ui.EndShapeX.setEnabled(rendering)
            self.ui.EndShapeY.setEnabled(rendering)
            self.ui.BackRoundBrightness.setEnabled(rendering)
            self.ui.ShapeBrightness.setEnabled(rendering)
            self.ui.ShapeRoatation.setEnabled(rendering)
        else:
            if self.ui.shapeChoice.currentText().strip() == "Line":
                self.ui.ShapeMod1.setEnabled(rendering)
                self.ui.ShapeMod2.setEnabled(rendering)
                self.ui.ShapeMod3.setEnabled(False)
                self.ui.ShapeMod4.setEnabled(False)
                self.ui.FilledShape.setEnabled(rendering)
            elif self.ui.shapeChoice.currentText().strip() == "Square":
                self.ui.ShapeMod1.setEnabled(rendering)
                self.ui.ShapeMod2.setEnabled(rendering)
                self.ui.ShapeMod3.setEnabled(rendering)
                self.ui.ShapeMod4.setEnabled(False)
                self.ui.FilledShape.setEnabled(rendering)
            elif self.ui.shapeChoice.currentText().strip() == "Rhombus":
                self.ui.ShapeMod1.setEnabled(rendering)
                self.ui.ShapeMod2.setEnabled(rendering)
                self.ui.ShapeMod3.setEnabled(rendering)
                self.ui.ShapeMod4.setEnabled(rendering)
                self.ui.FilledShape.setEnabled(rendering)
            elif self.ui.shapeChoice.currentText().strip() == "Right Triangle":
                self.ui.ShapeMod1.setEnabled(rendering)
                self.ui.ShapeMod2.setEnabled(rendering)
                self.ui.ShapeMod3.setEnabled(rendering)
                self.ui.ShapeMod4.setEnabled(False)
                self.ui.FilledShape.setEnabled(rendering)
            elif self.ui.shapeChoice.currentText().strip() == "Equilateral Trigangle":
                self.ui.ShapeMod1.setEnabled(rendering)
                self.ui.ShapeMod2.setEnabled(rendering)
                self.ui.ShapeMod3.setEnabled(False)
                self.ui.ShapeMod4.setEnabled(False)
                self.ui.FilledShape.setEnabled(rendering)
            elif self.ui.shapeChoice.currentText().strip() == "Circle":
                self.ui.ShapeMod1.setEnabled(rendering)
                self.ui.ShapeMod2.setEnabled(rendering)
                self.ui.ShapeMod3.setEnabled(False)
                self.ui.ShapeMod4.setEnabled(False)
                self.ui.FilledShape.setEnabled(rendering)
            elif self.ui.shapeChoice.currentText().strip() == "Ellipse":
                self.ui.ShapeMod1.setEnabled(rendering)
                self.ui.ShapeMod2.setEnabled(rendering)
                self.ui.ShapeMod3.setEnabled(rendering)
                self.ui.ShapeMod4.setEnabled(False)
                self.ui.FilledShape.setEnabled(rendering)
            elif self.ui.shapeChoice.currentText().strip() == "Star":
                self.ui.ShapeMod1.setEnabled(rendering)
                self.ui.ShapeMod2.setEnabled(rendering)
                self.ui.ShapeMod3.setEnabled(rendering)
                self.ui.ShapeMod4.setEnabled(rendering)
                self.ui.FilledShape.setEnabled(rendering)
            self.ui.shapeChoice.setEnabled(rendering)
            self.ui.ShapeSaveFile.setEnabled(rendering)
            self.ui.shapeFileName.setEnabled(rendering)
            self.ui.SpinningShapeCheckBox.setEnabled(False)
            self.ui.ShapeMovieCheckBox.setEnabled(rendering)
            self.ui.AddShape.setEnabled(rendering)
            self.ui.RemoveShape.setEnabled(rendering)
            self.ui.RenderShape.setEnabled(rendering)
            self.ui.StartShapeX.setEnabled(rendering)
            self.ui.StartShapeY.setEnabled(rendering)
            self.ui.EndShapeX.setEnabled(False)
            self.ui.EndShapeY.setEnabled(False)
            self.ui.BackRoundBrightness.setEnabled(rendering)
            self.ui.ShapeBrightness.setEnabled(rendering)
            self.ui.ShapeRoatation.setEnabled(rendering)
            self.ui.DacCorrectionSG.setEnabled(rendering)
            if(self.ui.DacCorrectionSG.isChecked()):
                 self.ui.CorrectionPathSG.setEnabled(rendering)
           
        
    def onShapeRenderFinished(self, file_path: str):
            # Inform the user that the h5 file was successfully created.
            self.ui.ShapeRenderProgressBar.setValue(100)
            QtWidgets.QMessageBox.information(self, "Shapes Rendered", f"Shapes were successfully rendered and saved to:\n{file_path}")

        # In your MainWindow (or wherever playVideoClicked lives)

    def playVideoClicked(self):
        file_path = self.ui.H5imagePath.text().strip()
        if not file_path:
            QtWidgets.QMessageBox.warning(self, "Missing File", "Please select an H5 file to preview.")
            return

        frame_rate = self.ui.FrameRate.value()
        if frame_rate <= 0:
            QtWidgets.QMessageBox.warning(self, "Invalid Frame Rate", "Please set a frame rate greater than zero.")
            return

        # Tear down old worker if present
        if hasattr(self, 'previewWorker') and self.previewWorker is not None:
            self.previewWorker.stop()

        # Show the PreviewWindow
        if not hasattr(self, 'previewWindow') or self.previewWindow is None:
            self.previewWindow = PreviewWindow(frame_rate, parent=self)
        else:
            self.previewWindow.frame_rate = frame_rate
        self.previewWindow.show()

        # count total frames
        with h5py.File(file_path, "r") as tmpf:
            total = len(tmpf.keys())

        # create & show a dialog that cannot be canceled
        self._pd = QtWidgets.QProgressDialog(
            "Loading video...",
            "",        # empty button text → no Cancel button
            0, total,
            self
        )
        self._pd.setWindowModality(QtCore.Qt.WindowModality.WindowModal)
        self._pd.setCancelButton(None)  # completely remove Cancel
        self._pd.setWindowFlag(
            QtCore.Qt.WindowType.WindowCloseButtonHint,
            False
        )  # hide the “X” close button
        self._pd.setAutoClose(False)
        self._pd.setAutoReset(False)
        self._pd.show()

        # start the worker
        self.previewWorker = PreviewWorker(file_path)
        self.previewWorker.metadataFound.connect(self.onMetadataFound)
        self.previewWorker.progressChanged.connect(lambda cur, tot: self._pd.setValue(cur))
        self.previewWorker.framesLoaded.connect(self.onFramesLoaded)
        self.previewWorker.errorOccurred.connect(self.onPreviewError)
        self.previewWorker.start()


    def onMetadataFound(self, meta: dict):
        current_text = self.ui.H5imageBox.text()
        additional = (
            f"\n\nMetadata:\n"
            f"Created By: {meta.get('created_by')}\n"
            f"Creation Time: {meta.get('creation_time')}\n"
            f"Frame Count (declared): {meta.get('frame_count')}"
        )
        full_text = current_text + additional

        # Set fixed font size
        font = self.ui.H5imageBox.font()
        font.setPointSize(9)  # ← Choose any size like 8, 9, 10
        self.ui.H5imageBox.setFont(font)

        # Ensure word wrap is on
        self.ui.H5imageBox.setWordWrap(True)
        self.ui.H5imageBox.setText(full_text)



    def onFramesLoaded(self, frames: list):
        # 0) hide the “loading” dialog
        if hasattr(self, '_pd'):
            self._pd.close()

        # 1) give all frames to the PreviewWindow
        self.previewWindow.setFrames(frames)

        # 2) update the stats label
        arr = frames[0]
        mn  = int(arr.min())
        mx  = int(arr.max())
        avg = float(arr.mean())
        tot = len(frames)

        self.ui.H5imageBox.setText(
            f"16-bit stats:\n"
            f"Total Frames: {tot}\n"
            f"Min Pixel: {mn}\n"
            f"Max Pixel: {mx}\n"
            f"Avg Pixel: {avg:.2f}"
        )



    def onPreviewError(self, err: str):
        QtWidgets.QMessageBox.critical(self, "Preview Error", err)
    def toggleMGFFBrightness(self, checked: bool):
        self.ui.MGFFBrightness.setEnabled(checked)
    def RenderMarchingGrid(self):
        # 1) Gather inputs from the UI
        output_folder = self.ui.MarchingGridSaveFile.text().strip()
        save_file_name = self.ui.MarchingGridSaveFileName.text().strip()
        WindowX = self.ui.MarchingGridWindowX.value()
        WindowY = self.ui.MarchingGridWindowY.value()
        WindowXpos = self.ui.MarchingGridWindowXPos.value()
        WindowYpos = self.ui.MarchingGridWindowYPos.value()
        MarchingPointsX = self.ui.MarchingPointSpaceingX.value()
        MarchingPointsY = self.ui.MarchingPointSpaceingY.value()
        Brightness = self.ui.MarchingPointBrightness.value()
        backRound = self.ui.marchingGridBackround.value()
        genDisPoints = self.ui.DistortionPointCheckbox.isChecked()
        distortionpointFile = self.ui.DistorTionPointFilePath.text().strip()
        blankFrameAmount = self.ui.MarchingGridBlankFrames.value()
        distortionpointBrightness = self.ui.DistortionpointBrightness.value()
        renderFFTwice = self.ui.MGReapatFirstFrame.isChecked()
        Frames = MarchingPointsX * MarchingPointsY
        applayCorrections = self.ui.DacCorrectionMG.isChecked()
        correctionFilePath = self.ui.CorrectionFilePathMG.text().strip()
        output_raw = self.ui.MGOutputRawChecckBox.isChecked()
        MGFFBrightness = self.ui.MGFFBrightness.value()

        if applayCorrections and not correctionFilePath:
            QtWidgets.QMessageBox.warning(self, "Missing Correction File path", "Please select a Correction File.")
        if not output_folder:
            QtWidgets.QMessageBox.warning(self, "Missing Output Folder", "Please select a folder to save output.")
            return
        if not save_file_name:
            QtWidgets.QMessageBox.warning(self, "Missing Output Name", "Please enter a file name to save.")
            return
        
        self.marchingWroker = MarchingGridWorker(
            output_folder=output_folder,
            output_name=save_file_name,
            FFFBrightness=MGFFBrightness,        # <- first-frame brightness
            FrameAmount=Frames,
            FrameX=WindowX,
            FrameY=WindowY,
            FramePosX=WindowXpos,
            FramePosY=WindowYpos,
            MarchingPointsX=MarchingPointsX,
            MarchingPointsY=MarchingPointsY,
            PointBrightness=Brightness,          # <- point brightness (was getting bg!)
            Backround=backRound,                 # <- background level
            genDisPoints=genDisPoints,
            renderFFTwice=renderFFTwice,
            blankFrameAmount=blankFrameAmount,
            applayCorrections=applayCorrections,
            output_raw=output_raw,
            correctionFilePath=correctionFilePath,
            distortionpointFile=distortionpointFile,
            distortionpointBrightness=distortionpointBrightness
        )


        
        #self.marchingWroker.finished.connect()
        self.marchingWroker.errorOccurred.connect(self.onMarchingError)
        self.marchingWroker.progressChanged.connect(self.updateMarchLoad)
        self.marchingWroker.marching.connect(self.marchingGridUi)
        self.marchingWroker.finished.connect(self.onRenderFinished)
        self.marchingWroker.proccesingH5.connect(self.h5Proccesing)
        
        self.marchingWroker.start()
        
    def marchingGridUi(self, marching: bool):
        self.ui.RenderMarchingGrid.setEnabled(marching)
        self.ui.MarchingGridSaveFileName.setEnabled(marching)
        self.ui.MarchingGridSaveFilePath.setEnabled(marching)
        self.ui.marchingGridBackround.setEnabled(marching)
        self.ui.MarchingPointBrightness.setEnabled(marching)
        self.ui.MarchingPointSpaceingX.setEnabled(marching)
        self.ui.MarchingPointSpaceingY.setEnabled(marching)
        self.ui.MarchingGridWindowXPos.setEnabled(marching)
        self.ui.MarchingGridWindowYPos.setEnabled(marching)
        self.ui.MarchingGridWindowX.setEnabled(marching)
        self.ui.MarchingGridWindowY.setEnabled(marching)
        self.ui.MarchingGridBlankFrames.setEnabled(marching)
        self.ui.DacCorrectionMG.setEnabled(marching)
        if(self.ui.DacCorrectionMG.isChecked()):
                 self.ui.CorrectionPathMG.setEnabled(marching)
        if (self.ui.DistortionPointCheckbox.isChecked()):
            self.ui.DistortionpointBrightness.setEnabled(marching)
            self.ui.DistortionpointPath.setEnabled(marching)
        
        
    def saveNumberPathClick(self):
        folder_path = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Folder")
        if folder_path:
            self.ui.NumberFilePath.setText(folder_path)
        
    def updateMarchLoad(self, frame: int):
        progress = round((frame/(self.ui.MarchingPointSpaceingX.value()*self.ui.MarchingPointSpaceingY.value()))*100)
        self.ui.MarchingGridprogress.setValue(progress)
        
    def marchingGridfileClick(self):
        folder_path = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Folder")
        if folder_path:
            self.ui.MarchingGridSaveFile.setText(folder_path)
            
    def savePathClick(self):
        folder_path = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Folder")
        if folder_path:
            self.ui.SaveFile.setText(folder_path)
    def ShapeFileClicked(self):
        folder_path = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Folder")
        if folder_path:
            self.ui.ShapeFilePath.setText(folder_path)

    def RenderFileClick(self):
        selected_file, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            caption="Select File",
            directory="",
            filter=(
                "Image and Video Files (*.jpg *.jpeg *.png *.gif *.bmp *.mp4 *.mov *.avi *.img);;"
                "Image Files (*.jpg *.jpeg *.png *.gif *.bmp *.img);;"
                "Video Files (*.mp4 *.mov *.avi);;"
                "All Files (*)"
            )
        )
        if selected_file:
            self.ui.RenderFile.setText(selected_file)

    def toggle_replace_controls(self, checked: bool):
        self.ui.ValueToReplace.setEnabled(checked)
        self.ui.ReplaceValue.setEnabled(checked)
    def toggleDistortionPoint(self, checked: bool):
        self.ui.DistortionpointPath.setEnabled(checked)
        self.ui.DistortionpointBrightness.setEnabled(checked)
        
    def shapeMovieToggle(self, checked: bool):
        self.ui.SpinningShapeCheckBox.setEnabled(checked)
        self.ui.EndShapeX.setEnabled(checked)
        self.ui.EndShapeY.setEnabled(checked)


    def renderImage(self):
        input_path = self.ui.RenderFile.text().strip()
        output_folder = self.ui.SaveFile.text().strip()
        save_file_name = self.ui.SaveFileName.text().strip()
        applayCorrections = self.ui.DacCorrectionC.isChecked()
        correctionFilePath = self.ui.CorrectionFilePathC.text().strip()
        output_raw = self.ui.ConOutputRawChecckBox.isChecked()

        if applayCorrections and not correctionFilePath:
            QtWidgets.QMessageBox.warning(self, "Missing Correction File path", "Please select a Correction File.")
            return
        if not input_path:
            QtWidgets.QMessageBox.warning(self, "Missing Input", "Please select an input file.")
            return
        if not output_folder:
            QtWidgets.QMessageBox.warning(self, "Missing Output Folder", "Please select a folder to save output.")
            return
        if not save_file_name:
            QtWidgets.QMessageBox.warning(self, "Missing Output Name", "Please enter a file name to save.")
            return

        replace = self.ui.ValueReplace.isChecked()
        old_val_to_replace = self.ui.ValueToReplace.value() if replace else None
        new_val = self.ui.ReplaceValue.value() if replace else None
        scale_factor = self.ui.ScaleFactor.value()

        # Create the RenderWorker with updated signature
        self.renderWorker = RenderWorker(
            input_path=input_path,
            output_folder=output_folder,
            output_name=save_file_name,
            applayCorrections=applayCorrections,
            output_raw=output_raw,
            scale_factor=scale_factor,
            correctionFilePath=correctionFilePath,
            replace=replace,
            old_val_to_replace=old_val_to_replace,
            new_val=new_val,
            parent=self
            
        )

        # Connect signals
        self.renderWorker.progressChanged.connect(self.onProgressChanged)
        self.renderWorker.finished.connect(self.onRenderFinished)
        self.renderWorker.errorOccurred.connect(self.onRenderError)
        self.renderWorker.lock.connect(self.lockUI)
        self.renderWorker.processingH5.connect(self.h5Proccesing)  # Updated signal name

        # Start the worker
        self.renderWorker.start()

    def h5Proccesing(self, fileName: str):
        QtWidgets.QMessageBox.information(
            self,
            "Render Complete - saving to H5",
            f"Processing finished. Saving to: {fileName}\nPlease wait until this dialog closes."
        )
    # renderWorker signal handlers
    def lockUI(self, lockStatus: bool):
        self.ui.RenderFilePath.setEnabled(lockStatus)
        self.ui.SaveFilePath.setEnabled(lockStatus)
        self.ui.SaveFileName.setEnabled(lockStatus)
        self.ui.ScaleFactor.setEnabled(lockStatus)
        self.ui.ValueReplace.setEnabled(lockStatus)
        self.ui.RenderButton.setEnabled(lockStatus)
        self.ui.DacCorrectionC.setEnabled(lockStatus)
        if(self.ui.DacCorrectionC.isChecked()):
                 self.ui.CorrectionPathC.setEnabled(lockStatus)

    def onProgressChanged(self, RenderedFrames: int, TotalFrams: int):
        self.ui.FramesRendered.setText(str(RenderedFrames))
        self.ui.TFrames.setText(str(TotalFrams))
        progress = round((RenderedFrames/TotalFrams)*100)
        self.ui.progressBar.setValue(progress)

    def onRenderFinished(self, output_path: str):
        QtWidgets.QMessageBox.information(
            self,
            "Render Complete",
            f"Processing finished.\nSaved to: {output_path}"
        )
        self.ui.progressBar.setValue(100)

    def onRenderError(self, error_message: str):
        QtWidgets.QMessageBox.critical(
            self,
            "Render Error",
            f"An error occurred:\n{error_message}"
        )
        self.ui.progressBar.setValue(0)  # Reset or leave as-is
    def onMarchingError(self, error_message: str):
        QtWidgets.QMessageBox.critical(
            self,
            "Render Error",
            f"An error occurred:\n{error_message}"
        )
        self.ui.progressBar.setValue(0)  # Reset or leave as-is
        
    def closeEvent(self, event):
        if self.renderWorker is not None:
            self.renderWorker.stop()
            self.renderWorker.wait()
        if self.marchingWroker is not None:
            self.marchingWroker.stop()
            self.marchingWroker.wait()
        if self.shapeWorker is not None:
            self.shapeWorker.stop()
            self.shapeWorker.wait()
        if self.previewWorker is not None:
            self.previewWorker.stop()
            self.previewWorker.wait()
        if self.NumberGenWorker is not None:
            self.NumberGenWorker.stop()
            self.NumberGenWorker.wait()

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    main_app = MainApp()
    main_app.show()
    sys.exit(app.exec())
