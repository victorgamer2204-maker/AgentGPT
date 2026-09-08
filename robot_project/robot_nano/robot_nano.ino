/*
 * Firmware para Robô Humanoide Autônomo - Arduino Nano
 * Comunicação com Android / Pydroid 3 via Cabo USB OTG (Serial)
 *
 * Pinos Utilizados:
 *  - Sensor Ultrassônico HC-SR04: Trig = Pino 2, Echo = Pino 3
 *  - Servomotores da Cabeça (Olhar): Pan = Pino 4, Tilt = Pino 5
 *  - Servomotores dos Braços (Pega/Garra): Braço Esquerdo/Garra = Pino 6, Braço Direito = Pino 7
 *  - Servomotores de Locomoção (Desvio/Andar): Motor Esquerdo = Pino 8, Motor Direito = Pino 9
 */

#include <Servo.h>

// Definir pinos do sensor de ultrassom
const int TRIG_PIN = 2;
const int ECHO_PIN = 3;

// Objetos Servo
Servo headPanServo;
Servo headTiltServo;
Servo armLeftServo;
Servo armRightServo;
Servo motorLeftServo;
Servo motorRightServo;

// Variáveis de estado
int headPanAngle = 90;
int headTiltAngle = 90;
int armLeftAngle = 90;
int armRightAngle = 90;

unsigned long lastSensorRead = 0;
const unsigned long SENSOR_INTERVAL = 100; // Leitura a cada 100ms

void setup() {
  Serial.begin(115200);

  // Inicializar pinos do ultrassom
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);

  // Mapear e anexar servos
  headPanServo.attach(4);
  headTiltServo.attach(5);
  armLeftServo.attach(6);
  armRightServo.attach(7);
  motorLeftServo.attach(8);
  motorRightServo.attach(9);

  // Posicionar em posição neutra/inicial
  headPanServo.write(headPanAngle);
  headTiltServo.write(headTiltAngle);
  armLeftServo.write(armLeftAngle);
  armRightServo.write(armRightAngle);
  stopMotors();

  Serial.println("{\"status\":\"READY\",\"device\":\"ARDUINO_NANO_HUMANOID\"}");
}

// Medir distância em centímetros com o HC-SR04
float measureDistance() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  long duration = pulseIn(ECHO_PIN, HIGH, 30000); // Timeout em 30ms
  if (duration == 0) {
    return 400.0; // Distância máxima padrão caso não haja eco
  }
  return (duration * 0.0343) / 2.0;
}

void stopMotors() {
  motorLeftServo.write(90);  // Parado para servo de rotação contínua
  motorRightServo.write(90);
}

void moveForward() {
  motorLeftServo.write(180);
  motorRightServo.write(0);
}

void moveBackward() {
  motorLeftServo.write(0);
  motorRightServo.write(180);
}

void turnLeft() {
  motorLeftServo.write(0);
  motorRightServo.write(0);
}

void turnRight() {
  motorLeftServo.write(180);
  motorRightServo.write(180);
}

void processCommand(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;

  if (cmd == "PING") {
    float dist = measureDistance();
    Serial.print("{\"status\":\"PONG\",\"distance_cm\":");
    Serial.print(dist);
    Serial.println("}");
  }
  else if (cmd.startsWith("MOVE:")) {
    String direction = cmd.substring(5);
    if (direction == "FORWARD") moveForward();
    else if (direction == "BACKWARD") moveBackward();
    else if (direction == "LEFT") turnLeft();
    else if (direction == "RIGHT") turnRight();
    else stopMotors();

    Serial.print("{\"status\":\"OK\",\"move\":\"");
    Serial.print(direction);
    Serial.println("\"}");
  }
  else if (cmd.startsWith("HEAD:")) {
    // Formato: HEAD:<pan>,<tilt>
    int commaIndex = cmd.indexOf(',', 5);
    if (commaIndex > 0) {
      int pan = cmd.substring(5, commaIndex).toInt();
      int tilt = cmd.substring(commaIndex + 1).toInt();

      headPanAngle = constrain(pan, 0, 180);
      headTiltAngle = constrain(tilt, 0, 180);

      headPanServo.write(headPanAngle);
      headTiltServo.write(headTiltAngle);

      Serial.print("{\"status\":\"OK\",\"head_pan\":");
      Serial.print(headPanAngle);
      Serial.print(",\"head_tilt\":");
      Serial.print(headTiltAngle);
      Serial.println("}");
    }
  }
  else if (cmd.startsWith("GRAB:")) {
    String action = cmd.substring(5);
    if (action == "CLOSE" || action == "GRAB") {
      armLeftAngle = 160;
      armRightAngle = 20;
    } else if (action == "OPEN" || action == "RELEASE") {
      armLeftAngle = 30;
      armRightAngle = 150;
    } else {
      int angle = action.toInt();
      armLeftAngle = constrain(angle, 0, 180);
      armRightAngle = constrain(180 - angle, 0, 180);
    }
    armLeftServo.write(armLeftAngle);
    armRightServo.write(armRightAngle);

    Serial.print("{\"status\":\"OK\",\"arm_left\":");
    Serial.print(armLeftAngle);
    Serial.print(",\"arm_right\":");
    Serial.print(armRightAngle);
    Serial.println("}");
  }
  else if (cmd.startsWith("SERVO:")) {
    // Formato: SERVO:<pin>,<angle>
    int commaIndex = cmd.indexOf(',', 6);
    if (commaIndex > 0) {
      int pin = cmd.substring(6, commaIndex).toInt();
      int angle = constrain(cmd.substring(commaIndex + 1).toInt(), 0, 180);

      if (pin == 4) headPanServo.write(angle);
      else if (pin == 5) headTiltServo.write(angle);
      else if (pin == 6) armLeftServo.write(angle);
      else if (pin == 7) armRightServo.write(angle);
      else if (pin == 8) motorLeftServo.write(angle);
      else if (pin == 9) motorRightServo.write(angle);

      Serial.print("{\"status\":\"OK\",\"pin\":");
      Serial.print(pin);
      Serial.print(",\"angle\":");
      Serial.print(angle);
      Serial.println("}");
    }
  }
  else {
    Serial.println("{\"status\":\"ERROR\",\"message\":\"Comando desconhecido\"}");
  }
}

void loop() {
  // Ler comando via porta Serial se disponível
  if (Serial.available() > 0) {
    String command = Serial.readStringUntil('\n');
    processCommand(command);
  }

  // Telemetria periódica do sensor de ultrassom
  unsigned long now = millis();
  if (now - lastSensorRead >= SENSOR_INTERVAL) {
    lastSensorRead = now;
    float dist = measureDistance();

    // Envia telemetria serial
    Serial.print("{\"telemetry\":{\"distance_cm\":");
    Serial.print(dist);
    Serial.print(",\"head_pan\":");
    Serial.print(headPanAngle);
    Serial.print(",\"head_tilt\":");
    Serial.print(headTiltAngle);
    Serial.println("}}");
  }
}
