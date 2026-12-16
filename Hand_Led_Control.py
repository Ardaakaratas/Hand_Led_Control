import argparse
import sys
import time
import urllib.request
from pathlib import Path

import cv2
import mediapipe as mp
import serial
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
from serial.tools import list_ports

MODEL_PATH = Path(__file__).resolve().parent / "hand_landmarker.task"
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/"
    "hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
)
DEFAULT_BAUD = 9600


def ensure_model() -> Path:
    """Download the MediaPipe HandLandmarker model if it is not present locally."""
    if not MODEL_PATH.exists():
        print(f"[INFO] Downloading MediaPipe hand_landmarker.task to {MODEL_PATH}...")
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
        print("[INFO] Model download complete.")
    return MODEL_PATH


def find_arduino_port() -> str | None:
    """Auto-detect the serial port connected to an Arduino Uno."""
    ports = list_ports.comports()
    arduino_keywords = (
        "arduino",
        "usbmodem",
        "usbserial",
        "wchusbserial",
        "ch340",
        "ftdi",
        "cp210",
        "ttyacm",
        "ttyusb",
    )
    ignored_keywords = ("bluetooth", "debug-console")

    for port in ports:
        info = f"{port.device} {port.description} {port.hwid}".lower()
        if any(bad in info for bad in ignored_keywords):
            continue
        if any(kw in info for kw in arduino_keywords):
            return port.device

    # Fallback for Windows COM ports
    for port in ports:
        dev = port.device.lower()
        info = f"{port.device} {port.description}".lower()
        if any(bad in info for bad in ignored_keywords):
            continue
        if dev.startswith("com"):
            return port.device

    return None


def connect_arduino(port: str | None, baud: int) -> tuple[serial.Serial | None, str | None]:
    """Open a serial connection to the Arduino Uno."""
    target_port = port or find_arduino_port()
    if not target_port:
        print("[WARN] No Arduino serial port found.")
        print("       Available ports:")
        for p in list_ports.comports():
            print(f"         - {p.device} ({p.description})")
        print("       Continuing in camera preview mode...")
        return None, None

    try:
        ser = serial.Serial(target_port, baud, timeout=1)
        print(f"[INFO] Connected to {target_port} at {baud} baud. Waiting for Arduino reset (2s)...")
        time.sleep(2.0)
        return ser, target_port
    except serial.SerialException as exc:
        print(f"[ERROR] Failed to open {target_port}: {exc}")
        print("        Continuing in camera preview mode...")
        return None, None


def count_open_fingers(landmarks) -> int:
    """Calculate the number of raised fingers (0-5) from 21 hand landmarks."""
    count = 0

    # Thumb check:
    # If index MCP (5) is left of pinky MCP (17), the thumb opens to the left;
    # otherwise it opens to the right. Works consistently for both hands and mirrored frames.
    thumb_on_left = landmarks[5].x < landmarks[17].x
    if thumb_on_left:
        if landmarks[4].x < landmarks[3].x:
            count += 1
    else:
        if landmarks[4].x > landmarks[3].x:
            count += 1

    # Other 4 fingers (Index: 8/6, Middle: 12/10, Ring: 16/14, Pinky: 20/18)
    finger_tips = (8, 12, 16, 20)
    finger_pips = (6, 10, 14, 18)
    for tip_idx, pip_idx in zip(finger_tips, finger_pips):
        if landmarks[tip_idx].y < landmarks[pip_idx].y:
            count += 1

    return count


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Track hand gestures with MediaPipe and control Arduino LEDs (0-5) over serial."
    )
    parser.add_argument(
        "--port",
        type=str,
        default=None,
        help="Arduino serial port (e.g. COM3 or /dev/cu.usbserial-XXXX). Auto-detected if omitted.",
    )
    parser.add_argument(
        "--baud",
        type=int,
        default=DEFAULT_BAUD,
        help=f"Serial baud rate (default: {DEFAULT_BAUD}).",
    )
    parser.add_argument(
        "--camera",
        type=int,
        default=0,
        help="Camera index (default: 0; use 1 on macOS if Continuity Camera occupies index 0).",
    )
    args = parser.parse_args()

    model_path = ensure_model()
    ser, active_port = connect_arduino(args.port, args.baud)

    options = vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(model_path)),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=1,
        min_hand_detection_confidence=0.6,
        min_hand_presence_confidence=0.6,
        min_tracking_confidence=0.6,
    )

    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened() and args.camera != 0:
        print(f"[WARN] Could not open camera {args.camera}, falling back to camera 0...")
        cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print(f"[ERROR] Could not open camera (index {args.camera}).")
        if ser and ser.is_open:
            ser.close()
        return 1

    print("[INFO] Hand tracking started. Press 'q' in the video window to quit.")
    last_sent: int | None = None
    start_time_ms = int(time.monotonic() * 1000)

    try:
        with vision.HandLandmarker.create_from_options(options) as landmarker:
            while True:
                ret, frame = cap.read()
                if not ret:
                    print("[WARN] Failed to read frame from camera.")
                    break

                # Mirror view for natural interaction
                frame = cv2.flip(frame, 1)
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

                timestamp_ms = int(time.monotonic() * 1000) - start_time_ms
                result = landmarker.detect_for_video(mp_image, timestamp_ms)

                finger_count = 0
                if result.hand_landmarks:
                    hand_landmarks = result.hand_landmarks[0]
                    finger_count = count_open_fingers(hand_landmarks)

                    vision.drawing_utils.draw_landmarks(
                        frame,
                        hand_landmarks,
                        vision.HandLandmarksConnections.HAND_CONNECTIONS,
                        vision.drawing_styles.get_default_hand_landmarks_style(),
                        vision.drawing_styles.get_default_hand_connections_style(),
                    )

                # Send ASCII digit ('0'-'5') only when finger count changes
                if finger_count != last_sent:
                    if ser and ser.is_open:
                        try:
                            ser.write(str(finger_count).encode("ascii"))
                            ser.flush()
                        except serial.SerialException as exc:
                            print(f"[ERROR] Serial write failed: {exc}")
                    last_sent = finger_count

                # Draw HUD overlay
                cv2.rectangle(frame, (15, 15), (430, 125), (20, 20, 20), -1)
                cv2.putText(
                    frame,
                    f"Open Fingers: {finger_count}",
                    (30, 62),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1.15,
                    (0, 255, 120),
                    3,
                )
                status_text = (
                    f"Arduino: {active_port} ({args.baud})"
                    if active_port
                    else "Arduino: Not Connected (Preview)"
                )
                status_color = (0, 255, 255) if active_port else (0, 140, 255)
                cv2.putText(
                    frame,
                    status_text,
                    (30, 95),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    status_color,
                    1,
                )
                cv2.putText(
                    frame,
                    "Press 'q' to quit",
                    (30, 117),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (200, 200, 200),
                    1,
                )

                cv2.imshow("Arduino Hand LED Control", frame)

                if (cv2.waitKey(1) & 0xFF) in (ord("q"), ord("Q")):
                    break
    finally:
        cap.release()
        cv2.destroyAllWindows()
        if ser and ser.is_open:
            try:
                ser.write(b"0")
                ser.flush()
            except serial.SerialException:
                pass
            ser.close()
        print("[INFO] Exited cleanly.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
