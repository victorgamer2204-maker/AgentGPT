/*
 * Sketch Arduino Nano para Robô Humanoide Autônomo
 *
 * Recebe comandos de ângulos para servomotores via comunicação Serial (USB OTG com Pydroid 3)
 * e realiza a leitura contínua do sensor ultrassônico HC-SR04, enviando a distância em cm de volta via Serial.
 *
 * Formato dos comandos recebidos via Serial:
 *   SERVO:<pino>:<angulo>\n   Exemplo: SERVO:3:90\n
 *
 * Formato da resposta enviada via Serial:
 *   DIST:<distancia_cm>\n
 */

#include <Servo.h>

// Definições de pinos para os servomotores (Kit iniciante com múltiplos servos)
const int NUM_SERVOS = 6;
const int SERVO_PINS[NUM_SERVOS] = {3, 5, 6, 9, 10, 11};
Servo servos[NUM_SERVOS];

// Definições para o sensor ultrassônico HC-SR04
const int TRIG_PIN = 7;
const int ECHO_PIN = 8;

unsigned long lastSensorRead = 0;
const unsigned long SENSOR_INTERVAL = 100; // Leitura a cada 100ms

void setup() {
  Serial.begin(115200);

  // Inicialização dos servomotores nos pinos definidos
  for (int i = 0; i < NUM_SERVOS; i++) {
    servos[i].attach(SERVO_PINS[i]);
    servos[i].write(90); // Posição neutra inicial (90 graus)
  }

  // Configuração dos pinos do sensor ultrassônico
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  digitalWrite(TRIG_PIN, LOW);
}

void processSerialCommand(String cmd) {
  cmd.trim();
  if (cmd.startsWith("SERVO:")) {
    int firstColon = cmd.indexOf(':');
    int secondColon = cmd.indexOf(':', firstColon + 1);
    if (firstColon != -1 && secondColon != -1) {
      int pin = cmd.substring(firstColon + 1, secondColon).toInt();
      int angle = cmd.substring(secondColon + 1).toInt();
      angle = constrain(angle, 0, 180);

      for (int i = 0; i < NUM_SERVOS; i++) {
        if (SERVO_PINS[i] == pin) {
          servos[i].write(angle);
          break;
        }
      }
    }
  }
}

long readDistance() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  long duration = pulseIn(ECHO_PIN, HIGH, 30000); // Timeout em 30ms (~5 metros max)
  if (duration == 0) {
    return 999; // Distância padrão para timeout / sem obstáculo detectado
  }
  return duration * 0.034 / 2;
}

void loop() {
  // Leitura e processamento dos comandos Serial recebidos do Android / Pydroid 3
  if (Serial.available() > 0) {
    String cmd = Serial.readStringUntil('\n');
    processSerialCommand(cmd);
  }

  // Leitura periódica do sensor ultrassônico e envio via Serial
  unsigned long now = millis();
  if (now - lastSensorRead >= SENSOR_INTERVAL) {
    lastSensorRead = now;
    long dist = readDistance();
    Serial.print("DIST:");
    Serial.println(dist);
  }
}
