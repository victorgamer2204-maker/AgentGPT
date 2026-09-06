/*
 * Robot Nano Sketch - Controlador Servo e Sensores
 *
 * Este sketch roda no Arduino Nano para controlar servomotores e ler
 * dados de distância do sensor ultrassônico HC-SR04, comunicando-se
 * via Serial (USB OTG) com o Pydroid 3 no tablet Android.
 *
 * Mapeamento de Servos:
 * - Servo Olhar/Cabeça Pan (Pan/Tilt)
 * - Servo Olhar/Cabeça Tilt
 * - Servo Braço Direito (Pega)
 * - Servo Braço Esquerdo
 * - Servo Base / Locomoção
 *
 * Protocolo Serial (115200 baud):
 * Entrada de Pydroid: "S<id>,<angulo>\n"  Ex: "S0,90\n"
 * Saída para Pydroid: "DIST:<cm>\n"       Ex: "DIST:25.4\n"
 */

#include <Servo.h>

// Definir pinos do Sensor HC-SR04
const int TRIG_PIN = 2;
const int ECHO_PIN = 3;

// Definir Servos e Pinos
const int NUM_SERVOS = 5;
Servo servos[NUM_SERVOS];
const int SERVO_PINS[NUM_SERVOS] = {5, 6, 9, 10, 11}; // Pinos PWM do Arduino Nano

// Variáveis para leitura serial sem bloqueio
String inputBuffer = "";

// Variáveis de tempo para envio do sensor ultrassônico
unsigned long lastSensorRead = 0;
const unsigned long SENSOR_INTERVAL = 100; // a cada 100ms

float lerDistanciaUltrassonica() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  long duration = pulseIn(ECHO_PIN, HIGH, 30000); // timeout 30ms (~5 metros)
  if (duration == 0) {
    return 400.0; // Distância máxima / fora de alcance
  }
  float distanceCm = (duration * 0.0343) / 2.0;
  return distanceCm;
}

void processarComando(String cmd) {
  cmd.trim();
  if (cmd.startsWith("S")) {
    // Comando do formato: S<index>,<angulo>
    int commaIndex = cmd.indexOf(',');
    if (commaIndex > 1) {
      int servoIdx = cmd.substring(1, commaIndex).toInt();
      int angle = cmd.substring(commaIndex + 1).toInt();

      if (servoIdx >= 0 && servoIdx < NUM_SERVOS) {
        angle = constrain(angle, 0, 180);
        servos[servoIdx].write(angle);
      }
    }
  } else if (cmd == "PING") {
    Serial.println("PONG");
  }
}

void setup() {
  Serial.begin(115200);

  // Inicializar sensor ultrassônico
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);

  // Inicializar servomotores
  for (int i = 0; i < NUM_SERVOS; i++) {
    servos[i].attach(SERVO_PINS[i]);
    servos[i].write(90); // Posição neutra inicial (90 graus)
  }

  Serial.println("READY:Arduino Nano Robô Humanoide Inicializado");
}

void loop() {
  // Processar dados seriais recebidos do Android / Pydroid 3
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n') {
      processarComando(inputBuffer);
      inputBuffer = "";
    } else if (c != '\r') {
      inputBuffer += c;
    }
  }

  // Enviar leitura do sensor de distância periodicamente
  unsigned long now = millis();
  if (now - lastSensorRead >= SENSOR_INTERVAL) {
    lastSensorRead = now;
    float dist = lerDistanciaUltrassonica();
    Serial.print("DIST:");
    Serial.println(dist, 1);
  }
}
