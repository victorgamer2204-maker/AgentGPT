/**
 * Robô Humanoide Autônomo Geral (Nano Sketch)
 *
 * Desenvolvido para o Arduino Nano, este firmware controla os servomotores do kit iniciante,
 * lê dados do sensor ultrassônico HC-SR04, e comunica-se de forma bidirecional via serial (USB OTG)
 * com o controlador principal (tablet rodando Python/Pydroid 3).
 *
 * Pinagem Padrão Sugerida:
 *   - Servo Olhar Horizontal (Pan/Tilt): Pino 3
 *   - Servo Olhar Vertical (Pan/Tilt): Pino 5
 *   - Servo Braço Esquerdo: Pino 6
 *   - Servo Braço Direito: Pino 9
 *   - Servo Garra (Pegar): Pino 10
 *   - Servo Movimento/Direção Base (Desviar): Pino 11
 *
 *   - Sensor Ultrassônico HC-SR04:
 *     - Trig: Pino 7
 *     - Echo: Pino 8
 */

#include <Servo.h>

// Definição dos pinos dos Servomotores
const int PIN_SERVO_PAN   = 3;
const int PIN_SERVO_TILT  = 5;
const int PIN_SERVO_LEF   = 6;
const int PIN_SERVO_RIG   = 9;
const int PIN_SERVO_CLAW  = 10;
const int PIN_SERVO_BASE  = 11;

// Definição dos pinos do Sensor HC-SR04
const int PIN_TRIG = 7;
const int PIN_ECHO = 8;

// Instanciação dos objetos Servo
Servo servoPan;
Servo servoTilt;
Servo servoLeftArm;
Servo servoRightArm;
Servo servoClaw;
Servo servoBase;

// Variáveis para controle de tempo e leituras sem travar o processador
unsigned long lastSensorReadTime = 0;
const unsigned long sensorInterval = 150; // Lê a distância a cada 150ms

String inputBuffer = ""; // Armazena a string recebida via serial

void setup() {
  Serial.begin(115200); // Velocidade recomendada para comunicação rápida com o tablet

  // Inicializa os Servos e define posições centrais padrão (90 graus)
  servoPan.attach(PIN_SERVO_PAN);
  servoTilt.attach(PIN_SERVO_TILT);
  servoLeftArm.attach(PIN_SERVO_LEF);
  servoRightArm.attach(PIN_SERVO_RIG);
  servoClaw.attach(PIN_SERVO_CLAW);
  servoBase.attach(PIN_SERVO_BASE);

  // Posições iniciais seguras e centradas
  servoPan.write(90);
  servoTilt.write(90);
  servoLeftArm.write(90);
  servoRightArm.write(90);
  servoClaw.write(45); // Garra aberta por padrão
  servoBase.write(90);

  // Configuração dos pinos do Ultrassônico
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  // Envia mensagem de inicialização bem-sucedida para o Python
  Serial.println("ROBOT_READY");
}

void loop() {
  // 1. Processar dados recebidos do Python (USB OTG)
  processSerialData();

  // 2. Ler sensor ultrassônico periodicamente e enviar ao Python
  unsigned long currentMillis = millis();
  if (currentMillis - lastSensorReadTime >= sensorInterval) {
    lastSensorReadTime = currentMillis;
    long distance = readUltrasonic();

    // Envia o dado para o tablet no formato "D:<distancia>"
    Serial.print("D:");
    Serial.println(distance);
  }
}

/**
 * Lê o sensor ultrassônico HC-SR04 e retorna a distância medida em centímetros.
 */
long readUltrasonic() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duration = pulseIn(PIN_ECHO, HIGH, 30000); // timeout de 30ms (aproximadamente 5 metros)
  if (duration == 0) {
    return -1; // Sem leitura ou fora de alcance
  }

  long distance = duration * 0.034 / 2;
  return distance;
}

/**
 * Lê bytes da serial e processa quando uma linha completa (terminador '\n') é encontrada.
 */
void processSerialData() {
  while (Serial.available() > 0) {
    char inChar = (char)Serial.read();
    if (inChar == '\n' || inChar == '\r') {
      if (inputBuffer.length() > 0) {
        parseCommand(inputBuffer);
        inputBuffer = ""; // Limpa para a próxima instrução
      }
    } else {
      inputBuffer += inChar;
    }
  }
}

/**
 * Faz o parsing do comando serial recebido.
 * Formatos suportados:
 *   - "S <servo_id> <angulo>" : Define o ângulo de um servo específico (0 a 180).
 *     Onde servo_id pode ser:
 *       0 = Olhar Horizontal (Pan)
 *       1 = Olhar Vertical (Tilt)
 *       2 = Braço Esquerdo
 *       3 = Braço Direito
 *       4 = Garra (Pegar)
 *       5 = Direção/Base (Desviar)
 *   - "PING" : Retorna PONG para verificar a integridade da comunicação.
 */
void parseCommand(String cmd) {
  cmd.trim(); // Remove espaços adicionais

  if (cmd == "PING") {
    Serial.println("PONG");
    return;
  }

  // Verifica se é comando de posicionamento de servo
  if (cmd.startsWith("S ")) {
    int spaceIndex = cmd.indexOf(' ', 2);
    if (spaceIndex != -1) {
      String servoIdStr = cmd.substring(2, spaceIndex);
      String angleStr = cmd.substring(spaceIndex + 1);

      int servoId = servoIdStr.toInt();
      int angle = angleStr.toInt();

      // Validação rápida de ângulo
      angle = constrain(angle, 0, 180);

      switch(servoId) {
        case 0:
          servoPan.write(angle);
          break;
        case 1:
          servoTilt.write(angle);
          break;
        case 2:
          servoLeftArm.write(angle);
          break;
        case 3:
          servoRightArm.write(angle);
          break;
        case 4:
          servoClaw.write(angle);
          break;
        case 5:
          servoBase.write(angle);
          break;
        default:
          Serial.print("ERROR: Invalid Servo ID ");
          Serial.println(servoId);
          return;
      }

      // Resposta de confirmação
      Serial.print("ACK S ");
      Serial.print(servoId);
      Serial.print(" ");
      Serial.println(angle);
    }
  } else {
    Serial.print("ERROR: Unknown Command: ");
    Serial.println(cmd);
  }
}
