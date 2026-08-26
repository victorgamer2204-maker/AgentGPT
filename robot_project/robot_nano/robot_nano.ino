/*
 * Robo Humanoide Autonomo - Firmware Arduino Nano
 * ------------------------------------------------
 * Este programa e responsavel pela interface de hardware entre o Tablet (Pydroid 3)
 * via USB Serial OTG e os atuadores (servomotores) e sensores (ultrassonico HC-SR04).
 *
 * Comunicacao Serial: 9600 baud
 * Protocolo de Comandos Serial (terminado em newline '\n'):
 *   - "SERVO:<pino>:<angulo>"  -> Define o angulo do servo no pino especificado (ex: "SERVO:3:90")
 *   - "POS:<head_pan>:<head_tilt>:<arm_l>:<arm_r>:<grip_l>:<grip_r>" -> Ajuste rapido de pose
 *   - "PING"                    -> Retorna "PONG" e a distancia atual em cm ("DIST:<cm>")
 *   - "DIST"                    -> Leitura do sensor de distancia ultrassónico HC-SR04
 */

#include <Servo.h>

// Mapeamento de pinos do Arduino Nano
#define PIN_HEAD_PAN   3   // Servo Pan da cabeca (olhar para os lados)
#define PIN_HEAD_TILT  5   // Servo Tilt da cabeca (olhar para cima/baixo)
#define PIN_ARM_LEFT   6   // Servo do braco esquerdo (pegar/levantar)
#define PIN_ARM_RIGHT  9   // Servo do braco direito (pegar/levantar)
#define PIN_GRIP_LEFT  10  // Servo da garra/mao esquerda
#define PIN_GRIP_RIGHT 11  // Servo da garra/mao direita

#define PIN_TRIG       2   // HC-SR04 Trigger
#define PIN_ECHO       4   // HC-SR04 Echo

// Declaracao dos objetos Servo
Servo servoHeadPan;
Servo servoHeadTilt;
Servo servoArmLeft;
Servo servoArmRight;
Servo servoGripLeft;
Servo servoGripRight;

String inputBuffer = "";
bool stringComplete = false;

// Funcao para ler a distancia do sensor HC-SR04 em centimetros
long getDistance() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  // Timeout de 25ms para evitar bloqueio longo (~4 metros max)
  long duration = pulseIn(PIN_ECHO, HIGH, 25000);
  if (duration == 0) {
    return 999; // Sem eco detectado / fora do alcance
  }
  long distanceCm = duration * 0.034 / 2;
  return distanceCm;
}

void setup() {
  // Inicializa porta serial
  Serial.begin(9600);
  inputBuffer.reserve(64);

  // Configura pinos do ultrassônico
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  // Anexa os servos aos pinos correspondentes
  servoHeadPan.attach(PIN_HEAD_PAN);
  servoHeadTilt.attach(PIN_HEAD_TILT);
  servoArmLeft.attach(PIN_ARM_LEFT);
  servoArmRight.attach(PIN_ARM_RIGHT);
  servoGripLeft.attach(PIN_GRIP_LEFT);
  servoGripRight.attach(PIN_GRIP_RIGHT);

  // Posicao inicial padrao (pose neutra)
  servoHeadPan.write(90);
  servoHeadTilt.write(90);
  servoArmLeft.write(90);
  servoArmRight.write(90);
  servoGripLeft.write(0);  // Garra aberta
  servoGripRight.write(0); // Garra aberta

  Serial.println("OK:ARDUINO_NANO_READY");
}

void loop() {
  if (stringComplete) {
    processCommand(inputBuffer);
    inputBuffer = "";
    stringComplete = false;
  }
}

// Leitura serial assincrona
void serialEvent() {
  while (Serial.available()) {
    char inChar = (char)Serial.read();
    if (inChar == '\n' || inChar == '\r') {
      if (inputBuffer.length() > 0) {
        stringComplete = true;
      }
    } else {
      inputBuffer += inChar;
    }
  }
}

// Processamento dos comandos recebidos do Pydroid / Python
void processCommand(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;

  if (cmd == "PING") {
    long dist = getDistance();
    Serial.print("PONG:DIST=");
    Serial.println(dist);
    return;
  }

  if (cmd == "DIST") {
    long dist = getDistance();
    Serial.print("DIST:");
    Serial.println(dist);
    return;
  }

  if (cmd.startsWith("SERVO:")) {
    // Formato SERVO:<pin>:<angle>
    int firstColon = cmd.indexOf(':');
    int secondColon = cmd.indexOf(':', firstColon + 1);
    if (firstColon != -1 && secondColon != -1) {
      int pin = cmd.substring(firstColon + 1, secondColon).toInt();
      int angle = cmd.substring(secondColon + 1).toInt();
      angle = constrain(angle, 0, 180);

      switch (pin) {
        case PIN_HEAD_PAN:   servoHeadPan.write(angle); break;
        case PIN_HEAD_TILT:  servoHeadTilt.write(angle); break;
        case PIN_ARM_LEFT:   servoArmLeft.write(angle); break;
        case PIN_ARM_RIGHT:  servoArmRight.write(angle); break;
        case PIN_GRIP_LEFT:  servoGripLeft.write(angle); break;
        case PIN_GRIP_RIGHT: servoGripRight.write(angle); break;
        default:
          Serial.print("ERR:UNKNOWN_PIN:");
          Serial.println(pin);
          return;
      }
      Serial.print("ACK:SERVO:");
      Serial.print(pin);
      Serial.print("=");
      Serial.println(angle);
    } else {
      Serial.println("ERR:INVALID_SERVO_FORMAT");
    }
    return;
  }

  if (cmd.startsWith("POS:")) {
    // Formato POS:<head_pan>:<head_tilt>:<arm_l>:<arm_r>:<grip_l>:<grip_r>
    // Exemplo: POS:90:90:45:45:90:90
    int values[6];
    int currentIdx = 4; // Apoio 'POS:'
    bool valid = true;

    for (int i = 0; i < 6; i++) {
      int nextColon = cmd.indexOf(':', currentIdx);
      if (i < 5 && nextColon == -1) {
        valid = false;
        break;
      }
      String valStr = (i < 5) ? cmd.substring(currentIdx, nextColon) : cmd.substring(currentIdx);
      values[i] = constrain(valStr.toInt(), 0, 180);
      currentIdx = nextColon + 1;
    }

    if (valid) {
      servoHeadPan.write(values[0]);
      servoHeadTilt.write(values[1]);
      servoArmLeft.write(values[2]);
      servoArmRight.write(values[3]);
      servoGripLeft.write(values[4]);
      servoGripRight.write(values[5]);
      Serial.println("ACK:POS_UPDATED");
    } else {
      Serial.println("ERR:INVALID_POS_FORMAT");
    }
    return;
  }

  Serial.print("ERR:UNKNOWN_COMMAND:");
  Serial.println(cmd);
}
