/*
  ESP32 Meme Macro Controller
  - Envia eventos de botoes para o PC via Serial
  - Recebe comandos de LED do PC

  Protocolo:
  TX: PRESS <id>, RELEASE <id>
  RX: LED <id> <0|1>, PING
*/

struct Btn {
  uint8_t id;
  uint8_t btnPin;
  uint8_t ledPin;
  bool lastReading;
  bool stableState;
  unsigned long lastChangeMs;
};

Btn buttons[] = {
  {1, 18, 2, true, true, 0},
  {2, 19, 4, true, true, 0},
  {3, 21, 5, true, true, 0},
  {4, 22, 12, true, true, 0},
  {5, 23, 13, true, true, 0},
  {6, 25, 14, true, true, 0},
};

const size_t BTN_COUNT = sizeof(buttons) / sizeof(buttons[0]);
const unsigned long DEBOUNCE_MS = 25;

String rxLine;

void setup() {
  Serial.begin(115200);
  delay(500);

  for (size_t i = 0; i < BTN_COUNT; i++) {
    pinMode(buttons[i].btnPin, INPUT_PULLUP);
    pinMode(buttons[i].ledPin, OUTPUT);
    digitalWrite(buttons[i].ledPin, LOW);

    bool r = digitalRead(buttons[i].btnPin);
    buttons[i].lastReading = r;
    buttons[i].stableState = r;
    buttons[i].lastChangeMs = millis();
  }

  Serial.println("READY");
}

void sendEvent(const char* kind, uint8_t id) {
  Serial.print(kind);
  Serial.print(' ');
  Serial.println(id);
}

void applyLed(uint8_t id, bool on) {
  for (size_t i = 0; i < BTN_COUNT; i++) {
    if (buttons[i].id == id) {
      digitalWrite(buttons[i].ledPin, on ? HIGH : LOW);
      return;
    }
  }
}

void processSerial() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (rxLine.length() == 0) {
        continue;
      }

      rxLine.trim();
      if (rxLine.equalsIgnoreCase("PING")) {
        Serial.println("PONG");
      } else if (rxLine.startsWith("LED ")) {
        int first = rxLine.indexOf(' ');
        int second = rxLine.indexOf(' ', first + 1);
        if (first > 0 && second > first) {
          int id = rxLine.substring(first + 1, second).toInt();
          int state = rxLine.substring(second + 1).toInt();
          applyLed((uint8_t)id, state == 1);
        }
      }

      rxLine = "";
      continue;
    }

    if (rxLine.length() < 64) {
      rxLine += c;
    }
  }
}

void scanButtons() {
  unsigned long now = millis();

  for (size_t i = 0; i < BTN_COUNT; i++) {
    bool reading = digitalRead(buttons[i].btnPin);

    if (reading != buttons[i].lastReading) {
      buttons[i].lastReading = reading;
      buttons[i].lastChangeMs = now;
    }

    if ((now - buttons[i].lastChangeMs) >= DEBOUNCE_MS && reading != buttons[i].stableState) {
      buttons[i].stableState = reading;

      if (reading == LOW) {
        sendEvent("PRESS", buttons[i].id);
      } else {
        sendEvent("RELEASE", buttons[i].id);
      }
    }
  }
}

void loop() {
  processSerial();
  scanButtons();
}
