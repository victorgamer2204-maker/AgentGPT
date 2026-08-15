/*
  robot_nano.ino - Firmware para Robô Humanoide Autônomo (Arduino Nano)

  Componentes Suportados:
  - Servomotores para Articulações (Cabeça Pan/Tilt, Braços, Garra/Pega)
  - Sensor Ultrassônico HC-SR04 (Medição de Distância para Desvio de Obstáculos)
  - Comunicação Serial via USB OTG com Tablet/Android (Pydroid 3)
*/

#include <Servo.h>

// Definir pinos dos servomotores
#define PIN_HEAD_PAN  3   // Giro horizontal da cabeça (Olhar)
#define PIN_HEAD_TILT 5   // Giro vertical da cabeça
#define PIN_ARM_LEFT  6   // Braço esquerdo
#define PIN_ARM_RIGHT 9   // Braço direito
#define PIN_GRIPPER   10  // Garra para pegar objetos (Pega)

// Definir pinos do sensor ultrassônico HC-SR04
#define PIN_TRIG 11
#define PIN_ECHO 12

// Objetos Servo
Servo headPanServo;
Servo headTiltServo;
Servo armLeftServo;
Servo armRightServo;
Servo gripperServo;

// Posições atuais em graus
int headPanPos = 90;
int headTiltPos = 90;
int armLeftPos = 90;
int armRightPos = 90;
int gripperPos = 0;

void setup() {
  Serial.begin(115200);

  // Inicializar Servos
  headPanServo.attach(PIN_HEAD_PAN);
  headTiltServo.attach(PIN_HEAD_TILT);
  armLeftServo.attach(PIN_ARM_LEFT);
  armRightServo.attach(PIN_ARM_RIGHT);
  gripperServo.attach(PIN_GRIPPER);

  // Posição inicial neutra
  moveToPosition(90, 90, 90, 90, 0);

  // Configuração dos pinos HC-SR04
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  digitalWrite(PIN_TRIG, LOW);

  Serial.println("READY:Robo Humanoide Nano Inicializado");
}

long readUltrasonicDistanceCM() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duration = pulseIn(PIN_ECHO, HIGH, 30000); // Timeout em 30ms (~5 metros)
  if (duration == 0) {
    return 999; // Sem retorno ou fora de alcance
  }
  long distanceCm = duration * 0.034 / 2;
  return distanceCm;
}

void moveToPosition(int pan, int tilt, int armL, int armR, int grip) {
  headPanPos = constrain(pan, 0, 180);
  headTiltPos = constrain(tilt, 0, 180);
  armLeftPos = constrain(armL, 0, 180);
  armRightPos = constrain(armR, 0, 180);
  gripperPos = constrain(grip, 0, 180);

  headPanServo.write(headPanPos);
  headTiltServo.write(headTiltPos);
  armLeftServo.write(armLeftPos);
  armRightServo.write(armRightPos);
  gripperServo.write(gripperPos);
}

void processCommand(String command) {
  command.trim();
  if (command.length() == 0) return;

  if (command == "PING") {
    Serial.println("PONG");
  } else if (command == "DIST") {
    long dist = readUltrasonicDistanceCM();
    Serial.print("DIST:");
    Serial.println(dist);
  } else if (command.startsWith("POSE:")) {
    // Formato: POSE:<pan>:<tilt>:<arm_l>:<arm_r>:<gripper>
    int firstColon = command.indexOf(':');
    int secondColon = command.indexOf(':', firstColon + 1);
    int thirdColon = command.indexOf(':', secondColon + 1);
    int fourthColon = command.indexOf(':', thirdColon + 1);
    int fifthColon = command.indexOf(':', fourthColon + 1);

    if (secondColon != -1 && thirdColon != -1 && fourthColon != -1 && fifthColon != -1) {
      int pan = command.substring(firstColon + 1, secondColon).toInt();
      int tilt = command.substring(secondColon + 1, thirdColon).toInt();
      int armL = command.substring(thirdColon + 1, fourthColon).toInt();
      int armR = command.substring(fourthColon + 1, fifthColon).toInt();
      int grip = command.substring(fifthColon + 1).toInt();

      moveToPosition(pan, tilt, armL, armR, grip);
      Serial.println("OK:POSE");
    } else {
      Serial.println("ERR:INVALID_POSE_FORMAT");
    }
  } else if (command.startsWith("SERVO:")) {
    // Formato: SERVO:<pin>:<angle>
    int firstColon = command.indexOf(':');
    int secondColon = command.indexOf(':', firstColon + 1);
    if (secondColon != -1) {
      int pin = command.substring(firstColon + 1, secondColon).toInt();
      int angle = command.substring(secondColon + 1).toInt();
      angle = constrain(angle, 0, 180);

      if (pin == PIN_HEAD_PAN) { headPanPos = angle; headPanServo.write(angle); }
      else if (pin == PIN_HEAD_TILT) { headTiltPos = angle; headTiltServo.write(angle); }
      else if (pin == PIN_ARM_LEFT) { armLeftPos = angle; armLeftServo.write(angle); }
      else if (pin == PIN_ARM_RIGHT) { armRightPos = angle; armRightServo.write(angle); }
      else if (pin == PIN_GRIPPER) { gripperPos = angle; gripperServo.write(angle); }

      Serial.println("OK:SERVO");
    } else {
      Serial.println("ERR:INVALID_SERVO_FORMAT");
    }
  } else {
    Serial.println("ERR:UNKNOWN_COMMAND");
  }
}

void loop() {
  if (Serial.available() > 0) {
    String incoming = Serial.readStringUntil('\n');
    processCommand(incoming);
  }
  delay(10);
}
