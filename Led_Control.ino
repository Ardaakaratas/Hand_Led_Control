const int ledPins[5] = {2, 3, 4, 5, 6};

void setup() {
  Serial.begin(9600);
  for (int i = 0; i < 5; i++) {
    pinMode(ledPins[i], OUTPUT);
    digitalWrite(ledPins[i], LOW);
  }
}

void loop() {
  if (Serial.available() > 0) {
    char incoming = Serial.read();
    if (incoming >= '0' && incoming <= '5') {
      int fingerCount = incoming - '0';
      for (int i = 0; i < 5; i++) {
        digitalWrite(ledPins[i], i < fingerCount ? HIGH : LOW);
      }
    }
  }
}
