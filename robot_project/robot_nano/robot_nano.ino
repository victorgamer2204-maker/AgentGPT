#include <Servo.h>

// Definição dos pinos para os Servomotores (kit iniciante)
// Suporte para até 6 servos para controle de articulações do humanoide:
// Servo 0: Pescoço Yaw (Olhar esquerda/direita)
// Servo 1: Pescoço Pitch (Olhar cima/baixo)
// Servo 2: Braço Esquerdo
// Servo 3: Braço Direito
// Servo 4: Perna/Pé Esquerdo
// Servo 5: Perna/Pé Direito
const int NUM_SERVOS = 6;
Servo servos[NUM_SERVOS];
const int servoPins[NUM_SERVOS] = {3, 4, 5, 6, 7, 8};

// Definição dos pinos do Sensor Ultrassônico HC-SR04 (Desviar de obstáculos)
const int TRIG_PIN = 11;
const int ECHO_PIN = 12;

// Controle de tempo para envio do sensor sem travar a execução (Não-bloqueante)
unsigned long lastSensorTime = 0;
const unsigned long sensorInterval = 150; // Leitura a cada 150ms

void setup() {
  // Inicialização da porta serial para comunicação USB OTG com o Tablet (Pydroid 3)
  Serial.begin(115200);

  // Configuração dos pinos do sensor ultrassônico
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);

  // Inicialização dos servomotores na posição central padrão (90 graus)
  for (int i = 0; i < NUM_SERVOS; i++) {
    servos[i].attach(servoPins[i]);
    servos[i].write(90);
  }
}

void loop() {
  // Processamento contínuo de comandos vindos do Tablet
  processSerialCommands();

  // Envio periódico da distância lida pelo HC-SR04 para o Tablet
  unsigned long currentTime = millis();
  if (currentTime - lastSensorTime >= sensorInterval) {
    long distance = readDistance();
    // Envia no formato "D:<distancia_cm>" para o script Python ler
    Serial.print("D:");
    Serial.println(distance);
    lastSensorTime = currentTime;
  }
}

// Função para medir distância em centímetros com o HC-SR04
long readDistance() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  // Limita o tempo de espera do eco a 30ms para evitar travamentos
  long duration = pulseIn(ECHO_PIN, HIGH, 30000);
  if (duration == 0) {
    return 999; // Sem obstáculo detectado ou fora do alcance prático
  }
  long distance = duration * 0.034 / 2;
  return distance;
}

// Processa comandos recebidos via comunicação serial
// Protocolo esperado: "S,<servo_index>,<angulo>\n"
void processSerialCommands() {
  static String inputString = "";
  while (Serial.available() > 0) {
    char inChar = (char)Serial.read();
    if (inChar == '\n') {
      executeCommand(inputString);
      inputString = ""; // Reseta o buffer
    } else if (inChar != '\r') {
      inputString += inChar;
    }
  }
}

// Interpreta e executa o comando extraído do buffer serial
void executeCommand(String command) {
  command.trim();
  if (command.length() == 0) return;

  // Comando de escrita em servo: "S,index,angulo"
  if (command.startsWith("S,")) {
    int firstComma = command.indexOf(',');
    int secondComma = command.indexOf(',', firstComma + 1);

    if (firstComma != -1 && secondComma != -1) {
      String indexStr = command.substring(firstComma + 1, secondComma);
      String angleStr = command.substring(secondComma + 1);

      int servoIdx = indexStr.toInt();
      int angle = angleStr.toInt();

      if (servoIdx >= 0 && servoIdx < NUM_SERVOS) {
        // Limita o ângulo de movimento para a segurança física das engrenagens
        angle = constrain(angle, 0, 180);
        servos[servoIdx].write(angle);

        // Retorna confirmação (ACK) para depuração e sincronia no Python
        Serial.print("ACK:S,");
        Serial.print(servoIdx);
        Serial.print(",");
        Serial.println(angle);
      }
    }
  }
}
