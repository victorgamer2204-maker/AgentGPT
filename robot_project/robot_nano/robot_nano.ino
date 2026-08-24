/*
 * Firmware Arduino Nano para Robô Humanoide Autônomo
 * Comunicação via Serial USB (115200 baud) com Android / Pydroid 3 (USB OTG)
 *
 * Mapeamento dos Servomotores:
 * - D3: Head Pan (Olhar Direita/Esquerda)
 * - D5: Head Tilt (Olhar Cima/Baixo)
 * - D6: Arm Left (Braço Esquerdo)
 * - D9: Arm Right (Braço Direito)
 * - D10: Gripper (Garra / Pegar)
 * - D11: Locomoção / Roda Esquerda ou Coxa
 * - D12: Locomoção / Roda Direita ou Coxa
 *
 * Sensor Ultrassônico HC-SR04:
 * - D7: Trig Pin
 * - D8: Echo Pin
 */

#include <Servo.h>

// Definindo Servos
Servo servoHeadPan;
Servo servoHeadTilt;
Servo servoArmLeft;
Servo servoArmRight;
Servo servoGripper;
Servo servoDriveLeft;
Servo servoDriveRight;

// Pinos do Sensor Ultrassônico
const int TRIG_PIN = 7;
const int ECHO_PIN = 8;

// Pinos dos Servos
const int PIN_HEAD_PAN   = 3;
const int PIN_HEAD_TILT  = 5;
const int PIN_ARM_LEFT   = 6;
const int PIN_ARM_RIGHT  = 9;
const int PIN_GRIPPER    = 10;
const int PIN_DRIVE_LEFT  = 11;
const int PIN_DRIVE_RIGHT = 12;

// Armazenamento da distância lida
long lastDistanceMeasurementTime = 0;
const long DISTANCE_READ_INTERVAL = 200; // ms

void setup() {
  Serial.begin(115200);

  // Anexa servos aos pinos
  servoHeadPan.attach(PIN_HEAD_PAN);
  servoHeadTilt.attach(PIN_HEAD_TILT);
  servoArmLeft.attach(PIN_ARM_LEFT);
  servoArmRight.attach(PIN_ARM_RIGHT);
  servoGripper.attach(PIN_GRIPPER);
  servoDriveLeft.attach(PIN_DRIVE_LEFT);
  servoDriveRight.attach(PIN_DRIVE_RIGHT);

  // Configuração inicial das posições neutras
  servoHeadPan.write(90);
  servoHeadTilt.write(90);
  servoArmLeft.write(90);
  servoArmRight.write(90);
  servoGripper.write(0); // Garra aberta
  servoDriveLeft.write(90); // Parado (servo 360 ou 180 neutro)
  servoDriveRight.write(90);

  // Configuração do sensor ultrassônico
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);

  Serial.println("SYSTEM_READY");
}

void loop() {
  // Leitura de comandos da Serial
  if (Serial.available() > 0) {
    String command = Serial.readStringUntil('\n');
    command.trim();
    if (command.length() > 0) {
      processCommand(command);
    }
  }

  // Leitura periódica da distância
  if (millis() - lastDistanceMeasurementTime >= DISTANCE_READ_INTERVAL) {
    lastDistanceMeasurementTime = millis();
    float dist = readUltrasonicDistance();
    Serial.print("DIST:");
    Serial.println(dist);
  }
}

float readUltrasonicDistance() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  long duration = pulseIn(ECHO_PIN, HIGH, 30000); // Timeout 30ms (~5 metros)
  if (duration == 0) {
    return 400.0; // Sem obstáculo detectado dentro do limite
  }
  return (duration * 0.0343) / 2.0;
}

void processCommand(String cmd) {
  if (cmd == "PING") {
    Serial.println("PONG");
    return;
  }

  // Formato: SERVO:<ID>:<ANGULO>
  // Exemplos: SERVO:HEAD_PAN:90, SERVO:GRIPPER:40
  if (cmd.startsWith("SERVO:")) {
    int firstColon = cmd.indexOf(':');
    int secondColon = cmd.indexOf(':', firstColon + 1);

    if (firstColon != -1 && secondColon != -1) {
      String servoId = cmd.substring(firstColon + 1, secondColon);
      int angle = cmd.substring(secondColon + 1).toInt();
      angle = constrain(angle, 0, 180);

      if (servoId == "HEAD_PAN") {
        servoHeadPan.write(angle);
      } else if (servoId == "HEAD_TILT") {
        servoHeadTilt.write(angle);
      } else if (servoId == "ARM_LEFT") {
        servoArmLeft.write(angle);
      } else if (servoId == "ARM_RIGHT") {
        servoArmRight.write(angle);
      } else if (servoId == "GRIPPER") {
        servoGripper.write(angle);
      } else if (servoId == "DRIVE_LEFT") {
        servoDriveLeft.write(angle);
      } else if (servoId == "DRIVE_RIGHT") {
        servoDriveRight.write(angle);
      }
      Serial.print("ACK:");
      Serial.println(cmd);
    }
  }
  // Formato de movimento predefinido: MOVE:<DIRECAO>
  else if (cmd.startsWith("MOVE:")) {
    String direction = cmd.substring(5);
    if (direction == "FORWARD") {
      servoDriveLeft.write(180);
      servoDriveRight.write(0);
    } else if (direction == "BACKWARD") {
      servoDriveLeft.write(0);
      servoDriveRight.write(180);
    } else if (direction == "LEFT") {
      servoDriveLeft.write(0);
      servoDriveRight.write(0);
    } else if (direction == "RIGHT") {
      servoDriveLeft.write(180);
      servoDriveRight.write(180);
    } else if (direction == "STOP") {
      servoDriveLeft.write(90);
      servoDriveRight.write(90);
    } else if (direction == "GRAB") {
      servoArmLeft.write(140);
      servoArmRight.write(40);
      servoGripper.write(90); // Fechar garra
    } else if (direction == "RELEASE") {
      servoGripper.write(0);  // Abrir garra
      servoArmLeft.write(90);
      servoArmRight.write(90);
    }
    Serial.print("ACK:");
    Serial.println(cmd);
  }
}
