/*
 * Robot Nano Firmware for Humanoid Robot Controller
 * Designed for Arduino Nano connected via USB OTG to Pydroid 3 on Android Tablet.
 *
 * Pinout Configuration:
 *  - Servomotors:
 *    - Servo 0 (Pan / Olha Cabeça H): Pin 5
 *    - Servo 1 (Tilt / Olha Cabeça V): Pin 6
 *    - Servo 2 (Braço Esquerdo / Pega E): Pin 9
 *    - Servo 3 (Braço Direito / Pega D): Pin 10
 *    - Servo 4 (Garra / Pega Objeto): Pin 11
 *    - Servo 5 (Perna / Mobilidade / Desvia): Pin 12
 *  - Ultrasonic HC-SR04:
 *    - TRIG: Pin 2
 *    - ECHO: Pin 3
 */

#include <Servo.h>

#define NUM_SERVOS 6
const int SERVO_PINS[NUM_SERVOS] = {5, 6, 9, 10, 11, 12};
Servo servos[NUM_SERVOS];
int current_angles[NUM_SERVOS] = {90, 90, 90, 90, 90, 90};

#define TRIG_PIN 2
#define ECHO_PIN 3

String inputBuffer = "";
unsigned long lastSensorRead = 0;
const unsigned long SENSOR_INTERVAL = 200; // ms

long readUltrasonicDistance() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  long duration = pulseIn(ECHO_PIN, HIGH, 30000); // 30ms timeout
  if (duration == 0) {
    return 999; // Return large value if out of range / timeout
  }
  long distanceCm = duration * 0.034 / 2;
  return distanceCm;
}

void processCommand(String command) {
  command.trim();
  if (command.length() == 0) return;

  if (command == "PING") {
    long dist = readUltrasonicDistance();
    Serial.print("DIST:");
    Serial.println(dist);
  } else if (command.startsWith("SERVO:")) {
    // Format: SERVO:<id>:<angle>
    int firstColon = command.indexOf(':');
    int secondColon = command.indexOf(':', firstColon + 1);
    if (secondColon != -1) {
      int id = command.substring(firstColon + 1, secondColon).toInt();
      int angle = command.substring(secondColon + 1).toInt();
      if (id >= 0 && id < NUM_SERVOS) {
        if (angle < 0) angle = 0;
        if (angle > 180) angle = 180;
        servos[id].write(angle);
        current_angles[id] = angle;
        Serial.print("ACK:SERVO:");
        Serial.print(id);
        Serial.print(":");
        Serial.println(angle);
      } else {
        Serial.println("ERR:INVALID_SERVO_ID");
      }
    }
  } else if (command == "STATUS") {
    long dist = readUltrasonicDistance();
    Serial.print("STATUS:OK;DIST:");
    Serial.print(dist);
    Serial.print(";ANGLES:");
    for (int i = 0; i < NUM_SERVOS; i++) {
      Serial.print(current_angles[i]);
      if (i < NUM_SERVOS - 1) Serial.print(",");
    }
    Serial.println();
  } else if (command == "GET_SENSORS") {
    long dist = readUltrasonicDistance();
    Serial.print("TELEMETRY:DIST:");
    Serial.println(dist);
  } else {
    Serial.print("ERR:UNKNOWN_CMD:");
    Serial.println(command);
  }
}

void setup() {
  Serial.begin(9600);

  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);

  for (int i = 0; i < NUM_SERVOS; i++) {
    servos[i].attach(SERVO_PINS[i]);
    servos[i].write(current_angles[i]);
  }

  Serial.println("READY:HUMANOID_NANO_V1");
}

void loop() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (inputBuffer.length() > 0) {
        processCommand(inputBuffer);
        inputBuffer = "";
      }
    } else {
      inputBuffer += c;
    }
  }

  // Periodic sensor telemetry
  unsigned long now = millis();
  if (now - lastSensorRead >= SENSOR_INTERVAL) {
    lastSensorRead = now;
    long dist = readUltrasonicDistance();
    Serial.print("TELEMETRY:DIST:");
    Serial.println(dist);
  }
}
