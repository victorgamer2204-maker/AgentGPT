/**
 * ----------------------------------------------------------------------------
 * Robô Humanoide Autônomo Geral - Firmware Arduino Nano (robot_nano.ino)
 * ----------------------------------------------------------------------------
 * Este firmware é responsável por controlar os servomotores do kit iniciante,
 * ler sensores (como o sensor de distância ultrassônico HC-SR04) e se comunicar
 * de forma bidirecional via Serial (USB) com o aplicativo Python rodando no
 * Tablet (via Pydroid com cabo OTG) ou no Computador.
 *
 * Configuração dos Servomotores (Exemplo de Kit Iniciante de 6 Servos):
 * - Servo 0: Pescoço - Olhar Horizontal (Pan)
 * - Servo 1: Pescoço - Olhar Vertical (Tilt)
 * - Servo 2: Braço Esquerdo - Ombro/Garra (Pega)
 * - Servo 3: Braço Direito - Ombro/Garra (Pega)
 * - Servo 4: Perna/Base Esquerda ou Articulação Direcional (Desvia)
 * - Servo 5: Perna/Base Direita ou Articulação Direcional (Desvia)
 *
 * Pinos Utilizados (Arduino Nano):
 * - Servo 0: Pino D3
 * - Servo 1: Pino D5
 * - Servo 2: Pino D6
 * - Servo 3: Pino D9
 * - Servo 4: Pino D10
 * - Servo 5: Pino D11
 * - HC-SR04 (Ultrassônico): Trigger = Pino D12, Echo = Pino D13
 * ----------------------------------------------------------------------------
 */

#include <Servo.h>

// Definição de pinos para os servos
const int PIN_SERVO_0 = 3;
const int PIN_SERVO_1 = 5;
const int PIN_SERVO_2 = 6;
const int PIN_SERVO_3 = 9;
const int PIN_SERVO_4 = 10;
const int PIN_SERVO_5 = 11;

// Definição de pinos para o Sensor Ultrassônico HC-SR04 (Desvios)
const int PIN_TRIG = 12;
const int PIN_ECHO = 13;

// Objetos para controle dos Servos
Servo servos[6];
int servoPins[6] = {PIN_SERVO_0, PIN_SERVO_1, PIN_SERVO_2, PIN_SERVO_3, PIN_SERVO_4, PIN_SERVO_5};

// Posições iniciais/seguras de calibração
int servoPositions[6] = {90, 90, 90, 90, 90, 90};

// Variáveis para comunicação Serial
String inputString = "";
bool stringComplete = false;

// Intervalo de leitura do sensor ultrassônico para telemetria (ms)
unsigned long lastSensorReadTime = 0;
const unsigned long sensorInterval = 250; // Envia distância a cada 250ms

void setup() {
  // Inicializa comunicação serial
  Serial.begin(115200);
  inputString.reserve(64);

  // Inicializa os pinos dos servomotores
  for (int i = 0; i < 6; i++) {
    servos[i].attach(servoPins[i]);
    servos[i].write(servoPositions[i]);
  }

  // Inicializa pinos do sensor ultrassônico
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  // Envia mensagem de inicialização bem-sucedida para o Python
  Serial.println("INFO:Arduino Nano Iniciado. Pronto para receber comandos.");
}

void loop() {
  // Verifica se há novos comandos serial completos para processar
  if (stringComplete) {
    processCommand(inputString);
    inputString = "";
    stringComplete = false;
  }

  // Envia telemetria de distância periodicamente para o Python (para o "desvia" autônomo)
  unsigned long currentMillis = millis();
  if (currentMillis - lastSensorReadTime >= sensorInterval) {
    lastSensorReadTime = currentMillis;
    long distance = readUltrasonic();
    Serial.print("D:");
    Serial.println(distance);
  }
}

/**
 * Função para medir a distância usando o sensor ultrassônico HC-SR04.
 * Retorna a distância em centímetros.
 */
long readUltrasonic() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duration = pulseIn(PIN_ECHO, HIGH, 30000); // Timeout de 30ms (~5 metros)
  if (duration == 0) {
    return 999; // Sem obstáculo próximo detectado
  }

  long distance = duration * 0.034 / 2;
  return distance;
}

/**
 * Função para processar os comandos vindos do Python.
 * Protocolos suportados:
 * 1) "S<servo_index>:<angulo>" -> Ex: "S0:120" define o Servo 0 para 120 graus.
 * 2) "M:<ang0>,<ang1>,<ang2>,<ang3>,<ang4>,<ang5>" -> Define múltiplos servos de uma vez.
 * 3) "G" -> Solicita leitura de distância imediata. Envia "D:<distancia>" como resposta.
 * 4) "PING" -> Responde com "PONG" para teste de conexão.
 */
void processCommand(String cmd) {
  cmd.trim(); // Remove espaços e quebras de linha

  if (cmd.startsWith("S")) {
    // Comando para único servo: "S0:120"
    int delimiterIdx = cmd.indexOf(':');
    if (delimiterIdx != -1) {
      int idx = cmd.substring(1, delimiterIdx).toInt();
      int angle = cmd.substring(delimiterIdx + 1).toInt();

      if (idx >= 0 && idx < 6 && angle >= 0 && angle <= 180) {
        servoPositions[idx] = angle;
        servos[idx].write(angle);
        Serial.print("OK:S");
        Serial.print(idx);
        Serial.print("=");
        Serial.println(angle);
      } else {
        Serial.println("ERR:Servo ou Angulo invalido");
      }
    }
  }
  else if (cmd.startsWith("M:")) {
    // Comando para múltiplos servos: "M:90,90,120,45,90,90"
    String values = cmd.substring(2);
    int servoIdx = 0;
    int fromIdx = 0;

    while (servoIdx < 6) {
      int commaIdx = values.indexOf(',', fromIdx);
      String valStr;
      if (commaIdx == -1) {
        valStr = values.substring(fromIdx);
      } else {
        valStr = values.substring(fromIdx, commaIdx);
      }

      int angle = valStr.toInt();
      if (angle >= 0 && angle <= 180) {
        servoPositions[servoIdx] = angle;
        servos[servoIdx].write(angle);
      }

      if (commaIdx == -1) break;
      fromIdx = commaIdx + 1;
      servoIdx++;
    }
    Serial.println("OK:M_UPDATED");
  }
  else if (cmd == "G") {
    long distance = readUltrasonic();
    Serial.print("D:");
    Serial.println(distance);
  }
  else if (cmd == "PING") {
    Serial.println("PONG");
  }
  else {
    Serial.print("ERR:Comando desconhecido: ");
    Serial.println(cmd);
  }
}

/**
 * Evento de interrupção de entrada serial.
 * Lê caracteres recebidos até encontrar o caractere de nova linha '\n'.
 */
void serialEvent() {
  while (Serial.available()) {
    char inChar = (char)Serial.read();
    if (inChar == '\n') {
      stringComplete = true;
    } else {
      inputString += inChar;
    }
  }
}
