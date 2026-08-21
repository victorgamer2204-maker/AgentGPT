/*
 * robot_nano.ino
 * Firmware para Arduino Nano - Robô Humanoide Autônomo
 *
 * Comunicação via Serial USB OTG com Pydroid 3 (Tablet Android).
 * Gerencia servomotores (visão/olhar, braços, locomoção) e sensor ultrassônico HC-SR04.
 */

#include <Servo.h>

// Definição dos pinos para Servomotores
const int PIN_SERVO_HEAD_PAN  = 5;  // Servo Olhar Horizontal (Pan)
const int PIN_SERVO_HEAD_TILT = 6;  // Servo Olhar Vertical (Tilt)
const int PIN_SERVO_ARM_LEFT  = 9;  // Servo Braço Esquerdo / Pega
const int PIN_SERVO_ARM_RIGHT = 10; // Servo Braço Direito / Pega
const int PIN_SERVO_STEER     = 11; // Servo Base / Locomoção / Quadril

// Definição dos pinos para Sensor Ultrassônico HC-SR04
const int PIN_TRIG = 2;
const int PIN_ECHO = 3;

// Objetos Servo
Servo servoHeadPan;
Servo servoHeadTilt;
Servo servoArmLeft;
Servo servoArmRight;
Servo servoSteer;

// Ângulos atuais
int angleHeadPan  = 90;
int angleHeadTilt = 90;
int angleArmLeft  = 90;
int angleArmRight = 90;
int angleSteer    = 90;

String inputBuffer = "";

void setup() {
  Serial.begin(115200);

  // Inicializa servos e define posições neutras (90 graus)
  servoHeadPan.attach(PIN_SERVO_HEAD_PAN);
  servoHeadTilt.attach(PIN_SERVO_HEAD_TILT);
  servoArmLeft.attach(PIN_SERVO_ARM_LEFT);
  servoArmRight.attach(PIN_SERVO_ARM_RIGHT);
  servoSteer.attach(PIN_SERVO_STEER);

  servoHeadPan.write(angleHeadPan);
  servoHeadTilt.write(angleHeadTilt);
  servoArmLeft.write(angleArmLeft);
  servoArmRight.write(angleArmRight);
  servoSteer.write(angleSteer);

  // Configuração do sensor de distância
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  digitalWrite(PIN_TRIG, LOW);

  Serial.println("READY:Arduino Nano Humanoide Inicializado");
}

long readDistanceCM() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duration = pulseIn(PIN_ECHO, HIGH, 30000); // Timeout em 30ms (~5 metros max)
  if (duration == 0) {
    return 400; // Valor de segurança quando fora de alcance
  }
  long distance = duration * 0.0343 / 2;
  return distance;
}

void processCommand(String command) {
  command.trim();
  if (command.length() == 0) return;

  if (command == "PING") {
    Serial.println("PONG");
  }
  else if (command == "DIST") {
    long dist = readDistanceCM();
    Serial.print("DIST:");
    Serial.println(dist);
  }
  else if (command.startsWith("MOVE:")) {
    // Formato: MOVE:<servo_id>:<angle>
    // servo_id: 0=HeadPan, 1=HeadTilt, 2=ArmLeft, 3=ArmRight, 4=Steer
    int firstColon = command.indexOf(':');
    int secondColon = command.indexOf(':', firstColon + 1);
    if (firstColon != -1 && secondColon != -1) {
      int id = command.substring(firstColon + 1, secondColon).toInt();
      int angle = command.substring(secondColon + 1).toInt();
      angle = constrain(angle, 0, 180);

      switch(id) {
        case 0:
          angleHeadPan = angle;
          servoHeadPan.write(angleHeadPan);
          break;
        case 1:
          angleHeadTilt = angle;
          servoHeadTilt.write(angleHeadTilt);
          break;
        case 2:
          angleArmLeft = angle;
          servoArmLeft.write(angleArmLeft);
          break;
        case 3:
          angleArmRight = angle;
          servoArmRight.write(angleArmRight);
          break;
        case 4:
          angleSteer = angle;
          servoSteer.write(angleSteer);
          break;
      }
      Serial.print("ACK:MOVE:");
      Serial.print(id);
      Serial.print(":");
      Serial.println(angle);
    }
  }
  else if (command.startsWith("ALL:")) {
    // Formato: ALL:<pan>,<tilt>,<armL>,<armR>,<steer>
    int colonIdx = command.indexOf(':');
    String vals = command.substring(colonIdx + 1);

    int p1 = vals.indexOf(',');
    int p2 = vals.indexOf(',', p1 + 1);
    int p3 = vals.indexOf(',', p2 + 1);
    int p4 = vals.indexOf(',', p3 + 1);

    if (p1 != -1 && p2 != -1 && p3 != -1 && p4 != -1) {
      angleHeadPan  = constrain(vals.substring(0, p1).toInt(), 0, 180);
      angleHeadTilt = constrain(vals.substring(p1 + 1, p2).toInt(), 0, 180);
      angleArmLeft  = constrain(vals.substring(p2 + 1, p3).toInt(), 0, 180);
      angleArmRight = constrain(vals.substring(p3 + 1, p4).toInt(), 0, 180);
      angleSteer    = constrain(vals.substring(p4 + 1).toInt(), 0, 180);

      servoHeadPan.write(angleHeadPan);
      servoHeadTilt.write(angleHeadTilt);
      servoArmLeft.write(angleArmLeft);
      servoArmRight.write(angleArmRight);
      servoSteer.write(angleSteer);

      Serial.println("ACK:ALL");
    }
  }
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
