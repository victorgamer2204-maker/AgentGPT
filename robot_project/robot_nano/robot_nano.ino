/*
  Robot Nano Controller - Sketch para Arduino Nano
  Robô Humanoide Autônomo (Interface Pydroid 3 via USB Serial OTG)

  Mapeamento de Pinos:
  - Servo 0 (Olhar Horizontal - Pan): Pino D3
  - Servo 1 (Olhar Vertical - Tilt): Pino D5
  - Servo 2 (Braço / Garra Esquerda): Pino D6
  - Servo 3 (Braço / Garra Direita): Pino D9
  - Servo 4 (Movimento Motor Esquerdo): Pino D10
  - Servo 5 (Movimento Motor Direito): Pino D11

  Sensor Ultrassônico HC-SR04:
  - Trig Pin: D7
  - Echo Pin: D8
*/

#include <Servo.h>

// Definindo os pinos dos servos
const int SERVO_PAN_PIN = 3;
const int SERVO_TILT_PIN = 5;
const int SERVO_ARM_L_PIN = 6;
const int SERVO_ARM_R_PIN = 9;
const int SERVO_MOTOR_L_PIN = 10;
const int SERVO_MOTOR_R_PIN = 11;

// Definindo os pinos do Sensor Ultrassônico
const int TRIG_PIN = 7;
const int ECHO_PIN = 8;

// Objetos Servo
Servo servoPan;
Servo servoTilt;
Servo servoArmL;
Servo servoArmR;
Servo servoMotorL;
Servo servoMotorR;

// Variáveis para medição ultrassônica sem travamento
unsigned long lastPingTime = 0;
const unsigned long PING_INTERVAL = 100; // a cada 100ms envia distância

void setup() {
  Serial.begin(115200);

  // Conecta os servomotores
  servoPan.attach(SERVO_PAN_PIN);
  servoTilt.attach(SERVO_TILT_PIN);
  servoArmL.attach(SERVO_ARM_L_PIN);
  servoArmR.attach(SERVO_ARM_R_PIN);
  servoMotorL.attach(SERVO_MOTOR_L_PIN);
  servoMotorR.attach(SERVO_MOTOR_R_PIN);

  // Posicionamento inicial seguro (em graus)
  servoPan.write(90);      // Olhando para frente
  servoTilt.write(90);     // Olhando reto
  servoArmL.write(0);      // Garra aberta/recolhida
  servoArmR.write(0);      // Garra aberta/recolhida
  servoMotorL.write(90);   // Parado (se for servo de rotação contínua) ou neutro
  servoMotorR.write(90);   // Parado

  // Configuração dos pinos do HC-SR04
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  digitalWrite(TRIG_PIN, LOW);

  Serial.println("SYSTEM_READY");
}

float measureDistanceCM() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  long duration = pulseIn(ECHO_PIN, HIGH, 25000); // Timeout 25ms (~4m)
  if (duration == 0) {
    return 400.0; // Distância máxima padrão se não responder
  }
  return duration * 0.0343 / 2.0;
}

void processCommand(String command) {
  command.trim();
  if (command.length() == 0) return;

  // Comando LOOK <pan> <tilt>
  if (command.startsWith("LOOK")) {
    int space1 = command.indexOf(' ');
    int space2 = command.indexOf(' ', space1 + 1);
    if (space1 != -1 && space2 != -1) {
      int pan = command.substring(space1 + 1, space2).toInt();
      int tilt = command.substring(space2 + 1).toInt();
      pan = constrain(pan, 0, 180);
      tilt = constrain(tilt, 0, 180);
      servoPan.write(pan);
      servoTilt.write(tilt);
      Serial.print("ACK LOOK "); Serial.print(pan); Serial.print(" "); Serial.println(tilt);
    }
  }
  // Comando MOVE <esq_angulo_ou_velocidade> <dir_angulo_ou_velocidade>
  else if (command.startsWith("MOVE")) {
    int space1 = command.indexOf(' ');
    int space2 = command.indexOf(' ', space1 + 1);
    if (space1 != -1 && space2 != -1) {
      int left = command.substring(space1 + 1, space2).toInt();
      int right = command.substring(space2 + 1).toInt();
      left = constrain(left, 0, 180);
      right = constrain(right, 0, 180);
      servoMotorL.write(left);
      servoMotorR.write(right);
      Serial.print("ACK MOVE "); Serial.print(left); Serial.print(" "); Serial.println(right);
    }
  }
  // Comando GRIP <angulo_esq> <angulo_dir> ou GRIP <0|1>
  else if (command.startsWith("GRIP")) {
    int space1 = command.indexOf(' ');
    int space2 = command.indexOf(' ', space1 + 1);
    if (space1 != -1) {
      if (space2 != -1) {
        int armL = command.substring(space1 + 1, space2).toInt();
        int armR = command.substring(space2 + 1).toInt();
        servoArmL.write(constrain(armL, 0, 180));
        servoArmR.write(constrain(armR, 0, 180));
      } else {
        int state = command.substring(space1 + 1).toInt();
        int angle = (state == 1) ? 90 : 0; // 1 = Fechar/Pegar, 0 = Abrir/Soltar
        servoArmL.write(angle);
        servoArmR.write(angle);
      }
      Serial.println("ACK GRIP");
    }
  }
  // Comando SERVO <id> <angulo>
  else if (command.startsWith("SERVO")) {
    int space1 = command.indexOf(' ');
    int space2 = command.indexOf(' ', space1 + 1);
    if (space1 != -1 && space2 != -1) {
      int id = command.substring(space1 + 1, space2).toInt();
      int angle = command.substring(space2 + 1).toInt();
      angle = constrain(angle, 0, 180);
      switch(id) {
        case 0: servoPan.write(angle); break;
        case 1: servoTilt.write(angle); break;
        case 2: servoArmL.write(angle); break;
        case 3: servoArmR.write(angle); break;
        case 4: servoMotorL.write(angle); break;
        case 5: servoMotorR.write(angle); break;
      }
      Serial.print("ACK SERVO "); Serial.print(id); Serial.print(" "); Serial.println(angle);
    }
  }
  // Comando PING
  else if (command.equalsIgnoreCase("PING")) {
    Serial.println("PONG");
  }
  // Comando DIST (solicita leitura da distância imediatamente)
  else if (command.equalsIgnoreCase("DIST")) {
    float dist = measureDistanceCM();
    Serial.print("DIST "); Serial.println(dist, 1);
  }
}

void loop() {
  // Leitura de comandos Seriais vindos do Tablet/Pydroid 3
  if (Serial.available() > 0) {
    String input = Serial.readStringUntil('\n');
    processCommand(input);
  }

  // Telemetria automática da distância ultrassônica
  unsigned long now = millis();
  if (now - lastPingTime >= PING_INTERVAL) {
    lastPingTime = now;
    float distance = measureDistanceCM();
    Serial.print("TELEMETRY DIST ");
    Serial.println(distance, 1);
  }
}
