/*
 * robot_nano.ino - Firmware para Robô Humanoide baseado em Arduino Nano
 *
 * Comunicação Serial via USB OTG com Tablet Android (Pydroid 3).
 * Gerencia servomotores para movimento e olhar, e sensor ultrassônico HC-SR04 para detecção de obstáculos.
 */

#include <Servo.h>

// Definir pinos dos Servomotores
const int SERVO_HEAD_PAN_PIN   = 3;  // Olhar (Horizontal / Cabeça)
const int SERVO_HEAD_TILT_PIN  = 5;  // Olhar (Vertical / Cabeça)
const int SERVO_LEFT_ARM_PIN   = 6;  // Pega / Braço Esquerdo
const int SERVO_RIGHT_ARM_PIN  = 9;  // Pega / Braço Direito
const int SERVO_LEFT_LEG_PIN   = 10; // Desvio / Perna Esquerda
const int SERVO_RIGHT_LEG_PIN  = 11; // Desvio / Perna Direita

// Definir pinos do Sensor Ultrassônico HC-SR04
const int TRIG_PIN = 2;
const int ECHO_PIN = 4;

// Objetos Servo
Servo servoHeadPan;
Servo servoHeadTilt;
Servo servoLeftArm;
Servo servoRightArm;
Servo servoLeftLeg;
Servo servoRightLeg;

// Posições atuais
int posHeadPan = 90;
int posHeadTilt = 90;
int posLeftArm = 90;
int posRightArm = 90;
int posLeftLeg = 90;
int posRightLeg = 90;

String inputBuffer = "";

void setup() {
  Serial.begin(115200);

  // Anexar Servos
  servoHeadPan.attach(SERVO_HEAD_PAN_PIN);
  servoHeadTilt.attach(SERVO_HEAD_TILT_PIN);
  servoLeftArm.attach(SERVO_LEFT_ARM_PIN);
  servoRightArm.attach(SERVO_RIGHT_ARM_PIN);
  servoLeftLeg.attach(SERVO_LEFT_LEG_PIN);
  servoRightLeg.attach(SERVO_RIGHT_LEG_PIN);

  // Configurar Pinos Ultrassônico
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);

  // Posição Inicial Neutra
  resetServos();

  Serial.println("READY");
}

void loop() {
  // Leitura de Comandos da Serial
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n') {
      processCommand(inputBuffer);
      inputBuffer = "";
    } else if (c != '\r') {
      inputBuffer += c;
    }
  }
}

// Medir distância em CM usando HC-SR04
long getDistance() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  long duration = pulseIn(ECHO_PIN, HIGH, 30000); // Timeout 30ms (~5 metros)
  if (duration == 0) return 999; // Sem retorno / fora de alcance
  return duration * 0.0343 / 2;
}

// Mover um servo específico com limites seguros (0-180)
void moveServo(Servo &s, int &currentPos, int angle) {
  angle = constrain(angle, 0, 180);
  s.write(angle);
  currentPos = angle;
}

void resetServos() {
  moveServo(servoHeadPan, posHeadPan, 90);
  moveServo(servoHeadTilt, posHeadTilt, 90);
  moveServo(servoLeftArm, posLeftArm, 90);
  moveServo(servoRightArm, posRightArm, 90);
  moveServo(servoLeftLeg, posLeftLeg, 90);
  moveServo(servoRightLeg, posRightLeg, 90);
}

void processCommand(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;

  // Comando de Distância / Sensor
  if (cmd == "PING" || cmd == "DIST") {
    long dist = getDistance();
    Serial.print("DIST:");
    Serial.println(dist);
    return;
  }

  // Comando Reset
  if (cmd == "RESET") {
    resetServos();
    Serial.println("OK:RESET");
    return;
  }

  // Comandos de Movimento Exemplo: "SERVO:3,90" ou "SERVO_PAN:90"
  if (cmd.startsWith("SERVO:")) {
    int commaIndex = cmd.indexOf(',');
    if (commaIndex > 6) {
      int pin = cmd.substring(6, commaIndex).toInt();
      int angle = cmd.substring(commaIndex + 1).toInt();

      if (pin == SERVO_HEAD_PAN_PIN) moveServo(servoHeadPan, posHeadPan, angle);
      else if (pin == SERVO_HEAD_TILT_PIN) moveServo(servoHeadTilt, posHeadTilt, angle);
      else if (pin == SERVO_LEFT_ARM_PIN) moveServo(servoLeftArm, posLeftArm, angle);
      else if (pin == SERVO_RIGHT_ARM_PIN) moveServo(servoRightArm, posRightArm, angle);
      else if (pin == SERVO_LEFT_LEG_PIN) moveServo(servoLeftLeg, posLeftLeg, angle);
      else if (pin == SERVO_RIGHT_LEG_PIN) moveServo(servoRightLeg, posRightLeg, angle);

      Serial.println("OK:SERVO");
      return;
    }
  }

  // Ações Pré-programadas
  if (cmd == "LOOK_LEFT") {
    moveServo(servoHeadPan, posHeadPan, 150);
    Serial.println("OK:LOOK_LEFT");
  } else if (cmd == "LOOK_RIGHT") {
    moveServo(servoHeadPan, posHeadPan, 30);
    Serial.println("OK:LOOK_RIGHT");
  } else if (cmd == "LOOK_CENTER") {
    moveServo(servoHeadPan, posHeadPan, 90);
    Serial.println("OK:LOOK_CENTER");
  } else if (cmd == "GRAB") {
    // Ação de Pega (Aproxima os braços/garras)
    moveServo(servoLeftArm, posLeftArm, 140);
    moveServo(servoRightArm, posRightArm, 40);
    Serial.println("OK:GRAB");
  } else if (cmd == "RELEASE") {
    // Solta objeto
    moveServo(servoLeftArm, posLeftArm, 40);
    moveServo(servoRightArm, posRightArm, 140);
    Serial.println("OK:RELEASE");
  } else if (cmd == "AVOID_LEFT") {
    // Ação de Desvio para Esquerda
    moveServo(servoLeftLeg, posLeftLeg, 120);
    moveServo(servoRightLeg, posRightLeg, 60);
    Serial.println("OK:AVOID_LEFT");
  } else if (cmd == "AVOID_RIGHT") {
    // Ação de Desvio para Direita
    moveServo(servoLeftLeg, posLeftLeg, 60);
    moveServo(servoRightLeg, posRightLeg, 120);
    Serial.println("OK:AVOID_RIGHT");
  } else if (cmd == "WALK_FORWARD") {
    // Passo simples para frente
    moveServo(servoLeftLeg, posLeftLeg, 110);
    moveServo(servoRightLeg, posRightLeg, 110);
    Serial.println("OK:WALK_FORWARD");
  } else {
    Serial.print("ERR:UNKNOWN_CMD:");
    Serial.println(cmd);
  }
}
