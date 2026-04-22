/*
  finger_leds.ino
  Controls 5 LEDs based on finger tracking data from Python/MediaPipe.
  
  Wiring:
    LED 1 (Pinky)  → Pin 3  (PWM) → 220Ω → GND
    LED 2 (Ring)   → Pin 5  (PWM) → 220Ω → GND
    LED 3 (Middle) → Pin 6  (PWM) → 220Ω → GND
    LED 4 (Index)  → Pin 9  (PWM) → 220Ω → GND
    LED 5 (Thumb)  → Pin 11 (PWM) → 220Ω → GND

  Serial Protocol:
    Receives single bytes where each bit = one finger (LSB = pinky)
    e.g. 0b00011111 = 31 = all 5 fingers up = all LEDs on
         0b00000011 = 3  = pinky + ring up
    
    Also receives brightness: 'B' followed by a byte (0–255)
*/

const int LED_PINS[5] = {3, 5, 6, 9, 11};  // PWM pins
int brightness = 200;

void setup() {
  Serial.begin(9600);
  for (int i = 0; i < 5; i++) {
    pinMode(LED_PINS[i], OUTPUT);
    digitalWrite(LED_PINS[i], LOW);
  }
  
  // Boot animation — cascade on then off
  for (int i = 0; i < 5; i++) {
    analogWrite(LED_PINS[i], 255);
    delay(80);
  }
  delay(200);
  for (int i = 4; i >= 0; i--) {
    analogWrite(LED_PINS[i], 0);
    delay(80);
  }
}

void loop() {
  if (Serial.available() > 0) {
    byte incoming = Serial.read();
    
    // Brightness command: 'B' (66) followed by value byte
    if (incoming == 'B') {
      while (Serial.available() == 0);  // wait for brightness value
      brightness = Serial.read();
      return;
    }
    
    // Finger bitmask: bits 0–4 = thumb through pinky
    for (int i = 0; i < 5; i++) {
      if (incoming & (1 << i)) {
        analogWrite(LED_PINS[i], brightness);
      } else {
        analogWrite(LED_PINS[i], 0);
      }
    }
  }
}
