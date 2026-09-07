/*
 * Sketch para Arduino Nano - Robô Humanoide Autônomo
 *
 * Conectado via USB OTG ao Tablet Android (rodando Pydroid 3).
 * Recebe comandos seriais para mover servomotores e envia dados de sensores
 * (ex: distância via HC-SR04) para o sistema de visão/IA Python.
 */

#include <Servo.h>

// Definição dos pino dos Servomotores
#define PIN_SERVO_HEAD_PAN   3   // Cabeça - Pan (Esquerda/Direita)
#define PIN_SERVO_HEAD_TILT  5   // Cabeça - Tilt (Cima/Baixo)
#define PIN_SERVO_ARM_L      6   // Braço Esquerdo
#define PIN_SERVO_ARM_R      9   // Braço Direito
#define PIN_SERVO_GRIP_L     10  // Garra/Mão Esquerda
#define PIN_SERVO_GRIP_R     11  // Garra/Mão Direita

// Definição dos pinos do Sensor Ultrassônico HC-SR04
#define PIN_TRIG 2
#define PIN_ECHO 4

// Objetos Servo
Servo servoHeadPan;
Servo servoHeadTilt;
Servo servoArmL;
Servo servoArmR;
Servo servoGripL;
Servo servoGripR;

// Posições atuais dos servos (em graus, inicializado em 90)
int posHeadPan = 90;
int posHeadTilt = 90;
int posArmL = 90;
int posArmR = 90;
int posGripL = 90;
int posGripR = 90;

String inputBuffer = "";

void setup() {
  Serial.begin(115200);

  // Configuração dos Pinos Ultrassônicos
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  // Associação dos Servos aos pinos PWM
  servoHeadPan.attach(PIN_SERVO_HEAD_PAN);
  servoHeadTilt.attach(PIN_SERVO_HEAD_TILT);
  servoArmL.attach(PIN_SERVO_ARM_L);
  servoArmR.attach(PIN_SERVO_ARM_R);
  servoGripL.attach(PIN_SERVO_GRIP_L);
  servoGripR.attach(PIN_SERVO_GRIP_R);

  // Define posições iniciais seguras
  moverServos(90, 90, 90, 90, 90, 90);

  Serial.println("READY:Arduino Nano Humanoid Online");
}

void loop() {
  // Leitura de comandos vindos do Python / Pydroid via Serial OTG
  while (Serial.available() > 0) {
    char ch = (char)Serial.read();
    if (ch == '\n' || ch == '\r') {
      if (inputBuffer.length() > 0) {
        processarComando(inputBuffer);
        inputBuffer = "";
      }
    } else {
      inputBuffer += ch;
    }
  }

  // Leitura periódica da distância ultrassônica
  static unsigned long lastDistanceCheck = 0;
  if (millis() - lastDistanceCheck > 200) { // A cada 200ms
    lastDistanceCheck = millis();
    long distance = lerDistanciaCM();
    Serial.print("DIST:");
    Serial.println(distance);
  }
}

// Mede distância usando HC-SR04 em centímetros
long lerDistanciaCM() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duration = pulseIn(PIN_ECHO, HIGH, 25000); // Timeout em 25ms (~4 metros)
  if (duration == 0) return 400; // Sem eco = livre
  return duration * 0.034 / 2;
}

// Move todos os servos de uma vez
void moverServos(int pan, int tilt, int armL, int armR, int gripL, int gripR) {
  posHeadPan = constrain(pan, 0, 180);
  posHeadTilt = constrain(tilt, 0, 180);
  posArmL = constrain(armL, 0, 180);
  posArmR = constrain(armR, 0, 180);
  posGripL = constrain(gripL, 0, 180);
  posGripR = constrain(gripR, 0, 180);

  servoHeadPan.write(posHeadPan);
  servoHeadTilt.write(posHeadTilt);
  servoArmL.write(posArmL);
  servoArmR.write(posArmR);
  servoGripL.write(posGripL);
  servoGripR.write(posGripR);
}

// Processa o protocolo de mensagens recebido via Serial
// Formatos suportados:
// 1) "M:pan:tilt:armL:armR:gripL:gripR" -> Mover todos os motores
// 2) "S:id:angulo" -> Mover servo específico (id: 0=Pan, 1=Tilt, 2=ArmL, 3=ArmR, 4=GripL, 5=GripR)
// 3) "PING" -> Responde com "PONG"
void processarComando(String cmd) {
  cmd.trim();
  if (cmd.startsWith("M:")) {
    // Exemplo: M:90:90:45:135:0:0
    int first = cmd.indexOf(':');
    int parts[6];
    int current = first + 1;
    for (int i = 0; i < 6; i++) {
      int next = cmd.indexOf(':', current);
      if (next == -1 && i == 5) {
        parts[i] = cmd.substring(current).toInt();
      } else if (next != -1) {
        parts[i] = cmd.substring(current, next).toInt();
        current = next + 1;
      } else {
        parts[i] = 90;
      }
    }
    moverServos(parts[0], parts[1], parts[2], parts[3], parts[4], parts[5]);
    Serial.println("ACK:MOVE_OK");
  } else if (cmd.startsWith("S:")) {
    // Exemplo: S:0:120 (Mover servo 0 para 120 graus)
    int firstIndex = cmd.indexOf(':');
    int secondIndex = cmd.indexOf(':', firstIndex + 1);
    if (firstIndex != -1 && secondIndex != -1) {
      int servoId = cmd.substring(firstIndex + 1, secondIndex).toInt();
      int angle = cmd.substring(secondIndex + 1).toInt();
      angle = constrain(angle, 0, 180);

      switch (servoId) {
        case 0: servoHeadPan.write(angle); posHeadPan = angle; break;
        case 1: servoHeadTilt.write(angle); posHeadTilt = angle; break;
        case 2: servoArmL.write(angle); posArmL = angle; break;
        case 3: servoArmR.write(angle); posArmR = angle; break;
        case 4: servoGripL.write(angle); posGripL = angle; break;
        case 5: servoGripR.write(angle); posGripR = angle; break;
      }
      Serial.println("ACK:SERVO_OK");
    }
  } else if (cmd.equalsIgnoreCase("PING")) {
    Serial.println("PONG");
  } else if (cmd.equalsIgnoreCase("DIST")) {
    long d = lerDistanciaCM();
    Serial.print("DIST:");
    Serial.println(d);
  } else {
    Serial.println("ERR:UNKNOWN_CMD");
  }
}
