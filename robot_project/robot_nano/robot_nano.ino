/*
 * Robot Nano Firmware - Arduino Nano Firmware for Humanoid Robot
 *
 * Configuração de Hardware:
 * - Servomotores (SG90 ou MG996R):
 *   - Servo 0 (Head Pan): Pin 3
 *   - Servo 1 (Head Tilt): Pin 5
 *   - Servo 2 (Left Arm): Pin 6
 *   - Servo 3 (Right Arm): Pin 9
 *   - Servo 4 (Gripper / Garra): Pin 10
 *   - Servo 5 (Drive / Direção ou Perda): Pin 11
 * - Sensor Ultrassônico HC-SR04:
 *   - TRIG: Pin 2
 *   - ECHO: Pin 4
 *
 * Protocolo de Comunicação Serial (Baudrate 115200):
 * - Entrada (Comandos recebidos de Pydroid 3 / Python):
 *   - "MOVE:<servo_id>,<angulo>"  Exemplo: "MOVE:0,90"
 *   - "ACTION:<nome_acao>"        Exemplos: "ACTION:grab", "ACTION:look_left", "ACTION:forward", "ACTION:stop"
 *   - "PING"                      Retorna "PONG" e leitura de distância.
 * - Saída (Telemetria enviada para Python):
 *   - "DIST:<centimetros>"
 *   - "STATUS:OK"
 */

#include <Servo.h>

// Definir pinos dos Servos
const int PIN_SERVO_HEAD_PAN  = 3;
const int PIN_SERVO_HEAD_TILT = 5;
const int PIN_SERVO_ARM_LEFT  = 6;
const int PIN_SERVO_ARM_RIGHT = 9;
const int PIN_SERVO_GRIPPER   = 10;
const int PIN_SERVO_DRIVE     = 11;

// Definir pinos do Sensor Ultrassônico HC-SR04
const int PIN_TRIG = 2;
const int PIN_ECHO = 4;

// Objetos de Servo
Servo servoHeadPan;
Servo servoHeadTilt;
Servo servoArmLeft;
Servo servoArmRight;
Servo servoGripper;
Servo servoDrive;

// Posições atuais dos servos (0 a 180)
int posHeadPan  = 90;
int posHeadTilt = 90;
int posArmLeft  = 90;
int posArmRight = 90;
int posGripper  = 0;  // 0 = aberto, 90 = fechado
int posDrive    = 90; // 90 = parado/neutro

unsigned long lastSensorReadTime = 0;
const unsigned long SENSOR_INTERVAL_MS = 200; // Leitura a cada 200ms

void setup() {
  Serial.begin(115200);

  // Inicializar servomotores
  servoHeadPan.attach(PIN_SERVO_HEAD_PAN);
  servoHeadTilt.attach(PIN_SERVO_HEAD_TILT);
  servoArmLeft.attach(PIN_SERVO_ARM_LEFT);
  servoArmRight.attach(PIN_SERVO_ARM_RIGHT);
  servoGripper.attach(PIN_SERVO_GRIPPER);
  servoDrive.attach(PIN_SERVO_DRIVE);

  // Posição inicial neutra
  applyServoPositions();

  // Configurar pinos do sensor ultrassônico
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  digitalWrite(PIN_TRIG, LOW);

  Serial.println("STATUS:READY");
}

void loop() {
  // Leitura de comandos seriais
  if (Serial.available() > 0) {
    String input = Serial.readStringUntil('\n');
    input.trim();
    if (input.length() > 0) {
      processCommand(input);
    }
  }

  // Leitura periódica do sensor ultrassônico e envio de dados
  unsigned long currentMillis = millis();
  if (currentMillis - lastSensorReadTime >= SENSOR_INTERVAL_MS) {
    lastSensorReadTime = currentMillis;
    long dist = readDistanceCM();
    Serial.print("DIST:");
    Serial.println(dist);
  }
}

long readDistanceCM() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duration = pulseIn(PIN_ECHO, HIGH, 30000); // Timeout 30ms (~5 metros)
  if (duration == 0) {
    return 400; // Distância padrão em caso de timeout
  }
  long distanceCm = duration * 0.034 / 2;
  return distanceCm;
}

void applyServoPositions() {
  servoHeadPan.write(constrain(posHeadPan, 0, 180));
  servoHeadTilt.write(constrain(posHeadTilt, 0, 180));
  servoArmLeft.write(constrain(posArmLeft, 0, 180));
  servoArmRight.write(constrain(posArmRight, 0, 180));
  servoGripper.write(constrain(posGripper, 0, 180));
  servoDrive.write(constrain(posDrive, 0, 180));
}

void processCommand(String command) {
  if (command.startsWith("MOVE:")) {
    // Formato: MOVE:<id_servo>,<angulo>
    int firstColon = command.indexOf(':');
    int comma = command.indexOf(',');
    if (comma > firstColon) {
      int servoId = command.substring(firstColon + 1, comma).toInt();
      int angle = command.substring(comma + 1).toInt();
      setServoAngle(servoId, angle);
      Serial.println("STATUS:OK");
    }
  } else if (command.startsWith("ACTION:")) {
    String action = command.substring(7);
    executeAction(action);
    Serial.println("STATUS:OK");
  } else if (command == "PING") {
    Serial.println("PONG");
  } else {
    Serial.println("STATUS:UNKNOWN_COMMAND");
  }
}

void setServoAngle(int servoId, int angle) {
  angle = constrain(angle, 0, 180);
  switch (servoId) {
    case 0: posHeadPan = angle; servoHeadPan.write(angle); break;
    case 1: posHeadTilt = angle; servoHeadTilt.write(angle); break;
    case 2: posArmLeft = angle; servoArmLeft.write(angle); break;
    case 3: posArmRight = angle; servoArmRight.write(angle); break;
    case 4: posGripper = angle; servoGripper.write(angle); break;
    case 5: posDrive = angle; servoDrive.write(angle); break;
  }
}

void executeAction(String action) {
  if (action == "grab") {
    // Sequência para pegar objeto: estender braço, fechar garra, levantar braço
    posArmLeft = 120;
    posArmRight = 120;
    applyServoPositions();
    delay(500);
    posGripper = 90; // Fechar garra
    applyServoPositions();
    delay(500);
    posArmLeft = 60;
    posArmRight = 60;
    applyServoPositions();
  } else if (action == "release") {
    posGripper = 0; // Abrir garra
    applyServoPositions();
  } else if (action == "look_left") {
    posHeadPan = 135;
    applyServoPositions();
  } else if (action == "look_right") {
    posHeadPan = 45;
    applyServoPositions();
  } else if (action == "look_center") {
    posHeadPan = 90;
    posHeadTilt = 90;
    applyServoPositions();
  } else if (action == "forward") {
    posDrive = 140; // Avançar
    applyServoPositions();
  } else if (action == "back") {
    posDrive = 40; // Recuar
    applyServoPositions();
  } else if (action == "stop") {
    posDrive = 90; // Parar
    applyServoPositions();
  } else if (action == "turn_left") {
    posDrive = 120;
    posHeadPan = 135;
    applyServoPositions();
  } else if (action == "turn_right") {
    posDrive = 60;
    posHeadPan = 45;
    applyServoPositions();
  }
}
