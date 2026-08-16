/*
 * Autonomous Humanoid Robot - Arduino Nano Firmware
 *
 * Este programa roda no Arduino Nano e gerencia os servomotores
 * e o sensor ultrassônico HC-SR04. A comunicação com o tablet Android (Pydroid 3)
 * ocorre via Serial USB OTG (115200 baud).
 *
 * Pinos Utilizados:
 * - Servo Cabeça Pan (Horizontal): D3
 * - Servo Cabeça Tilt (Vertical):   D5
 * - Servo Braço Esquerdo:          D6
 * - Servo Braço Direito:           D9
 * - Servo Garra/Pega:              D10
 * - Servo Pernas/Base:             D11
 * - Ultrassônico Trigger:          D12
 * - Ultrassônico Echo:             D8
 */

#include <Servo.h>

// Definição dos pinos
const int PIN_HEAD_PAN = 3;
const int PIN_HEAD_TILT = 5;
const int PIN_LEFT_ARM = 6;
const int PIN_RIGHT_ARM = 9;
const int PIN_GRIPPER = 10;
const int PIN_LEGS = 11;

const int PIN_TRIG = 12;
const int PIN_ECHO = 8;

// Objetos Servo
Servo servoHeadPan;
Servo servoHeadTilt;
Servo servoLeftArm;
Servo servoRightArm;
Servo servoGripper;
Servo servoLegs;

// Armazenamento do buffer serial
String inputBuffer = "";

void setup() {
  Serial.begin(115200);

  // Conectar servos
  servoHeadPan.attach(PIN_HEAD_PAN);
  servoHeadTilt.attach(PIN_HEAD_TILT);
  servoLeftArm.attach(PIN_LEFT_ARM);
  servoRightArm.attach(PIN_RIGHT_ARM);
  servoGripper.attach(PIN_GRIPPER);
  servoLegs.attach(PIN_LEGS);

  // Posicionamento inicial (Neutro)
  servoHeadPan.write(90);
  servoHeadTilt.write(90);
  servoLeftArm.write(90);
  servoRightArm.write(90);
  servoGripper.write(0); // Garra aberta
  servoLegs.write(90);

  // Configuração do sensor ultrassônico
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  digitalWrite(PIN_TRIG, LOW);

  Serial.println("READY: Humanoid Arduino Nano Initialized");
}

long readDistanceCM() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duration = pulseIn(PIN_ECHO, HIGH, 30000); // timeout 30ms (~5m)
  if (duration == 0) {
    return -1; // Sem eco / fora de alcance
  }
  return duration * 0.034 / 2;
}

void processCommand(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;

  if (cmd.equalsIgnoreCase("PING")) {
    Serial.println("PONG");
  }
  else if (cmd.equalsIgnoreCase("DIST") || cmd.equalsIgnoreCase("READ_DIST")) {
    long dist = readDistanceCM();
    Serial.print("DIST:");
    Serial.println(dist);
  }
  else if (cmd.startsWith("SET ")) {
    // Formato: SET <pin> <angle>
    int firstSpace = cmd.indexOf(' ');
    int secondSpace = cmd.indexOf(' ', firstSpace + 1);
    if (firstSpace != -1 && secondSpace != -1) {
      int pin = cmd.substring(firstSpace + 1, secondSpace).toInt();
      int angle = cmd.substring(secondSpace + 1).toInt();
      angle = constrain(angle, 0, 180);

      if (pin == PIN_HEAD_PAN) servoHeadPan.write(angle);
      else if (pin == PIN_HEAD_TILT) servoHeadTilt.write(angle);
      else if (pin == PIN_LEFT_ARM) servoLeftArm.write(angle);
      else if (pin == PIN_RIGHT_ARM) servoRightArm.write(angle);
      else if (pin == PIN_GRIPPER) servoGripper.write(angle);
      else if (pin == PIN_LEGS) servoLegs.write(angle);

      Serial.print("ACK SET PIN ");
      Serial.print(pin);
      Serial.print(" -> ");
      Serial.println(angle);
    }
  }
  else if (cmd.startsWith("POSE ")) {
    // Formato: POSE <pan> <tilt> <l_arm> <r_arm> <gripper> <legs>
    int values[6];
    int idx = 0;
    int lastSpace = cmd.indexOf(' ');
    while (lastSpace != -1 && idx < 6) {
      int nextSpace = cmd.indexOf(' ', lastSpace + 1);
      String valStr;
      if (nextSpace == -1) {
        valStr = cmd.substring(lastSpace + 1);
      } else {
        valStr = cmd.substring(lastSpace + 1, nextSpace);
      }
      values[idx++] = valStr.toInt();
      lastSpace = nextSpace;
    }

    if (idx == 6) {
      servoHeadPan.write(constrain(values[0], 0, 180));
      servoHeadTilt.write(constrain(values[1], 0, 180));
      servoLeftArm.write(constrain(values[2], 0, 180));
      servoRightArm.write(constrain(values[3], 0, 180));
      servoGripper.write(constrain(values[4], 0, 180));
      servoLegs.write(constrain(values[5], 0, 180));
      Serial.println("ACK POSE APPLIED");
    } else {
      Serial.println("ERR: Invalid POSE arguments count");
    }
  }
  else {
    Serial.print("ERR: Unknown command: ");
    Serial.println(cmd);
  }
}

void loop() {
  while (Serial.available() > 0) {
    char ch = (char)Serial.read();
    if (ch == '\n' || ch == '\r') {
      if (inputBuffer.length() > 0) {
        processCommand(inputBuffer);
        inputBuffer = "";
      }
    } else {
      inputBuffer += ch;
    }
  }
}
