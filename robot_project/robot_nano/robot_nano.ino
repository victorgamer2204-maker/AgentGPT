/*
 * Firmware para Robô Humanoide Autônomo - Arduino Nano
 *
 * Comunicação: Serial USB OTG com Tablet (Pydroid 3) a 115200 baud.
 * Componentes:
 *  - Servos de Olhar / Cabeça (Pan: D2, Tilt: D3)
 *  - Servos da Garra / Pega (Garra: D4, Braço: D5)
 *  - Servos de Locomoção (Esquerda: D6, Direita: D7)
 *  - Sensor Ultrassônico HC-SR04 (Trig: D8, Echo: D9)
 */

#include <Servo.h>

// Definir pinos dos servos
#define PIN_HEAD_PAN   2
#define PIN_HEAD_TILT  3
#define PIN_GRIPPER    4
#define PIN_ARM        5
#define PIN_LEG_LEFT   6
#define PIN_LEG_RIGHT  7

// Definir pinos do sensor ultrassônico HC-SR04
#define PIN_TRIG 8
#define PIN_ECHO 9

// Objetos Servo
Servo servoHeadPan;
Servo servoHeadTilt;
Servo servoGripper;
Servo servoArm;
Servo servoLegLeft;
Servo servoLegRight;

// Posições padrão
int headPanPos = 90;
int headTiltPos = 90;
int gripperPos = 0;   // 0: Aberta, 90: Fechada
int armPos = 0;       // 0: Recuado, 90: Estendido

void setup() {
  Serial.begin(115200);

  // Inicializar servos
  servoHeadPan.attach(PIN_HEAD_PAN);
  servoHeadTilt.attach(PIN_HEAD_TILT);
  servoGripper.attach(PIN_GRIPPER);
  servoArm.attach(PIN_ARM);
  servoLegLeft.attach(PIN_LEG_LEFT);
  servoLegRight.attach(PIN_LEG_RIGHT);

  // Configurar pino HC-SR04
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  // Posição inicial segura
  setHead(90, 90);
  setGripper(0); // Garra aberta
  setArm(0);     // Braço recuado
  stopMovement();

  Serial.println("ARDUINO_READY");
}

long readDistance() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duration = pulseIn(PIN_ECHO, HIGH, 30000); // timeout 30ms
  if (duration == 0) return 999; // Sem eco, livre
  long distanceCm = duration * 0.034 / 2;
  return distanceCm;
}

void setHead(int pan, int tilt) {
  headPanPos = constrain(pan, 0, 180);
  headTiltPos = constrain(tilt, 0, 180);
  servoHeadPan.write(headPanPos);
  servoHeadTilt.write(headTiltPos);
}

void setGripper(int state) {
  // 0 = Aberta (0 deg), 1 = Fechada (90 deg)
  gripperPos = (state > 0) ? 90 : 0;
  servoGripper.write(gripperPos);
}

void setArm(int angle) {
  armPos = constrain(angle, 0, 180);
  servoArm.write(armPos);
}

void moveForward() {
  servoLegLeft.write(120);
  servoLegRight.write(60);
}

void moveBackward() {
  servoLegLeft.write(60);
  servoLegRight.write(120);
}

void turnLeft() {
  servoLegLeft.write(60);
  servoLegRight.write(60);
}

void turnRight() {
  servoLegLeft.write(120);
  servoLegRight.write(120);
}

void stopMovement() {
  servoLegLeft.write(90);
  servoLegRight.write(90);
}

void executeGrabSequence() {
  // Sequência automatizada de pega
  setGripper(0);  // Abrir garra
  setArm(90);     // Estender braço
  delay(500);
  setGripper(1);  // Fechar garra
  delay(500);
  setArm(0);      // Recuar braço com o objeto
}

void processCommand(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;

  if (cmd == "PING") {
    Serial.println("PONG");
  } else if (cmd == "DIST") {
    long d = readDistance();
    Serial.print("DIST:");
    Serial.println(d);
  } else if (cmd == "FORWARD") {
    moveForward();
    Serial.println("OK:FORWARD");
  } else if (cmd == "BACKWARD") {
    moveBackward();
    Serial.println("OK:BACKWARD");
  } else if (cmd == "LEFT") {
    turnLeft();
    Serial.println("OK:LEFT");
  } else if (cmd == "RIGHT") {
    turnRight();
    Serial.println("OK:RIGHT");
  } else if (cmd == "STOP") {
    stopMovement();
    Serial.println("OK:STOP");
  } else if (cmd == "GRAB") {
    executeGrabSequence();
    Serial.println("OK:GRAB");
  } else if (cmd == "RELEASE") {
    setGripper(0);
    setArm(0);
    Serial.println("OK:RELEASE");
  } else if (cmd.startsWith("HEAD:")) {
    // Exemplo de comando: HEAD:90,45
    int commaIdx = cmd.indexOf(',');
    if (commaIdx > 5) {
      int pan = cmd.substring(5, commaIdx).toInt();
      int tilt = cmd.substring(commaIdx + 1).toInt();
      setHead(pan, tilt);
      Serial.println("OK:HEAD");
    }
  } else {
    Serial.print("ERR:UNKNOWN_CMD:");
    Serial.println(cmd);
  }
}

void loop() {
  if (Serial.available() > 0) {
    String cmd = Serial.readStringUntil('\n');
    processCommand(cmd);
  }
  delay(10);
}
