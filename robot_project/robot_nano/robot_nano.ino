/*
 * Sketch Arduino Nano para Robô Humanoide Autônomo
 * Comunicação USB Serial com Pydroid 3 (Tablet Android)
 *
 * Funcionalidades:
 * - Controle de Servo Motores: Olhar (Pan/Tilt), Pega (Garra/Braço) e Locomoção (Desvio)
 * - Leitura do Sensor Ultrassônico HC-SR04 para envio de distância via Serial
 * - Leitura e parsing de comandos Seriais enviados pelo controlador Python
 */

#include <Servo.h>

// Definicao dos pinos dos Servomotores
#define PIN_SERVO_HEAD_PAN  3   // Olhar Horizontal (Pan)
#define PIN_SERVO_HEAD_TILT 5   // Olhar Vertical (Tilt)
#define PIN_SERVO_ARM_LIFT  6   // Braço / Elevação
#define PIN_SERVO_GRIPPER   9   // Garra / Pega
#define PIN_SERVO_LEFT_MOTOR 10 // Motor/Perna Esquerda
#define PIN_SERVO_RIGHT_MOTOR 11// Motor/Perna Direita

// Definicao dos pinos do Sensor Ultrassonio HC-SR04
#define PIN_TRIG 7
#define PIN_ECHO 8

// Objetos Servo
Servo servoHeadPan;
Servo servoHeadTilt;
Servo servoArmLift;
Servo servoGripper;
Servo servoLeftMotor;
Servo servoRightMotor;

// Variaveis de tempo para envio periodico de dados do sensor
unsigned long lastSensorReadTime = 0;
const unsigned long SENSOR_INTERVAL_MS = 100; // 10Hz

// Angulos padrao inicial
int posHeadPan = 90;
int posHeadTilt = 90;
int posArmLift = 90;
int posGripper = 0; // 0 = Aberto, 90 = Fechado

void setup() {
  // Inicializa comunicação Serial a 115200 bps para comunicacao rapida com Pydroid 3
  Serial.begin(115200);

  // Configura os pinos dos servos
  servoHeadPan.attach(PIN_SERVO_HEAD_PAN);
  servoHeadTilt.attach(PIN_SERVO_HEAD_TILT);
  servoArmLift.attach(PIN_SERVO_ARM_LIFT);
  servoGripper.attach(PIN_SERVO_GRIPPER);
  servoLeftMotor.attach(PIN_SERVO_LEFT_MOTOR);
  servoRightMotor.attach(PIN_SERVO_RIGHT_MOTOR);

  // Posicoes iniciais
  servoHeadPan.write(posHeadPan);
  servoHeadTilt.write(posHeadTilt);
  servoArmLift.write(posArmLift);
  servoGripper.write(posGripper);
  stopMovement();

  // Configura pinos HC-SR04
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  Serial.println("STATUS:READY");
}

void loop() {
  // 1. Processa comandos seriais recebidos do Android / Python
  if (Serial.available() > 0) {
    String inputCommand = Serial.readStringUntil('\n');
    inputCommand.trim();
    if (inputCommand.length() > 0) {
      processCommand(inputCommand);
    }
  }

  // 2. Envia leitura de distancia do HC-SR04 periodicamente
  unsigned long currentTime = millis();
  if (currentTime - lastSensorReadTime >= SENSOR_INTERVAL_MS) {
    lastSensorReadTime = currentTime;
    float distanceCm = readDistance();
    Serial.print("DIST:");
    Serial.println(distanceCm);
  }
}

// Função para medir a distancia usando o sensor HC-SR04
float readDistance() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duration = pulseIn(PIN_ECHO, HIGH, 25000); // Timeout em 25ms (~4m max)
  if (duration == 0) {
    return 400.0; // Se nao receber eco, considera distancia maxima
  }
  return (float)duration * 0.0343 / 2.0;
}

// Parar todos os movimentos de locomocao
void stopMovement() {
  servoLeftMotor.write(90);  // Servos continuos: 90 e parado
  servoRightMotor.write(90);
}

// Processa o comando recebido em formato string (ex: "SERVO:3:90" ou "MOVE:FORWARD")
void processCommand(String command) {
  if (command.startsWith("SERVO:")) {
    // Formato SERVO:<pin_ou_id>:<angulo>
    int firstColon = command.indexOf(':');
    int secondColon = command.indexOf(':', firstColon + 1);
    if (firstColon != -1 && secondColon != -1) {
      int pinOrId = command.substring(firstColon + 1, secondColon).toInt();
      int angle = command.substring(secondColon + 1).toInt();
      angle = constrain(angle, 0, 180);

      switch (pinOrId) {
        case PIN_SERVO_HEAD_PAN:
        case 1:
          posHeadPan = angle;
          servoHeadPan.write(posHeadPan);
          break;
        case PIN_SERVO_HEAD_TILT:
        case 2:
          posHeadTilt = angle;
          servoHeadTilt.write(posHeadTilt);
          break;
        case PIN_SERVO_ARM_LIFT:
        case 3:
          posArmLift = angle;
          servoArmLift.write(posArmLift);
          break;
        case PIN_SERVO_GRIPPER:
        case 4:
          posGripper = angle;
          servoGripper.write(posGripper);
          break;
      }
      Serial.print("ACK:SERVO:");
      Serial.print(pinOrId);
      Serial.print(":");
      Serial.println(angle);
    }
  } else if (command.startsWith("MOVE:")) {
    String action = command.substring(5);
    if (action == "FORWARD") {
      servoLeftMotor.write(180);
      servoRightMotor.write(0);
    } else if (action == "BACKWARD") {
      servoLeftMotor.write(0);
      servoRightMotor.write(180);
    } else if (action == "LEFT") {
      servoLeftMotor.write(0);
      servoRightMotor.write(0);
    } else if (action == "RIGHT") {
      servoLeftMotor.write(180);
      servoRightMotor.write(180);
    } else if (action == "STOP") {
      stopMovement();
    } else if (action == "GRAB") {
      posGripper = 90; // Fechar garra
      servoGripper.write(posGripper);
    } else if (action == "RELEASE") {
      posGripper = 0;  // Abrir garra
      servoGripper.write(posGripper);
    } else if (action == "LOOK_CENTER") {
      posHeadPan = 90;
      posHeadTilt = 90;
      servoHeadPan.write(posHeadPan);
      servoHeadTilt.write(posHeadTilt);
    } else if (action == "LOOK_LEFT") {
      posHeadPan = 140;
      servoHeadPan.write(posHeadPan);
    } else if (action == "LOOK_RIGHT") {
      posHeadPan = 40;
      servoHeadPan.write(posHeadPan);
    }
    Serial.print("ACK:MOVE:");
    Serial.println(action);
  }
}
