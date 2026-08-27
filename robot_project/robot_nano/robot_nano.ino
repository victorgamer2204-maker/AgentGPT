/*
 * robot_nano.ino
 * Firmware para Arduino Nano - Robô Humanoide Autônomo
 *
 * Comunicação via porta Serial (USB OTG conectado ao Tablet Android rodando Pydroid 3).
 * Recebe comandos em texto (ASCII) via Serial e controla servomotores e lê sensor ultrassônico.
 *
 * Comandos Suportados:
 *   - LOOK:pan,tilt     (ex: LOOK:90,45) - Movimento dos olhos / cabeça
 *   - ARM:angle         (ex: ARM:120)    - Braço para pegar/soltar objeto
 *   - MOVE:direction    (ex: MOVE:F, MOVE:B, MOVE:L, MOVE:R, MOVE:S) - Movimento/Desvio
 *   - PING              (retorna distância em cm lida do sensor ultrassônico HC-SR04)
 */

#include <Servo.h>

// Definindo os pinos dos Servomotores
const int PIN_SERVO_PAN  = 3;  // Olho/Cabeça horizontal (0 a 180 grs)
const int PIN_SERVO_TILT = 5;  // Olho/Cabeça vertical (0 a 180 grs)
const int PIN_SERVO_ARM  = 6;  // Braço (Pega / Garra)
const int PIN_SERVO_WALK = 9;  // Direção / Movimento das pernas ou base

// Definindo os pinos do Sensor Ultrassônico HC-SR04
const int PIN_TRIG = 11;
const int PIN_ECHO = 12;

// Objetos Servo
Servo servoPan;
Servo servoTilt;
Servo servoArm;
Servo servoWalk;

// Posições atuais dos servos
int posPan = 90;
int posTilt = 90;
int posArm = 0;
int posWalk = 90;

void setup() {
  // Inicialização da porta serial a 115200 bps para comunicação veloz com o Pydroid 3
  Serial.begin(115200);

  // Anexando os servos aos pinos
  servoPan.attach(PIN_SERVO_PAN);
  servoTilt.attach(PIN_SERVO_TILT);
  servoArm.attach(PIN_SERVO_ARM);
  servoWalk.attach(PIN_SERVO_WALK);

  // Configuração dos pinos do sensor ultrassônico
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  digitalWrite(PIN_TRIG, LOW);

  // Posicionamento inicial
  servoPan.write(posPan);
  servoTilt.write(posTilt);
  servoArm.write(posArm);
  servoWalk.write(posWalk);

  Serial.println("OK:ARDUINO_READY");
}

long lerDistanciaUltrassonica() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duracao = pulseIn(PIN_ECHO, HIGH, 30000); // Timeout em 30ms
  if (duracao == 0) {
    return 999; // Retorna valor alto se sem resposta/fora de alcance
  }
  long distanciaCm = duracao * 0.034 / 2;
  return distanciaCm;
}

void processarComando(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;

  if (cmd.startsWith("LOOK:")) {
    // Formato LOOK:pan,tilt
    int sep = cmd.indexOf(',');
    if (sep != -1) {
      int p = cmd.substring(5, sep).toInt();
      int t = cmd.substring(sep + 1).toInt();
      posPan = constrain(p, 0, 180);
      posTilt = constrain(t, 0, 180);
      servoPan.write(posPan);
      servoTilt.write(posTilt);
      Serial.print("ACK:LOOK:");
      Serial.print(posPan);
      Serial.print(",");
      Serial.println(posTilt);
    }
  } else if (cmd.startsWith("ARM:")) {
    // Formato ARM:angle
    int a = cmd.substring(4).toInt();
    posArm = constrain(a, 0, 180);
    servoArm.write(posArm);
    Serial.print("ACK:ARM:");
    Serial.println(posArm);
  } else if (cmd.startsWith("MOVE:")) {
    // Formato MOVE:F (Frente), MOVE:B (Trás), MOVE:L (Esquerda), MOVE:R (Direita), MOVE:S (Pare)
    char dir = cmd.charAt(5);
    if (dir == 'F') { posWalk = 120; }
    else if (dir == 'B') { posWalk = 60; }
    else if (dir == 'L') { posWalk = 150; }
    else if (dir == 'R') { posWalk = 30; }
    else { posWalk = 90; } // S (Stop)
    servoWalk.write(posWalk);
    Serial.print("ACK:MOVE:");
    Serial.println(dir);
  } else if (cmd == "PING") {
    long dist = lerDistanciaUltrassonica();
    Serial.print("DIST:");
    Serial.println(dist);
  } else {
    Serial.println("ERR:UNKNOWN_COMMAND");
  }
}

void loop() {
  if (Serial.available() > 0) {
    String cmd = Serial.readStringUntil('\n');
    processarComando(cmd);
  }
}
