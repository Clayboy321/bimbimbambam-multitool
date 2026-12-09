# BimBimBamBam Multitool

A small Windows desktop multitool with the OpSec question, timed and repeating commands, and an ESP32, ESP32-C3, and ESP32-S3 firmware flasher.

## Run from Python

Install Python 3.10 or newer, then run:

```powershell
python -m pip install -r requirements.txt
python bimbimbambam.py
```

## Flash firmware

Connect the board over USB, choose its chip and serial port, and add each firmware `.bin` file with the flash address supplied by the firmware instructions. A merged firmware image is usually written at `0x0`. Do not guess addresses for separate bootloader, partition, and application files; they depend on the firmware build.

Keep the board connected while flashing. The log in the app shows esptool's output.

## Build a Windows executable

```powershell
python -m pip install pyinstaller
python -m PyInstaller --onefile --windowed --name BimBimBamBam-Multitool bimbimbambam.py
```

The executable is created in `dist`.