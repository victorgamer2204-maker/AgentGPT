/*
 * Arduino Nano - Controlsketck para Robô Humanoide Autônomo
 *
 * Conexão USB OTG com Tablet Android (Pydroid 3)
 * Bauds: 115200
 *
 * Mapeamento de Servos:
 * Pin 3  : Cabeça Horizontal (Pan)
 * Pin 5  : Cabeça Vertical (Tilt)
 * Pin 6  : Braço Esquerdo / Garra
 * Pin 9  : Braço Direito / Garra
 * Pin 10 : Perna Esquerda
 * Pin 11 : Perna Direita
 *
 * Sensor Ultrassônico HC-SR04:
 * Pin 12 : TRIG
 * Pin 13 : ECHO
 */

#include <Servo.h>

// Definindo os pinos dos Servos
const int PIN_HEAD_PAN  = 3;
const int PIN_HEAD_TILT = 5;
const int PIN_ARM_LEFT  = 6;
const int PIN_ARM_RIGHT = 9;
const int PIN_LEG_LEFT  = 10;
const int PIN_LEG_RIGHT = 11;

// Definindo os pinos do HC-SR04
const int PIN_TRIG = 12;
const int PIN_ECHO = 13;

// Objetos Servo
Servo headPan;
Servo headTilt;
Servo armLeft;
Servo armRight;
Servo legLeft;
Servo legRight;

// Posições Atuais dos Servos (graus: 0 a 180)
int posHeadPan  = 90;
int posHeadTilt = 90;
int posArmLeft  = 90;
int posArmRight = 90;
int posLegLeft  = 90;
int posLegRight = 90;

// Variáveis de tempo para leitura periódica do sensor
unsigned long lastSensorRead = 0;
const unsigned long SENSOR_INTERVAL = 200; // ms

void setup() {
  Serial.begin(115200);

  // Inicializa os pinos do HC-SR04
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  // Anexa os Servos
  headPan.attach(PIN_HEAD_PAN);
  headTilt.attach(PIN_HEAD_TILT);
  armLeft.attach(PIN_ARM_LEFT);
  armRight.attach(PIN_ARM_RIGHT);
  legLeft.attach(PIN_LEG_LEFT);
  legRight.attach(PIN_LEG_RIGHT);

  // Posição Inicial Neutra (Centralizada)
  centerAllServos();

  Serial.println("ARDUINO_READY");
}

void loop() {
  // Leitura de Comandos da Serial (Pydroid / USB OTG)
  if (Serial.available() > 0) {
    String command = Serial.readStringUntil('\n');
    command.trim();
    if (command.length() > 0) {
      processCommand(command);
    }
  }

  // Envio automático e periódico da distância medida pelo HC-SR04
  unsigned long currentMillis = millis();
  if (currentMillis - lastSensorRead >= SENSOR_INTERVAL) {
    lastSensorRead = currentMillis;
    float dist = readDistance();
    Serial.print("DIST:");
    Serial.println(dist);
  }
}

// Função para ler a distância em cm usando o HC-SR04
float readDistance() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duration = pulseIn(PIN_ECHO, HIGH, 30000); // timeout de 30ms (~5 metros max)
  if (duration == 0) {
    return 999.0; // Sem eco / fora de alcance
  }

  float distanceCm = duration * 0.0343 / 2.0;
  return distanceCm;
}

// Centraliza todos os servomotores
void centerAllServos() {
  posHeadPan = 90;
  posHeadTilt = 90;
  posArmLeft = 90;
  posArmRight = 90;
  posLegLeft = 90;
  posLegRight = 90;

  headPan.write(posHeadPan);
  headTilt.write(posHeadTilt);
  armLeft.write(posArmLeft);
  armRight.write(posArmRight);
  legLeft.write(posLegLeft);
  legRight.write(posLegRight);
}

// Processador de comandos via serial
void processCommand(String cmd) {
  if (cmd == "PING") {
    Serial.println("PONG");
  } else if (cmd == "READ_SENSOR") {
    float d = readDistance();
    Serial.print("DIST:");
    Serial.println(d);
  } else if (cmd == "MOVE:WALK_FWD") {
    walkForward();
    Serial.println("ACK:WALK_FWD");
  } else if (cmd == "MOVE:WALK_BWD") {
    walkBackward();
    Serial.println("ACK:WALK_BWD");
  } else if (cmd == "MOVE:TURN_LEFT") {
    turnLeft();
    Serial.println("ACK:TURN_LEFT");
  } else if (cmd == "MOVE:TURN_RIGHT") {
    turnRight();
    Serial.println("ACK:TURN_RIGHT");
  } else if (cmd == "MOVE:STOP") {
    centerAllServos();
    Serial.println("ACK:STOP");
  } else if (cmd == "GRAB:OPEN") {
    armLeft.write(30);
    armRight.write(150);
    Serial.println("ACK:GRAB_OPEN");
  } else if (cmd == "GRAB:CLOSE") {
    armLeft.write(120);
    armRight.write(60);
    Serial.println("ACK:GRAB_CLOSE");
  } else if (cmd.startsWith("LOOK:")) {
    // Formato: LOOK:<pan_angle>,<tilt_angle>
    int commaIndex = cmd.indexOf(',');
    if (commaIndex > 5) {
      int pan = cmd.substring(5, commaIndex).toInt();
      int tilt = cmd.substring(commaIndex + 1).toInt();
      pan = constrain(pan, 0, 180);
      tilt = constrain(tilt, 0, 180);
      headPan.write(pan);
      headTilt.write(tilt);
      Serial.print("ACK:LOOK:");
      Serial.print(pan);
      Serial.print(",");
      Serial.println(tilt);
    }
  } else if (cmd.startsWith("SERVO:")) {
    // Formato: SERVO:<index>,<angle>
    int commaIndex = cmd.indexOf(',');
    if (commaIndex > 6) {
      int idx = cmd.substring(6, commaIndex).toInt();
      int angle = cmd.substring(commaIndex + 1).toInt();
      angle = constrain(angle, 0, 180);
      setServoDegree(idx, angle);
      Serial.print("ACK:SERVO:");
      Serial.print(idx);
      Serial.print(",");
      Serial.println(angle);
    }
  } else {
    Serial.println("ERR:UNKNOWN_COMMAND");
  }
}

// Movimenta um servo por índice específico
void setServoDegree(int idx, int angle) {
  switch (idx) {
    case 0: headPan.write(angle); break;
    case 1: headTilt.write(angle); break;
    case 2: armLeft.write(angle); break;
    case 3: armRight.write(angle); break;
    case 4: legLeft.write(angle); break;
    case 5: legRight.write(angle); break;
    default: break;
  }
}

// Sequências simples de caminhada/movimento
void walkForward() {
  legLeft.write(110);
  legRight.write(70);
  delay(150);
  legLeft.write(70);
  legRight.write(110);
  delay(150);
  legLeft.write(90);
  legRight.write(90);
}

void walkBackward() {
  legLeft.write(70);
  legRight.write(110);
  delay(150);
  legLeft.write(110);
  legRight.write(70);
  delay(150);
  legLeft.write(90);
  legRight.write(90);
}

void turnLeft() {
  legLeft.write(60);
  legRight.write(60);
  delay(200);
  legLeft.write(90);
  legRight.write(90);
}

void turnRight() {
  legLeft.write(120);
  legRight.write(120);
  delay(200);
  legLeft.write(90);
  legRight.write(90);
}
