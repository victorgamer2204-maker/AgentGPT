/*
  =============================================================================
  Robô Humanoide Autônomo - Firmware Arduino Nano
  =============================================================================
  Este código é responsável pela interface de baixo nível do robô humanoide.
  Ele controla os servomotores dos membros/cabeça/tração e lê o sensor
  ultrassônico HC-SR04, comunicando-se com o Tablet Android (Pydroid 3)
  via conexão Serial USB OTG a 115200 baud.

  Pinos do Arduino Nano:
    - Pino 2: HC-SR04 TRIG (Gatilho Ultrassônico)
    - Pino 4: HC-SR04 ECHO (Eco Ultrassônico)
    - Pino 3: Servo Cabeça Pan (Giro Horizontal dos Olhos/Rosto)
    - Pino 5: Servo Cabeça Tilt (Giro Vertical)
    - Pino 6: Servo Braço Esquerdo (Garra / Ombro)
    - Pino 9: Servo Braço Direito (Garra / Ombro)
    - Pino 10: Servo Tração Esquerda (Roda / Perna)
    - Pino 11: Servo Tração Direita (Roda / Perna)
  =============================================================================
*/

#include <Servo.h>

// Definição dos Pinos do Sensor Ultrassônico HC-SR04
const int PIN_TRIG = 2;
const int PIN_ECHO = 4;

// Definição dos Pinos dos Servomotores
const int PIN_HEAD_PAN  = 3;
const int PIN_HEAD_TILT = 5;
const int PIN_ARM_LEFT  = 6;
const int PIN_ARM_RIGHT = 9;
const int PIN_WHEEL_L   = 10;
const int PIN_WHEEL_R   = 11;

// Objetos Servo
Servo servoHeadPan;
Servo servoHeadTilt;
Servo servoArmLeft;
Servo servoArmRight;
Servo servoWheelL;
Servo servoWheelR;

// Posições atuais dos servos (valores padrão em graus: 0 - 180)
int posHeadPan  = 90;
int posHeadTilt = 90;
int posArmLeft  = 90;
int posArmRight = 90;
int posWheelL   = 90; // 90 = parado para servo contínuo
int posWheelR   = 90; // 90 = parado para servo contínuo

// Variáveis para controle de tempo da leitura de distância (não bloqueante)
unsigned long lastDistanceCheck = 0;
const unsigned long DISTANCE_INTERVAL_MS = 100; // Lê distância a cada 100ms

// Buffer para recepção de comandos via Serial
String inputBuffer = "";

// Função para ler a distância em centímetros via HC-SR04
long readDistanceCM() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duration = pulseIn(PIN_ECHO, HIGH, 25000); // Timeout em 25ms (~4 metros)
  if (duration == 0) {
    return 400; // Se não houver eco, assume distância grande
  }
  long distanceCm = duration * 0.0343 / 2;
  return distanceCm;
}

// Limita um ângulo entre 0 e 180 graus
int constrainAngle(int angle) {
  if (angle < 0) return 0;
  if (angle > 180) return 180;
  return angle;
}

// Processa o comando recebido via Serial
void processCommand(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;

  if (cmd == "PING") {
    Serial.println("PONG");
    return;
  }

  // Comando de movimento completo: MOVE:<pan>,<tilt>,<arm_l>,<arm_r>,<wheel_l>,<wheel_r>
  if (cmd.startsWith("MOVE:")) {
    String params = cmd.substring(5);
    int values[6];
    int count = 0;

    int lastIdx = 0;
    for (int i = 0; i <= params.length(); i++) {
      if (i == params.length() || params.charAt(i) == ',') {
        if (count < 6) {
          values[count++] = params.substring(lastIdx, i).toInt();
        }
        lastIdx = i + 1;
      }
    }

    if (count == 6) {
      posHeadPan  = constrainAngle(values[0]);
      posHeadTilt = constrainAngle(values[1]);
      posArmLeft  = constrainAngle(values[2]);
      posArmRight = constrainAngle(values[3]);
      posWheelL   = constrainAngle(values[4]);
      posWheelR   = constrainAngle(values[5]);

      servoHeadPan.write(posHeadPan);
      servoHeadTilt.write(posHeadTilt);
      servoArmLeft.write(posArmLeft);
      servoArmRight.write(posArmRight);
      servoWheelL.write(posWheelL);
      servoWheelR.write(posWheelR);

      Serial.print("ACK:MOVE:");
      Serial.print(posHeadPan); Serial.print(",");
      Serial.print(posHeadTilt); Serial.print(",");
      Serial.print(posArmLeft); Serial.print(",");
      Serial.print(posArmRight); Serial.print(",");
      Serial.print(posWheelL); Serial.print(",");
      Serial.println(posWheelR);
    } else {
      Serial.println("ERR:BAD_MOVE_PARAMS");
    }
    return;
  }

  // Comando individual para um único servo: SERVO:<pino_ou_id>,<angulo>
  if (cmd.startsWith("SERVO:")) {
    String params = cmd.substring(6);
    int commaPos = params.indexOf(',');
    if (commaPos > 0) {
      int id = params.substring(0, commaPos).toInt();
      int angle = constrainAngle(params.substring(commaPos + 1).toInt());

      switch (id) {
        case 0: // Head Pan
          posHeadPan = angle;
          servoHeadPan.write(posHeadPan);
          break;
        case 1: // Head Tilt
          posHeadTilt = angle;
          servoHeadTilt.write(posHeadTilt);
          break;
        case 2: // Arm Left
          posArmLeft = angle;
          servoArmLeft.write(posArmLeft);
          break;
        case 3: // Arm Right
          posArmRight = angle;
          servoArmRight.write(posArmRight);
          break;
        case 4: // Wheel Left
          posWheelL = angle;
          servoWheelL.write(posWheelL);
          break;
        case 5: // Wheel Right
          posWheelR = angle;
          servoWheelR.write(posWheelR);
          break;
        default:
          Serial.println("ERR:UNKNOWN_SERVO_ID");
          return;
      }
      Serial.print("ACK:SERVO:");
      Serial.print(id);
      Serial.print(",");
      Serial.println(angle);
    }
    return;
  }

  // Comando de solicitação de distância: READ_DIST
  if (cmd == "READ_DIST") {
    long dist = readDistanceCM();
    Serial.print("DIST:");
    Serial.println(dist);
    return;
  }

  Serial.println("ERR:UNKNOWN_COMMAND");
}

void setup() {
  // Inicialização da Comunicação Serial USB OTG a 115200 baud
  Serial.begin(115200);

  // Configuração dos Pinos Ultrassônicos
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  digitalWrite(PIN_TRIG, LOW);

  // Anexação dos Servomotores aos Pinos PWM
  servoHeadPan.attach(PIN_HEAD_PAN);
  servoHeadTilt.attach(PIN_HEAD_TILT);
  servoArmLeft.attach(PIN_ARM_LEFT);
  servoArmRight.attach(PIN_ARM_RIGHT);
  servoWheelL.attach(PIN_WHEEL_L);
  servoWheelR.attach(PIN_WHEEL_R);

  // Define Posição Inicial Neutra
  servoHeadPan.write(posHeadPan);
  servoHeadTilt.write(posHeadTilt);
  servoArmLeft.write(posArmLeft);
  servoArmRight.write(posArmRight);
  servoWheelL.write(posWheelL);
  servoWheelR.write(posWheelR);

  // Notifica o Tablet Android/Pydroid que o Arduino está pronto
  Serial.println("STATUS:READY");
}

void loop() {
  // Leitura contínua dos dados na porta Serial
  while (Serial.available() > 0) {
    char ch = (char)Serial.read();
    if (ch == '\n' || ch == '\r') {
      if (inputBuffer.length() > 0) {
        processCommand(inputBuffer);
        inputBuffer = "";
      }
    } else {
      inputBuffer += ch;
    }
  }

  // Envio periódico de telemetria do sensor ultrassônico
  unsigned long now = millis();
  if (now - lastDistanceCheck >= DISTANCE_INTERVAL_MS) {
    lastDistanceCheck = now;
    long dist = readDistanceCM();
    Serial.print("DIST:");
    Serial.println(dist);
  }
}
