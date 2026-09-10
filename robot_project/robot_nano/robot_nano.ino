/*
  Arduino Nano Firmware para Robô Humanoide Autônomo

  Conexões de Hardware:
  - Servo Head Pan (Olhar Esquerda/Direita): Pino D3
  - Servo Head Tilt (Olhar Cima/Baixo): Pino D5
  - Servo Garra/Pega (Abrir/Fechar): Pino D6
  - Servo Braço Esquerdo: Pino D9
  - Servo Braço Direito: Pino D10
  - Sensor Ultrassônico HC-SR04:
    - TRIG: Pino D7
    - ECHO: Pino D8

  Comunicação Serial: Baudrate 115200 (USB/OTG com Pydroid 3 no Tablet)
*/

#include <Servo.h>

// Definindo pinos dos servos
#define PIN_SERVO_HEAD_PAN  3
#define PIN_SERVO_HEAD_TILT 5
#define PIN_SERVO_GRIPPER   6
#define PIN_SERVO_ARM_L     9
#define PIN_SERVO_ARM_R     10

// Definindo pinos do sensor ultrassônico HC-SR04
#define PIN_TRIG 7
#define PIN_ECHO 8

// Instâncias dos servomotores
Servo servoHeadPan;
Servo servoHeadTilt;
Servo servoGripper;
Servo servoArmL;
Servo servoArmR;

// Posições atuais dos servos
int posHeadPan = 90;
int posHeadTilt = 90;
int posGripper = 0;   // 0 = aberto, 90/180 = fechado
int posArmL = 90;
int posArmR = 90;

unsigned long lastSensorRead = 0;
const long sensorInterval = 200; // Leitura a cada 200ms

void setup() {
  Serial.begin(115200);

  // Anexando servomotores
  servoHeadPan.attach(PIN_SERVO_HEAD_PAN);
  servoHeadTilt.attach(PIN_SERVO_HEAD_TILT);
  servoGripper.attach(PIN_SERVO_GRIPPER);
  servoArmL.attach(PIN_SERVO_ARM_L);
  servoArmR.attach(PIN_SERVO_ARM_R);

  // Configuração dos pinos do ultrassom
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  // Posição inicial neutra
  servoHeadPan.write(posHeadPan);
  servoHeadTilt.write(posHeadTilt);
  servoGripper.write(posGripper);
  servoArmL.write(posArmL);
  servoArmR.write(posArmR);

  Serial.println("{\"status\":\"READY\",\"msg\":\"Arduino Nano inicializado\"}");
}

long lerDistanciaUltrassom() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duracao = pulseIn(PIN_ECHO, HIGH, 30000); // Timeout 30ms (~5 metros)
  if (duracao == 0) {
    return 999; // Sem obstáculo detectado no alcance
  }
  long distancia = duracao * 0.034 / 2; // Distância em cm
  return distancia;
}

void processarComando(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;

  // Comando de Olhar: LOOK:<pan_angle>,<tilt_angle>
  if (cmd.startsWith("LOOK:")) {
    int commaIndex = cmd.indexOf(',');
    if (commaIndex > 5) {
      int pan = cmd.substring(5, commaIndex).toInt();
      int tilt = cmd.substring(commaIndex + 1).toInt();
      posHeadPan = constrain(pan, 0, 180);
      posHeadTilt = constrain(tilt, 0, 180);
      servoHeadPan.write(posHeadPan);
      servoHeadTilt.write(posHeadTilt);
      Serial.print("{\"ack\":\"LOOK\",\"pan\":");
      Serial.print(posHeadPan);
      Serial.print(",\"tilt\":");
      Serial.print(posHeadTilt);
      Serial.println("}");
    }
  }
  // Comando de Pega/Garra: GRAB:<0-180>
  else if (cmd.startsWith("GRAB:")) {
    int angle = cmd.substring(5).toInt();
    posGripper = constrain(angle, 0, 180);
    servoGripper.write(posGripper);
    Serial.print("{\"ack\":\"GRAB\",\"angle\":");
    Serial.print(posGripper);
    Serial.println("}");
  }
  // Comando de Braços: ARMS:<left_angle>,<right_angle>
  else if (cmd.startsWith("ARMS:")) {
    int commaIndex = cmd.indexOf(',');
    if (commaIndex > 5) {
      int left = cmd.substring(5, commaIndex).toInt();
      int right = cmd.substring(commaIndex + 1).toInt();
      posArmL = constrain(left, 0, 180);
      posArmR = constrain(right, 0, 180);
      servoArmL.write(posArmL);
      servoArmR.write(posArmR);
      Serial.print("{\"ack\":\"ARMS\",\"left\":");
      Serial.print(posArmL);
      Serial.print(",\"right\":");
      Serial.print(posArmR);
      Serial.println("}");
    }
  }
  // Comando de Ação de Movimento Presets: MOVE:<FORWARD|BACKWARD|LEFT|RIGHT|STOP>
  else if (cmd.startsWith("MOVE:")) {
    String action = cmd.substring(5);
    if (action == "FORWARD") {
      servoArmL.write(120);
      servoArmR.write(60);
    } else if (action == "BACKWARD") {
      servoArmL.write(60);
      servoArmR.write(120);
    } else if (action == "LEFT") {
      servoHeadPan.write(135);
    } else if (action == "RIGHT") {
      servoHeadPan.write(45);
    } else if (action == "STOP") {
      servoArmL.write(90);
      servoArmR.write(90);
      servoHeadPan.write(90);
    }
    Serial.print("{\"ack\":\"MOVE\",\"action\":\"");
    Serial.print(action);
    Serial.println("\"}");
  }
  // Solicitação explícita de distância
  else if (cmd == "PING") {
    long dist = lerDistanciaUltrassom();
    Serial.print("{\"ack\":\"PING\",\"dist\":");
    Serial.print(dist);
    Serial.println("}");
  }
  else {
    Serial.print("{\"error\":\"UNKNOWN_COMMAND\",\"cmd\":\"");
    Serial.print(cmd);
    Serial.println("\"}");
  }
}

void loop() {
  // Leitura de comandos vindos da Serial (Pydroid 3 / USB OTG)
  if (Serial.available() > 0) {
    String cmdInput = Serial.readStringUntil('\n');
    processarComando(cmdInput);
  }

  // Telemetria contínua do sensor ultrassônico
  unsigned long currentMillis = millis();
  if (currentMillis - lastSensorRead >= sensorInterval) {
    lastSensorRead = currentMillis;
    long dist = lerDistanciaUltrassom();
    Serial.print("{\"telemetry\":\"DISTANCE\",\"cm\":");
    Serial.print(dist);
    Serial.println("}");
  }
}
