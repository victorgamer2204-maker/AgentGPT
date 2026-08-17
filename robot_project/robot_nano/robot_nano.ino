/*
  Robot Humanoide Autônomo - Sketch Arduino Nano
  ------------------------------------------------
  Controla servomotores para cabeça (olhar), braços/garras (pegar) e pernas/movimento (desviar/andar).
  Lê sensor ultrassônico HC-SR04 para detecção de distância e obstáculos.
  Comunica via Serial USB OTG com o tablet Android / Pydroid 3.
*/

#include <Servo.h>

// Definições de Pinos dos Servomotores
#define PIN_HEAD_PAN  2   // Giro horizontal da cabeça
#define PIN_HEAD_TILT 3   // Giro vertical da cabeça
#define PIN_ARM_LEFT  4   // Braço/Garra esquerda
#define PIN_ARM_RIGHT 5   // Braço/Garra direita
#define PIN_LEG_LEFT  6   // Perna/Base esquerda
#define PIN_LEG_RIGHT 7   // Perna/Base direita

// Definições do Sensor Ultrassônico HC-SR04
#define PIN_TRIG      8   // Pino Trigger
#define PIN_ECHO      9   // Pino Echo

// Objetos Servo
Servo servoHeadPan;
Servo servoHeadTilt;
Servo servoArmLeft;
Servo servoArmRight;
Servo servoLegLeft;
Servo servoLegRight;

// Posições Atuais dos Servos (Home = 90 graus)
int posHeadPan = 90;
int posHeadTilt = 90;
int posArmLeft = 90;
int posArmRight = 90;
int posLegLeft = 90;
int posLegRight = 90;

unsigned long lastPingTime = 0;
const unsigned long pingInterval = 200; // Envia distância a cada 200ms

long readUltrasonicDistance() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duration = pulseIn(PIN_ECHO, HIGH, 30000); // Timeout 30ms (~5 metros)
  if (duration == 0) {
    return 999; // Sem obstáculo detectado no alcance
  }
  long distanceCm = duration * 0.034 / 2;
  return distanceCm;
}

void parseAndExecuteCommand(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;

  if (cmd.startsWith("LOOK:")) {
    // Formato: LOOK:<pan>,<tilt>
    int sep = cmd.indexOf(',');
    if (sep > 5) {
      int pan = cmd.substring(5, sep).toInt();
      int tilt = cmd.substring(sep + 1).toInt();
      posHeadPan = constrain(pan, 0, 180);
      posHeadTilt = constrain(tilt, 0, 180);
      servoHeadPan.write(posHeadPan);
      servoHeadTilt.write(posHeadTilt);
      Serial.println("OK:LOOK");
    }
  }
  else if (cmd.startsWith("GRAB:")) {
    // Formato: GRAB:<left_arm>,<right_arm>
    int sep = cmd.indexOf(',');
    if (sep > 5) {
      int left = cmd.substring(5, sep).toInt();
      int right = cmd.substring(sep + 1).toInt();
      posArmLeft = constrain(left, 0, 180);
      posArmRight = constrain(right, 0, 180);
      servoArmLeft.write(posArmLeft);
      servoArmRight.write(posArmRight);
      Serial.println("OK:GRAB");
    }
  }
  else if (cmd.startsWith("MOVE:")) {
    // Formato: MOVE:<left_leg>,<right_leg>
    int sep = cmd.indexOf(',');
    if (sep > 5) {
      int left = cmd.substring(5, sep).toInt();
      int right = cmd.substring(sep + 1).toInt();
      posLegLeft = constrain(left, 0, 180);
      posLegRight = constrain(right, 0, 180);
      servoLegLeft.write(posLegLeft);
      servoLegRight.write(posLegRight);
      Serial.println("OK:MOVE");
    }
  }
  else if (cmd == "PING") {
    long dist = readUltrasonicDistance();
    Serial.print("DIST:");
    Serial.println(dist);
  }
  else if (cmd == "HOME" || cmd == "STOP") {
    posHeadPan = 90;
    posHeadTilt = 90;
    posArmLeft = 90;
    posArmRight = 90;
    posLegLeft = 90;
    posLegRight = 90;

    servoHeadPan.write(posHeadPan);
    servoHeadTilt.write(posHeadTilt);
    servoArmLeft.write(posArmLeft);
    servoArmRight.write(posArmRight);
    servoLegLeft.write(posLegLeft);
    servoLegRight.write(posLegRight);
    Serial.println("OK:HOME");
  }
  else {
    Serial.println("ERR:UNKNOWN_CMD");
  }
}

void setup() {
  Serial.begin(9600);

  // Inicialização do Sensor Ultrassônico
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  // Associação dos Servos aos Pinos
  servoHeadPan.attach(PIN_HEAD_PAN);
  servoHeadTilt.attach(PIN_HEAD_TILT);
  servoArmLeft.attach(PIN_ARM_LEFT);
  servoArmRight.attach(PIN_ARM_RIGHT);
  servoLegLeft.attach(PIN_LEG_LEFT);
  servoLegRight.attach(PIN_LEG_RIGHT);

  // Posição inicial (Home)
  servoHeadPan.write(posHeadPan);
  servoHeadTilt.write(posHeadTilt);
  servoArmLeft.write(posArmLeft);
  servoArmRight.write(posArmRight);
  servoLegLeft.write(posLegLeft);
  servoLegRight.write(posLegRight);

  Serial.println("READY:HUMANOID_NANO_INITIALIZED");
}

void loop() {
  // Leitura de comandos vindos do Python/USB Serial OTG
  if (Serial.available() > 0) {
    String command = Serial.readStringUntil('\n');
    parseAndExecuteCommand(command);
  }

  // Telemetria periódica de distância
  unsigned long currentMillis = millis();
  if (currentMillis - lastPingTime >= pingInterval) {
    lastPingTime = currentMillis;
    long dist = readUltrasonicDistance();
    Serial.print("DIST:");
    Serial.println(dist);
  }
}
