# Hand LED — Finger Tracking → Arduino LED Controller

Control 5 LEDs on an Arduino UNO with your left hand using real-time finger tracking via MediaPipe and OpenCV. Each finger maps to one LED. Hand height controls brightness.

---

## Hardware Required

- Arduino UNO
- Breadboard
- 5x LEDs
- 5x 220Ω resistors (red-red-brown)
- Jumper wires
- Mac with webcam

---

## Wiring

Each LED: **long leg (+)** in a numbered row, **short leg (−)** directly into the blue GND rail. Resistor sits in the same row as the long leg, with a wire running from that row to the Arduino pin.

| LED | Finger | Long leg row | Short leg | Resistor | Wire to |
|-----|--------|-------------|-----------|----------|---------|
| 1 | Pinky | Row 1 | Blue GND rail | Also in row 1 | Pin 3 |
| 2 | Ring | Row 4 | Blue GND rail | Also in row 4 | Pin 5 |
| 3 | Middle | Row 7 | Blue GND rail | Also in row 7 | Pin 6 |
| 4 | Index | Row 10 | Blue GND rail | Also in row 10 | Pin 9 |
| 5 | Thumb | Row 13 | Blue GND rail | Also in row 13 | Pin 11 |

Connect one Arduino GND pin to the blue (−) rail on the breadboard.

---

## Arduino Setup

1. Download [Arduino IDE 2](https://www.arduino.cc/en/software) — get the Apple Silicon version
2. Open `finger_leds.ino` in Arduino IDE
3. Select board: **Arduino UNO**
4. Select port: something like `/dev/cu.usbmodem11201`
5. Click **Upload**

You only need to do this once. The sketch stays on the Arduino permanently.

---

## Python Setup (first time only)

```bash
cd ~/Documents/hand_leds
python3 -m venv venv
source venv/bin/activate
pip install mediapipe opencv-python pyserial
```

---

## Running It

Every time you want to run it, open Terminal and:

```bash
cd ~/Documents/hand_leds
source venv/bin/activate
python3 hand_controller.py --port /dev/cu.usbmodem11201
```

To find your Arduino port if it changes:

```bash
ls /dev/cu.*
```

Press **Q** or **ESC** to quit.

---

## Controls

| Gesture | Effect |
|---------|--------|
| Raise pinky only | LED 1 on |
| Raise ring only | LED 2 on |
| Raise middle only | LED 3 on |
| Raise index only | LED 4 on |
| Raise thumb only | LED 5 on |
| Any combo | Just those LEDs on |
| Full open hand | All 5 on |
| Fist | All off |
| Hand high | Full brightness |
| Hand low | Dimmed |

---
*only works with right back hand.
## How It Works

```
Webcam → MediaPipe → finger state (5 bools) → 1 byte bitmask → Serial → Arduino → PWM LEDs
                            ↓
                    wrist Y position → brightness → Serial → Arduino → analogWrite
```

- **Finger detection:** MediaPipe returns 21 hand landmarks per hand. A finger is "up" if its tip landmark is above its PIP joint in screen space.
- **Serial protocol:** 1 byte per update, bits 0–4 = pinky through thumb. Brightness sent as `B` + value byte only when it changes.
- **PWM:** All 5 LED pins (3, 5, 6, 9, 11) are PWM-capable on the UNO for smooth brightness control.
