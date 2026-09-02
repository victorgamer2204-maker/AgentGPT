/*
 * Robo Humanoide Autonomo - Firmware Arduino Nano
 * Comunicação via Serial USB OTG com Pydroid 3 (Android / Tablet / PC)
 *
 * Mapeamento de Pinos:
 * - Servo Cabeça Pan (Horizontal): D3
 * - Servo Cabeça Tilt (Vertical):   D5
 * - Servo Braço Esquerdo:          D6
 * - Servo Braço Direito / Garra:   D9
 * - Servo Perna Esquerda:          D10
 * - Servo Perna Direita:           D11
 * - Ultrassônico HC-SR04 Trigger:  D7
 * - Ultrassônico HC-SR04 Echo:     D8
 */

#include <Servo.h>

// Definindo pinos dos servos
#define PIN_HEAD_PAN   3
#define PIN_HEAD_TILT  5
#define PIN_ARM_LEFT   6
#define PIN_ARM_RIGHT  9
#define PIN_LEG_LEFT   10
#define PIN_LEG_RIGHT  11

// Definindo pinos do sensor ultrassônico HC-SR04
#define PIN_TRIG 7
#define PIN_ECHO 8

// Objetos Servo
Servo servoHeadPan;
Servo servoHeadTilt;
Servo servoArmLeft;
Servo servoArmRight;
Servo servoLegLeft;
Servo servoLegRight;

String inputBuffer = "";

long measureDistance() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duration = pulseIn(PIN_ECHO, HIGH, 30000); // Timeout 30ms (~5 metros)
  if (duration == 0) return 999; // Sem retorno ou fora de alcance
  long distanceCm = duration * 0.034 / 2;
  return distanceCm;
}

void setServoAngle(int id, int angle) {
  angle = constrain(angle, 0, 180);
  switch (id) {
    case 0: servoHeadPan.write(angle); break;
    case 1: servoHeadTilt.write(angle); break;
    case 2: servoArmLeft.write(angle); break;
    case 3: servoArmRight.write(angle); break;
    case 4: servoLegLeft.write(angle); break;
    case 5: servoLegRight.write(angle); break;
    default: break;
  }
}

void executeMovement(String command) {
  command.trim();
  command.toUpperCase();

  if (command == "FORWARD") {
    // Passo simples alternado
    servoLegLeft.write(110);
    servoLegRight.write(70);
    delay(200);
    servoLegLeft.write(90);
    servoLegRight.write(90);
  } else if (command == "BACKWARD") {
    servoLegLeft.write(70);
    servoLegRight.write(110);
    delay(200);
    servoLegLeft.write(90);
    servoLegRight.write(90);
  } else if (command == "LEFT") {
    servoLegLeft.write(70);
    servoLegRight.write(70);
    delay(250);
    servoLegLeft.write(90);
    servoLegRight.write(90);
  } else if (command == "RIGHT") {
    servoLegLeft.write(110);
    servoLegRight.write(110);
    delay(250);
    servoLegLeft.write(90);
    servoLegRight.write(90);
  } else if (command == "GRAB") {
    // Abaixa braço e fecha garra/braço direito
    servoArmLeft.write(120);
    servoArmRight.write(150);
    delay(300);
  } else if (command == "RELEASE") {
    // Abre braço/garra
    servoArmLeft.write(90);
    servoArmRight.write(30);
    delay(300);
  } else if (command == "LOOK_LEFT") {
    servoHeadPan.write(140);
  } else if (command == "LOOK_RIGHT") {
    servoHeadPan.write(40);
  } else if (command == "REST") {
    servoHeadPan.write(90);
    servoHeadTilt.write(90);
    servoArmLeft.write(90);
    servoArmRight.write(90);
    servoLegLeft.write(90);
    servoLegRight.write(90);
  }
}

void processCommand(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;

  if (cmd == "PING") {
    Serial.println("PONG");
  } else if (cmd == "DIST?") {
    long dist = measureDistance();
    Serial.print("DIST:");
    Serial.println(dist);
  } else if (cmd.startsWith("SERVO:")) {
    // Formato: SERVO:id:angle
    int firstColon = cmd.indexOf(':');
    int secondColon = cmd.indexOf(':', firstColon + 1);
    if (firstColon != -1 && secondColon != -1) {
      int id = cmd.substring(firstColon + 1, secondColon).toInt();
      int angle = cmd.substring(secondColon + 1).toInt();
      setServoAngle(id, angle);
      Serial.println("OK:SERVO");
    }
  } else if (cmd.startsWith("MOVE:")) {
    // Formato: MOVE:FORWARD
    String action = cmd.substring(5);
    executeMovement(action);
    Serial.println("OK:MOVE");
  } else {
    Serial.println("ERR:UNKNOWN_COMMAND");
  }
}

void setup() {
  Serial.begin(115200);

  // Inicializa Pinos do Ultrassônico
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  // Conecta os Servos aos Pinos
  servoHeadPan.attach(PIN_HEAD_PAN);
  servoHeadTilt.attach(PIN_HEAD_TILT);
  servoArmLeft.attach(PIN_ARM_LEFT);
  servoArmRight.attach(PIN_ARM_RIGHT);
  servoLegLeft.attach(PIN_LEG_LEFT);
  servoLegRight.attach(PIN_LEG_RIGHT);

  // Posição inicial de repouso (90 graus para todos os servos)
  executeMovement("REST");

  Serial.println("ROBOT_NANO_READY");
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
}
