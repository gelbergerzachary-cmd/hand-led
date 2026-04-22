
#!/usr/bin/env python3
"""
hand_controller.py
Tracks hand/finger movement via webcam using MediaPipe (new Tasks API)
and sends finger state + brightness to an Arduino UNO over serial.

Dependencies:
    pip install mediapipe opencv-python pyserial
"""

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision
import serial
import serial.tools.list_ports
import argparse
import time
import sys
import os
import urllib.request
import numpy as np

# ─── CONFIG ────────────────────────────────────────────────────────────────────

BAUD_RATE     = 9600
SEND_INTERVAL = 0.05
MODEL_URL     = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task"
MODEL_PATH    = "hand_landmarker.task"

ACCENT_GREEN  = (0, 255, 140)
ACCENT_CYAN   = (0, 220, 255)
ACCENT_ORANGE = (0, 140, 255)
DIM_WHITE     = (180, 180, 180)
FINGER_COLORS = [
    (180, 80,  255),
    (0,   180, 255),
    (80,  255, 80),
    (255, 180, 0),
    (255, 80,  80),
]
FINGER_NAMES = ["PINKY", "RING", "MIDDLE", "INDEX", "THUMB"]

FINGER_TIPS = [4, 8, 12, 16, 20]
FINGER_PIPS = [3, 6, 10, 14, 18]

HAND_CONNECTIONS = [
    (0,1),(1,2),(2,3),(3,4),
    (0,5),(5,6),(6,7),(7,8),
    (5,9),(9,10),(10,11),(11,12),
    (9,13),(13,14),(14,15),(15,16),
    (13,17),(17,18),(18,19),(19,20),
    (0,17)
]

# ─── HELPERS ───────────────────────────────────────────────────────────────────

def download_model():
    if not os.path.exists(MODEL_PATH):
        print("Downloading hand landmark model (~10MB)...")
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
        print("Model downloaded")

def list_serial_ports():
    return [p.device for p in serial.tools.list_ports.comports()]

def auto_detect_arduino():
    for p in serial.tools.list_ports.comports():
        if "usbmodem" in p.device or "usbserial" in p.device:
            return p.device
    return None

def detect_fingers(landmarks, hand_label):
    if hand_label != "Left":
        return [False, False, False, False, False]

    raised_thumb_first = []
    tip = landmarks[FINGER_TIPS[0]]
    pip = landmarks[FINGER_PIPS[0]]
    raised_thumb_first.append(tip.x > pip.x)

    for i in range(1, 5):
        tip = landmarks[FINGER_TIPS[i]]
        pip = landmarks[FINGER_PIPS[i]]
        raised_thumb_first.append(tip.y < pip.y)

    thumb, index, middle, ring, pinky = raised_thumb_first
    return [pinky, ring, middle, index, thumb]

def fingers_to_byte(raised):
    val = 0
    for i, up in enumerate(raised):
        if up:
            val |= (1 << i)
    return val

def draw_skeleton(frame, landmarks, w, h):
    pts = [(int(lm.x * w), int(lm.y * h)) for lm in landmarks]
    for a, b in HAND_CONNECTIONS:
        cv2.line(frame, pts[a], pts[b], ACCENT_CYAN, 2)
    for pt in pts:
        cv2.circle(frame, pt, 4, ACCENT_GREEN, -1)

def draw_overlay(frame, hands_data, brightness, fps, arduino_connected):
    h, w = frame.shape[:2]

    overlay = np.zeros_like(frame)
    frame = cv2.addWeighted(frame, 0.55, overlay, 0.45, 0)

    for (cx, cy) in [(20,20),(w-20,20),(20,h-20),(w-20,h-20)]:
        sx = 1 if cx < w//2 else -1
        sy = 1 if cy < h//2 else -1
        cv2.line(frame, (cx, cy), (cx+sx*30, cy), ACCENT_GREEN, 2)
        cv2.line(frame, (cx, cy), (cx, cy+sy*30), ACCENT_GREEN, 2)

    cv2.rectangle(frame, (0,0), (w,50), (0,0,0), -1)
    cv2.rectangle(frame, (0,50), (w,52), ACCENT_GREEN, -1)
    cv2.putText(frame, "HAND.CTRL", (20,34), cv2.FONT_HERSHEY_DUPLEX, 0.9, ACCENT_GREEN, 1)
    cv2.putText(frame, f"FPS {fps:05.1f}", (w-160,34), cv2.FONT_HERSHEY_DUPLEX, 0.65, DIM_WHITE, 1)
    sc = ACCENT_GREEN if arduino_connected else ACCENT_ORANGE
    cv2.putText(frame, "ARD LIVE" if arduino_connected else "ARD SIM", (w//2-60,34), cv2.FONT_HERSHEY_DUPLEX, 0.65, sc, 1)

    bx, by, bw, bh = 20, h-60, 200, 14
    cv2.rectangle(frame, (bx,by), (bx+bw,by+bh), (40,40,40), -1)
    cv2.rectangle(frame, (bx,by), (bx+int(bw*brightness/255),by+bh), ACCENT_CYAN, -1)
    cv2.rectangle(frame, (bx,by), (bx+bw,by+bh), DIM_WHITE, 1)
    cv2.putText(frame, f"BRIGHT {brightness:3d}", (bx,by-8), cv2.FONT_HERSHEY_DUPLEX, 0.5, DIM_WHITE, 1)

    for hi, hd in enumerate(hands_data):
        raised = hd["raised"]
        label  = hd["label"]
        count  = sum(raised)
        px     = w-220 if hi == 0 else 20
        py     = 80
        cv2.rectangle(frame, (px-10,py-10), (px+200,py+170), (20,20,30), -1)
        cv2.rectangle(frame, (px-10,py-10), (px+200,py+170), ACCENT_GREEN, 1)
        cv2.putText(frame, label.upper(), (px,py+16), cv2.FONT_HERSHEY_DUPLEX, 0.7, ACCENT_GREEN, 1)
        cv2.putText(frame, f"{count}/5", (px+140,py+16), cv2.FONT_HERSHEY_DUPLEX, 0.7, ACCENT_CYAN, 1)
        for fi, (name, is_up) in enumerate(zip(FINGER_NAMES, raised)):
            fy    = py+40+fi*26
            color = FINGER_COLORS[fi] if is_up else (50,50,60)
            cv2.circle(frame, (px+10,fy), 7, color, -1 if is_up else 1)
            cv2.putText(frame, name, (px+26,fy+5), cv2.FONT_HERSHEY_DUPLEX, 0.45, color, 1)

    if not hands_data:
        cv2.putText(frame, "NO HAND DETECTED", (w//2-150,h//2), cv2.FONT_HERSHEY_DUPLEX, 0.9, (60,60,80), 1)

    return frame

# ─── MAIN ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port",   type=str, default=None)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--sim",    action="store_true")
    args = parser.parse_args()

    download_model()

    ser = None
    if not args.sim:
        port = args.port or auto_detect_arduino()
        if port:
            try:
                ser = serial.Serial(port, BAUD_RATE, timeout=1)
                time.sleep(2)
                print(f"Connected to Arduino on {port}")
            except serial.SerialException as e:
                print(f"Serial error: {e}")
        else:
            print("No Arduino found, running in simulation mode")
    else:
        print("Simulation mode")

    base_options = mp_python.BaseOptions(model_asset_path=MODEL_PATH)
    options = mp_vision.HandLandmarkerOptions(
        base_options=base_options,
        num_hands=2,
        min_hand_detection_confidence=0.5,
        min_hand_presence_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    detector = mp_vision.HandLandmarker.create_from_options(options)

    cap = cv2.VideoCapture(args.camera)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    if not cap.isOpened():
        print(f"Cannot open camera {args.camera}")
        sys.exit(1)
    print("Camera open. Press Q to quit.")

    last_send   = 0
    last_byte   = -1
    last_bright = -1
    fps_time    = time.time()
    fps         = 0.0
    frame_count = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame = cv2.flip(frame, 1)
        h, w  = frame.shape[:2]

        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image  = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        result    = detector.detect(mp_image)

        frame_count += 1
        now = time.time()
        if now - fps_time >= 0.5:
            fps = frame_count / (now - fps_time)
            frame_count = 0
            fps_time = now

        hands_data  = []
        finger_byte = 0
        brightness  = 200

        if result.hand_landmarks:
            for landmarks, handedness in zip(result.hand_landmarks, result.handedness):
                label  = handedness[0].display_name
                raised = detect_fingers(landmarks, label)
                hands_data.append({"raised": raised, "label": label})

                if len(hands_data) == 1:
                    finger_byte = fingers_to_byte(raised)
                    wrist_y     = landmarks[0].y
                    brightness  = max(30, min(255, int((1 - wrist_y) * 255)))

                draw_skeleton(frame, landmarks, w, h)

        if ser and (now - last_send >= SEND_INTERVAL):
            if finger_byte != last_byte or brightness != last_bright:
                try:
                    if brightness != last_bright:
                        ser.write(bytes([ord('B'), brightness]))
                        last_bright = brightness
                    ser.write(bytes([finger_byte]))
                    last_byte = finger_byte
                except serial.SerialException:
                    print("Serial write failed")
                    ser = None
            last_send = now

        frame = draw_overlay(frame, hands_data, brightness, fps, ser is not None)
        cv2.imshow("HAND.CTRL", frame)

        if cv2.waitKey(1) & 0xFF in (ord('q'), 27):
            break

    cap.release()
    if ser:
        ser.write(bytes([0]))
        ser.close()
    cv2.destroyAllWindows()
    print("Bye.")

if __name__ == "__main__":
    main()
