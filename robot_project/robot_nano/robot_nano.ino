/*
 * Robot Nano Controller - Firmware C++ para Arduino Nano
 * Comunicação via Serial (USB OTG com Pydroid 3 / Android Tablet)
 *
 * Controles:
 * - Servomotores para Visão/Olhas (Pan/Tilt da Cabeça)
 * - Servomotores para Pega/Braços/Garras
 * - Sensor Ultrassônico HC-SR04 para desvio de obstáculos
 */

#include <Servo.h>

// Definir pinos do sensor de ultrassom
#define TRIG_PIN 12
#define ECHO_PIN 11

// Servos da Cabeça (Olhar/Visão)
Servo headPan;   // Pino 3
Servo headTilt;  // Pino 5

// Servos dos Braços/Garras (Pega)
Servo armLeft;   // Pino 6
Servo clawLeft;  // Pino 9
Servo armRight;  // Pino 10
Servo clawRight; // Pino 13

String inputBuffer = "";

void setup() {
  Serial.begin(9600);

  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);

  // Conectar servos nos pinos PWM
  headPan.attach(3);
  headTilt.attach(5);
  armLeft.attach(6);
  clawLeft.attach(9);
  armRight.attach(10);
  clawRight.attach(13);

  // Posição inicial neutra (90 graus)
  headPan.write(90);
  headTilt.write(90);
  armLeft.write(90);
  clawLeft.write(0);
  armRight.write(90);
  clawRight.write(0);

  Serial.println("READY:Arduino Nano initialized.");
}

long readUltrasonicDistance() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  long duration = pulseIn(ECHO_PIN, HIGH, 30000); // timeout 30ms (~5 metros)
  if (duration == 0) return 999; // Sem obstáculo detectado ou fora de alcance
  long distanceCm = duration * 0.034 / 2;
  return distanceCm;
}

void processCommand(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;

  if (cmd == "PING") {
    Serial.println("PONG");
    return;
  }

  if (cmd == "READ_DIST") {
    long dist = readUltrasonicDistance();
    Serial.print("DIST:");
    Serial.println(dist);
    return;
  }

  // Comando no formato SERVO:pin,angle (ex: SERVO:3,120)
  if (cmd.startsWith("SERVO:")) {
    String params = cmd.substring(6);
    int commaIdx = params.indexOf(',');
    if (commaIdx > 0) {
      int pin = params.substring(0, commaIdx).toInt();
      int angle = params.substring(commaIdx + 1).toInt();
      angle = constrain(angle, 0, 180);

      if (pin == 3) headPan.write(angle);
      else if (pin == 5) headTilt.write(angle);
      else if (pin == 6) armLeft.write(angle);
      else if (pin == 9) clawLeft.write(angle);
      else if (pin == 10) armRight.write(angle);
      else if (pin == 13) clawRight.write(angle);

      Serial.print("ACK:SERVO,PIN:");
      Serial.print(pin);
      Serial.print(",ANGLE:");
      Serial.println(angle);
      return;
    }
  }

  // Comandos de alto nível
  if (cmd.startsWith("HEAD:")) {
    // HEAD:pan,tilt
    String params = cmd.substring(5);
    int commaIdx = params.indexOf(',');
    if (commaIdx > 0) {
      int pan = params.substring(0, commaIdx).toInt();
      int tilt = params.substring(commaIdx + 1).toInt();
      headPan.write(constrain(pan, 0, 180));
      headTilt.write(constrain(tilt, 0, 180));
      Serial.println("ACK:HEAD");
      return;
    }
  }

  if (cmd.startsWith("GRAB:")) {
    // GRAB:OPEN ou GRAB:CLOSE
    String val = cmd.substring(5);
    if (val == "CLOSE") {
      clawLeft.write(90);
      clawRight.write(90);
      Serial.println("ACK:GRAB_CLOSED");
    } else if (val == "OPEN") {
      clawLeft.write(0);
      clawRight.write(0);
      Serial.println("ACK:GRAB_OPENED");
    }
    return;
  }

  Serial.print("ERR:UNKNOWN_CMD:");
  Serial.println(cmd);
}

void loop() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n') {
      processCommand(inputBuffer);
      inputBuffer = "";
    } else if (c != '\r') {
      inputBuffer += c;
    }
  }

  // Pequeno delay
  delay(10);
}
