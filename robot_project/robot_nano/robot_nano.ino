/*
 * Firmware para Robô Humanoide - Arduino Nano
 *
 * Este sketch gerencia a comunicação Serial via USB OTG com o Pydroid 3 (Tablet Android),
 * controla os servomotores para movimentos de cabeça (olhar), braços/garra (pegar) e pernas/base (desviar),
 * e realiza a leitura do sensor ultrassônico HC-SR04 para detecção de obstáculos.
 *
 * Protocolo Serial (9600 bps):
 * - Comando para mover servo:  SERVO:<pino>:<angulo>
 * - Comando para ler distância: DISTANCE
 * - Comando de teste:          PING
 *
 * Respostas:
 * - DISTANCE:<valor_cm>
 * - PONG
 * - OK:<comando>
 * - ERROR:<mensagem>
 */

#include <Servo.h>

// Definição de Pinos do Sensor Ultrassônico HC-SR04
const int TRIG_PIN = 12;
const int ECHO_PIN = 11;

// Suporte para até 6 servomotores
const int MAX_SERVOS = 6;
Servo servos[MAX_SERVOS];
int servoPins[MAX_SERVOS] = {3, 5, 6, 9, 10, 13}; // Pinos PWM comuns no Nano
bool servoAttached[MAX_SERVOS] = {false, false, false, false, false, false};

String inputBuffer = "";

void setup() {
  Serial.begin(9600);

  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  digitalWrite(TRIG_PIN, LOW);

  // Inicializa a buffer de comandos
  inputBuffer.reserve(64);

  // Anexa servos padrão em posições neutras (90 graus)
  for (int i = 0; i < MAX_SERVOS; i++) {
    servos[i].attach(servoPins[i]);
    servos[i].write(90);
    servoAttached[i] = true;
  }

  Serial.println("SYSTEM:READY");
}

void loop() {
  // Verificação de recebimento de comandos via Serial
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

// Leitura de distância em cm com HC-SR04
long getDistanceCM() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  long duration = pulseIn(ECHO_PIN, HIGH, 30000); // Timeout 30ms (~5 metros)
  if (duration == 0) {
    return -1; // Sem eco ou fora do alcance
  }
  return duration * 0.0343 / 2;
}

// Processamento dos comandos recebidos via Serial
void processCommand(String cmd) {
  cmd.trim();

  if (cmd == "PING") {
    Serial.println("PONG");
  }
  else if (cmd == "DISTANCE") {
    long dist = getDistanceCM();
    Serial.print("DISTANCE:");
    Serial.println(dist);
  }
  else if (cmd.startsWith("SERVO:")) {
    // Formato esperado: SERVO:<pino>:<angulo>
    int firstColon = cmd.indexOf(':');
    int secondColon = cmd.indexOf(':', firstColon + 1);

    if (firstColon != -1 && secondColon != -1) {
      int pin = cmd.substring(firstColon + 1, secondColon).toInt();
      int angle = cmd.substring(secondColon + 1).toInt();

      if (angle < 0) angle = 0;
      if (angle > 180) angle = 180;

      int idx = -1;
      for (int i = 0; i < MAX_SERVOS; i++) {
        if (servoPins[i] == pin) {
          idx = i;
          break;
        }
      }

      if (idx != -1) {
        if (!servoAttached[idx]) {
          servos[idx].attach(servoPins[idx]);
          servoAttached[idx] = true;
        }
        servos[idx].write(angle);
        Serial.print("OK:SERVO_MOVED:");
        Serial.print(pin);
        Serial.print(":");
        Serial.println(angle);
      } else {
        Serial.print("ERROR:INVALID_PIN:");
        Serial.println(pin);
      }
    } else {
      Serial.println("ERROR:MALFORMED_SERVO_COMMAND");
    }
  }
  else {
    Serial.print("ERROR:UNKNOWN_COMMAND:");
    Serial.println(cmd);
  }
}
