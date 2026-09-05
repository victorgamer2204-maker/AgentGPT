/*
 * Firmware para Robô Humanoide Autônomo - Arduino Nano
 * Comunicação Serial via USB OTG com Pydroid 3 / Android Tablet
 *
 * Funcionalidades:
 * - Controle de Servomotores (Cabeça, Braços/Garra, Movimento)
 * - Leitura do Sensor Ultrassônico HC-SR04 para desvio de obstáculos
 * - Recepção de comandos Seriais em formato texto simples
 * - Envio periódico de telemetria de distância
 */

#include <Servo.h>

// Definir pinos do sensor ultrassônico HC-SR04
const int TRIG_PIN = 2;
const int ECHO_PIN = 4;

// Definir servos
Servo servoHeadPan;   // Cabeça horizontal (Pino 3)
Servo servoHeadTilt;  // Cabeça vertical (Pino 5)
Servo servoLeftArm;   // Braço Esquerdo (Pino 6)
Servo servoRightArm;  // Braço Direito (Pino 9)
Servo servoGripper;   // Garra / Mão (Pino 10)

// Configuração de temporização para envio de telemetria
unsigned long lastTelemetryTime = 0;
const unsigned long TELEMETRY_INTERVAL = 250; // ms

// Buffer de comandos seriais
String inputString = "";
bool stringComplete = false;

void setup() {
  Serial.begin(9600);
  inputString.reserve(64);

  // Inicializar pinos do sensor ultrassônico
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);

  // Anexar servos aos pinos
  servoHeadPan.attach(3);
  servoHeadTilt.attach(5);
  servoLeftArm.attach(6);
  servoRightArm.attach(9);
  servoGripper.attach(10);

  // Posições iniciais neutras
  servoHeadPan.write(90);
  servoHeadTilt.write(90);
  servoLeftArm.write(90);
  servoRightArm.write(90);
  servoGripper.write(30); // Garra aberta por padrão

  Serial.println("READY:Arduino Nano Humanoid Firmware Initialized");
}

void loop() {
  // Leitura da serial
  while (Serial.available()) {
    char inChar = (char)Serial.read();
    if (inChar == '\n' || inChar == '\r') {
      if (inputString.length() > 0) {
        stringComplete = true;
      }
    } else {
      inputString += inChar;
    }
  }

  // Processar comando recebido
  if (stringComplete) {
    processCommand(inputString);
    inputString = "";
    stringComplete = false;
  }

  // Envio periódico da distância lida pelo HC-SR04
  unsigned long currentMillis = millis();
  if (currentMillis - lastTelemetryTime >= TELEMETRY_INTERVAL) {
    lastTelemetryTime = currentMillis;
    long dist = readUltrasonicDistance();
    Serial.print("DIST:");
    Serial.println(dist);
  }
}

// Mede a distância em centímetros usando HC-SR04
long readUltrasonicDistance() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  long duration = pulseIn(ECHO_PIN, HIGH, 30000); // Timeout 30ms (~5m)
  if (duration == 0) {
    return 999; // Sem eco ou fora de alcance
  }
  long distanceCm = duration * 0.034 / 2;
  return distanceCm;
}

// Processa comandos em string recebidos via USB/Serial
void processCommand(String cmd) {
  cmd.trim();

  if (cmd.startsWith("PING")) {
    Serial.println("PONG");
  }
  else if (cmd.startsWith("SERVO:")) {
    // Formato: SERVO:<id>:<angulo>
    // ex: SERVO:0:90 (0: HeadPan, 1: HeadTilt, 2: LeftArm, 3: RightArm, 4: Gripper)
    int firstColon = cmd.indexOf(':');
    int secondColon = cmd.indexOf(':', firstColon + 1);
    if (firstColon != -1 && secondColon != -1) {
      int servoId = cmd.substring(firstColon + 1, secondColon).toInt();
      int angle = cmd.substring(secondColon + 1).toInt();
      angle = constrain(angle, 0, 180);

      switch (servoId) {
        case 0: servoHeadPan.write(angle); break;
        case 1: servoHeadTilt.write(angle); break;
        case 2: servoLeftArm.write(angle); break;
        case 3: servoRightArm.write(angle); break;
        case 4: servoGripper.write(angle); break;
      }
      Serial.print("ACK:SERVO:");
      Serial.print(servoId);
      Serial.print(":");
      Serial.println(angle);
    }
  }
  else if (cmd.startsWith("MOVE:")) {
    // Formato: MOVE:<FORWARD|BACKWARD|LEFT|RIGHT|STOP>
    String dir = cmd.substring(5);
    if (dir == "FORWARD") {
      // Movimento de braços/pernas para frente
      servoLeftArm.write(120);
      servoRightArm.write(60);
      Serial.println("ACK:MOVE:FORWARD");
    } else if (dir == "BACKWARD") {
      servoLeftArm.write(60);
      servoRightArm.write(120);
      Serial.println("ACK:MOVE:BACKWARD");
    } else if (dir == "LEFT") {
      servoHeadPan.write(135);
      Serial.println("ACK:MOVE:LEFT");
    } else if (dir == "RIGHT") {
      servoHeadPan.write(45);
      Serial.println("ACK:MOVE:RIGHT");
    } else if (dir == "STOP") {
      servoLeftArm.write(90);
      servoRightArm.write(90);
      servoHeadPan.write(90);
      Serial.println("ACK:MOVE:STOP");
    }
  }
  else if (cmd.startsWith("GRAB:")) {
    // Formato: GRAB:<OPEN|CLOSE>
    String state = cmd.substring(5);
    if (state == "OPEN") {
      servoGripper.write(30);
      Serial.println("ACK:GRAB:OPEN");
    } else if (state == "CLOSE") {
      servoGripper.write(120);
      Serial.println("ACK:GRAB:CLOSE");
    }
  }
  else if (cmd.startsWith("HEAD:")) {
    // Formato: HEAD:<pan>:<tilt>
    int firstColon = cmd.indexOf(':');
    int secondColon = cmd.indexOf(':', firstColon + 1);
    if (firstColon != -1 && secondColon != -1) {
      int pan = cmd.substring(firstColon + 1, secondColon).toInt();
      int tilt = cmd.substring(secondColon + 1).toInt();
      servoHeadPan.write(constrain(pan, 0, 180));
      servoHeadTilt.write(constrain(tilt, 0, 180));
      Serial.println("ACK:HEAD:SET");
    }
  }
  else {
    Serial.println("ERR:UNKNOWN_COMMAND");
  }
}
