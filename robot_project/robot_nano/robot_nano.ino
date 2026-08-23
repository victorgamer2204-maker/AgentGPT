/*
  Robot Nano Firmware - Arduino Nano Control for Humanoid Robot

  Mapeamento de Pinos:
  - Servo Cabeça (Olhar/Pan): Pino 3
  - Servo Cabeça (Olhar/Tilt): Pino 5
  - Servo Braço Esquerdo: Pino 6
  - Servo Braço Direito: Pino 9
  - Servo Perna/Movimento Esquerdo: Pino 10
  - Servo Perna/Movimento Direito: Pino 11

  Sensor Ultrassônico HC-SR04:
  - TRIG: Pino 7
  - ECHO: Pino 8

  Comunicação Serial USB OTG com Pydroid 3 (Tablet) - Baudrate 115200
*/

#include <Servo.h>

// Definindo Pinos
#define PIN_SERVO_PAN 3
#define PIN_SERVO_TILT 5
#define PIN_SERVO_ARM_L 6
#define PIN_SERVO_ARM_R 9
#define PIN_SERVO_LEG_L 10
#define PIN_SERVO_LEG_R 11

#define PIN_TRIG 7
#define PIN_ECHO 8

// Objetos Servo
Servo servoPan;
Servo servoTilt;
Servo servoArmL;
Servo servoArmR;
Servo servoLegL;
Servo servoLegR;

// Posições Padrão dos Servos (graus 0-180)
int posPan = 90;
int posTilt = 90;
int posArmL = 90;
int posArmR = 90;
int posLegL = 90;
int posLegR = 90;

String inputBuffer = "";

void setup() {
  Serial.begin(115200);

  // Inicialização de Servos
  servoPan.attach(PIN_SERVO_PAN);
  servoTilt.attach(PIN_SERVO_TILT);
  servoArmL.attach(PIN_SERVO_ARM_L);
  servoArmR.attach(PIN_SERVO_ARM_R);
  servoLegL.attach(PIN_SERVO_LEG_L);
  servoLegR.attach(PIN_SERVO_LEG_R);

  // Mover para posição inicial neutra
  resetPositions();

  // Configuração do Sensor Ultrassônico
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  Serial.println("{\"status\":\"READY\",\"msg\":\"Arduino Nano Inicializado\"}");
}

void loop() {
  // Leitura de Comandos Seriais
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

// Medição de Distância em cm via HC-SR04
long getDistance() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duration = pulseIn(PIN_ECHO, HIGH, 25000); // Timeout 25ms
  if (duration == 0) return 999; // Sem obstáculo detectado no alcance
  return duration * 0.034 / 2;
}

// Reset das Posições Neutras
void resetPositions() {
  posPan = 90;
  posTilt = 90;
  posArmL = 90;
  posArmR = 90;
  posLegL = 90;
  posLegR = 90;

  servoPan.write(posPan);
  servoTilt.write(posTilt);
  servoArmL.write(posArmL);
  servoArmR.write(posArmR);
  servoLegL.write(posLegL);
  servoLegR.write(posLegR);
}

// Execução de Sequência de Pega (Grip/Pick)
void executePickSequence() {
  // Abaixa braços
  servoArmL.write(30);
  servoArmR.write(150);
  delay(500);
  // Fecha a pega
  servoArmL.write(90);
  servoArmR.write(90);
  delay(500);
  // Levanta objeto
  servoArmL.write(140);
  servoArmR.write(40);
  delay(500);
  Serial.println("{\"action\":\"PICK\",\"status\":\"COMPLETED\"}");
}

// Processador de Comandos Seriais recebidos do Tablet Pydroid 3
void processCommand(String cmd) {
  cmd.trim();
  cmd.toUpperCase();

  if (cmd == "PING" || cmd == "DIST") {
    long dist = getDistance();
    Serial.print("{\"dist_cm\":");
    Serial.print(dist);
    Serial.println("}");
  } else if (cmd == "STATUS") {
    long dist = getDistance();
    Serial.print("{\"dist_cm\":");
    Serial.print(dist);
    Serial.print(",\"pan\":");
    Serial.print(posPan);
    Serial.print(",\"tilt\":");
    Serial.print(posTilt);
    Serial.print(",\"arm_l\":");
    Serial.print(posArmL);
    Serial.print(",\"arm_r\":");
    Serial.print(posArmR);
    Serial.println("}");
  } else if (cmd.startsWith("PAN:")) {
    int angle = cmd.substring(4).toInt();
    posPan = constrain(angle, 0, 180);
    servoPan.write(posPan);
    Serial.print("{\"servo\":\"PAN\",\"angle\":");
    Serial.print(posPan);
    Serial.println("}");
  } else if (cmd.startsWith("TILT:")) {
    int angle = cmd.substring(5).toInt();
    posTilt = constrain(angle, 0, 180);
    servoTilt.write(posTilt);
    Serial.print("{\"servo\":\"TILT\",\"angle\":");
    Serial.print(posTilt);
    Serial.println("}");
  } else if (cmd.startsWith("ARM_L:")) {
    int angle = cmd.substring(6).toInt();
    posArmL = constrain(angle, 0, 180);
    servoArmL.write(posArmL);
    Serial.print("{\"servo\":\"ARM_L\",\"angle\":");
    Serial.print(posArmL);
    Serial.println("}");
  } else if (cmd.startsWith("ARM_R:")) {
    int angle = cmd.substring(6).toInt();
    posArmR = constrain(angle, 0, 180);
    servoArmR.write(posArmR);
    Serial.print("{\"servo\":\"ARM_R\",\"angle\":");
    Serial.print(posArmR);
    Serial.println("}");
  } else if (cmd == "WALK" || cmd == "FORWARD") {
    // Movimento simulado de caminhada / marcha
    servoLegL.write(120); servoLegR.write(60); delay(200);
    servoLegL.write(60);  servoLegR.write(120); delay(200);
    servoLegL.write(90);  servoLegR.write(90);
    Serial.println("{\"action\":\"WALK\",\"status\":\"OK\"}");
  } else if (cmd == "AVOID_LEFT" || cmd == "LEFT") {
    servoLegL.write(40); servoLegR.write(140); delay(300);
    servoLegL.write(90); servoLegR.write(90);
    Serial.println("{\"action\":\"AVOID_LEFT\",\"status\":\"OK\"}");
  } else if (cmd == "AVOID_RIGHT" || cmd == "RIGHT") {
    servoLegL.write(140); servoLegR.write(40); delay(300);
    servoLegL.write(90);  servoLegR.write(90);
    Serial.println("{\"action\":\"AVOID_RIGHT\",\"status\":\"OK\"}");
  } else if (cmd == "PICK") {
    executePickSequence();
  } else if (cmd == "RESET") {
    resetPositions();
    Serial.println("{\"action\":\"RESET\",\"status\":\"OK\"}");
  } else {
    Serial.print("{\"error\":\"UNKNOWN_COMMAND\",\"cmd\":\"");
    Serial.print(cmd);
    Serial.println("\"}");
  }
}
