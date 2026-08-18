/*
 * Robô Humanoide Autônomo - Sketch Arduino Nano
 *
 * Este código gerencia o controle dos servomotores do robô humanoide e
 * a leitura do sensor ultrassônico HC-SR04, comunicando-se via porta Serial (USB OTG)
 * com a aplicação Python rodando no Android (Pydroid 3) ou PC.
 *
 * Mapeamento de Pinos no Arduino Nano:
 * - Servo Pan Cabeça (Horizontal): Pino D3
 * - Servo Tilt Cabeça (Vertical):   Pino D4
 * - Servo Braço Esquerdo:           Pino D5
 * - Servo Braço Direito:            Pino D6
 * - Servo Garra / Pega:             Pino D7
 * - Servo Locomoção / Passos:       Pino D8
 * - Sensor Ultrassônico HC-SR04:   Trig (D10), Echo (D11)
 */

#include <Servo.h>

// Definição dos pinos dos Servomotores
const int PIN_HEAD_PAN   = 3;
const int PIN_HEAD_TILT  = 4;
const int PIN_ARM_LEFT   = 5;
const int PIN_ARM_RIGHT  = 6;
const int PIN_GRIPPER    = 7;
const int PIN_WALK_SERVO = 8;

// Definição dos pinos do Sensor Ultrassônico HC-SR04
const int PIN_TRIG = 10;
const int PIN_ECHO = 11;

// Objetos Servo
Servo servoHeadPan;
Servo servoHeadTilt;
Servo servoArmLeft;
Servo servoArmRight;
Servo servoGripper;
Servo servoWalk;

// Posições atuais dos servomotores (em graus 0-180)
int posHeadPan   = 90;
int posHeadTilt  = 90;
int posArmLeft   = 90;
int posArmRight  = 90;
int posGripper   = 0;  // 0 = Aberto, 90 = Fechado
int posWalk      = 90;

// Variáveis para atualização periódica de telemetria
unsigned long lastTelemetryTime = 0;
const unsigned long TELEMETRY_INTERVAL = 200; // Envia telemetria a cada 200ms

void setup() {
  // Inicialização da Serial a 115200 baud para comunicação rápida com Pydroid 3
  Serial.begin(115200);

  // Configuração dos Pinos do Sensor
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  digitalWrite(PIN_TRIG, LOW);

  // Conexão dos Servomotores
  servoHeadPan.attach(PIN_HEAD_PAN);
  servoHeadTilt.attach(PIN_HEAD_TILT);
  servoArmLeft.attach(PIN_ARM_LEFT);
  servoArmRight.attach(PIN_ARM_RIGHT);
  servoGripper.attach(PIN_GRIPPER);
  servoWalk.attach(PIN_WALK_SERVO);

  // Posição Inicial Neutra
  updateServos();

  // Mensagem inicial de status
  Serial.println("{\"status\":\"READY\",\"msg\":\"Arduino Nano Humanoide Inicializado\"}");
}

void loop() {
  // 1. Processar comandos recebidos via Serial
  if (Serial.available() > 0) {
    String input = Serial.readStringUntil('\n');
    input.trim();
    if (input.length() > 0) {
      processCommand(input);
    }
  }

  // 2. Enviar telemetria dos sensores periodicamente
  unsigned long currentTime = millis();
  if (currentTime - lastTelemetryTime >= TELEMETRY_INTERVAL) {
    lastTelemetryTime = currentTime;
    sendTelemetry();
  }
}

// Mede a distância em cm usando o sensor HC-SR04
float readDistanceCm() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duration = pulseIn(PIN_ECHO, HIGH, 25000); // Timeout 25ms (~4m max)
  if (duration == 0) {
    return 400.0; // Sem eco ou fora de alcance
  }
  return (duration * 0.0343) / 2.0;
}

// Atualiza a posição de todos os servomotores
void updateServos() {
  servoHeadPan.write(constrain(posHeadPan, 0, 180));
  servoHeadTilt.write(constrain(posHeadTilt, 0, 180));
  servoArmLeft.write(constrain(posArmLeft, 0, 180));
  servoArmRight.write(constrain(posArmRight, 0, 180));
  servoGripper.write(constrain(posGripper, 0, 180));
  servoWalk.write(constrain(posWalk, 0, 180));
}

// Processa o comando serial recebido
// Formato suportado: CMD:pan,tilt,l_arm,r_arm,gripper,walk
// Exemplo: CMD:90,45,120,120,45,90
// Também suporta leitura individual: READ_SENSOR
void processCommand(String cmd) {
  if (cmd.startsWith("CMD:")) {
    String params = cmd.substring(4);
    int values[6];
    int count = 0;

    int lastIdx = 0;
    for (int i = 0; i < params.length(); i++) {
      if (params.charAt(i) == ',') {
        values[count++] = params.substring(lastIdx, i).toInt();
        lastIdx = i + 1;
        if (count >= 5) break;
      }
    }
    if (count < 6 && lastIdx < params.length()) {
      values[count++] = params.substring(lastIdx).toInt();
    }

    if (count == 6) {
      posHeadPan  = values[0];
      posHeadTilt = values[1];
      posArmLeft  = values[2];
      posArmRight = values[3];
      posGripper  = values[4];
      posWalk     = values[5];

      updateServos();
      Serial.println("{\"status\":\"OK\",\"msg\":\"Servos atualizados\"}");
    } else {
      Serial.println("{\"status\":\"ERROR\",\"msg\":\"Formato invalido. Use CMD:pan,tilt,l_arm,r_arm,gripper,walk\"}");
    }
  } else if (cmd.equalsIgnoreCase("PING")) {
    Serial.println("{\"status\":\"PONG\"}");
  } else if (cmd.equalsIgnoreCase("READ_SENSOR")) {
    sendTelemetry();
  }
}

// Envia telemetria no formato JSON via Serial
void sendTelemetry() {
  float distance = readDistanceCm();
  Serial.print("{\"distance_cm\":");
  Serial.print(distance, 1);
  Serial.print(",\"servos\":[");
  Serial.print(posHeadPan); Serial.print(",");
  Serial.print(posHeadTilt); Serial.print(",");
  Serial.print(posArmLeft); Serial.print(",");
  Serial.print(posArmRight); Serial.print(",");
  Serial.print(posGripper); Serial.print(",");
  Serial.print(posWalk);
  Serial.println("]}");
}
