
# Hand Gesture LED Control

Control 5 LEDs on an Arduino Uno in real time using hand gestures captured from your webcam. Built with **Python 3.11**, **OpenCV**, **MediaPipe HandLandmarker**, and **PySerial**.

## Demo

https://github.com/user-attachments/assets/58b37fa7-c058-4244-a449-7258758681cf

## Features

- Real-time hand landmark tracking and raised finger counting (`0`–`5`) for both left and right hands.
- Automatic Arduino serial port detection across macOS, Linux, and Windows (`9600` baud).
- Automatic download of MediaPipe's `hand_landmarker.task` model on first run.
- Live camera HUD displaying detected finger count, hand skeleton, and Arduino connection status.
- Graceful preview mode if no Arduino is connected, and automatic LED shutoff on exit (`q`).

## Hardware Requirements

- 1 × Arduino Uno (or compatible ATmega328P board)
- 5 × LEDs
- 5 × 220 Ω resistors
- Breadboard & jumper wires
- USB cable & webcam

## Wiring

Connect each LED's **anode (+, longer leg)** through a **220 Ω resistor** to the corresponding digital pin on the Arduino Uno, and connect all **cathodes (-, shorter leg)** to **GND**:

| LED | Arduino Uno Pin |
| :---: | :---: |
| LED 1 | `D2` |
| LED 2 | `D3` |
| LED 3 | `D4` |
| LED 4 | `D5` |
| LED 5 | `D6` |
| Common Ground | `GND` |

## Project Structure

```text
.
├── arduino_led_control/
│   └── arduino_led_control.ino   # Arduino Uno sketch (9600 baud, pins 2–6)
├── hand_led_control.py           # OpenCV + MediaPipe + PySerial controller
├── requirements.txt              # Python dependencies
├── .gitignore
├── LICENSE
└── README.md
```

## Setup & Installation

### 1. Upload the Arduino Sketch

1. Open `arduino_led_control/arduino_led_control.ino` in **Arduino IDE**.
2. Select **Board:** `Arduino Uno` and your connected **Port**.
3. Click **Upload**.
4. Close the Arduino IDE Serial Monitor before running the Python script so the serial port is free.

### 2. Set Up the Python Environment

Requires **Python 3.11** (recommended for MediaPipe compatibility):

```bash
python3.11 -m venv venv

# macOS / Linux
source venv/bin/activate

# Windows (PowerShell)
.\venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

## Usage

Run the script with automatic serial port detection:

```bash
python hand_led_control.py
```

### Optional CLI Arguments

| Flag | Default | Description |
| :--- | :---: | :--- |
| `--port` | Auto-detect | Serial port (e.g. `COM3` on Windows, `/dev/cu.usbserial-XXXX` on macOS, `/dev/ttyACM0` on Linux) |
| `--baud` | `9600` | Serial baud rate |
| `--camera` | `0` | Webcam index (use `--camera 1` on macOS if iPhone Continuity Camera occupies index `0`) |

Example (macOS built-in camera + explicit port):

```bash
python hand_led_control.py --camera 1 --port /dev/cu.usbserial-A5069RR4
```

Press **`q`** while the video window is focused to turn off the LEDs and exit cleanly.

## License

This project is licensed under the [MIT License](LICENSE).
