#include <Servo.h>

// Definição de pinos para o sensor de ultrassom HC-SR04
const int PIN_TRIG = 2;
const int PIN_ECHO = 3;

// Definição de pinos para os servos do kit iniciante
const int PIN_SERVO_LOOK = 9;   // Servo de Olhar (Cabeça Pan)
const int PIN_SERVO_GRAB = 10;  // Servo de Pegar (Garra)
const int PIN_SERVO_MOVE = 11;  // Servo de Movimento/Direção

// Instâncias dos servomotores
Servo servoLook;
Servo servoGrab;
Servo servoMove;

// Variáveis para controlar os ângulos atuais
int angleLook = 90;
int angleGrab = 90;
int angleMove = 90;

// Buffer para recebimento de comandos via Serial
String inputString = "";
bool stringComplete = false;

void setup() {
  // Inicialização da comunicação Serial a 9600 bps para o USB OTG do Pydroid 3
  Serial.begin(9600);
  inputString.reserve(50);

  // Inicialização dos pinos do sensor ultrassônico
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  // Associação dos servos aos pinos correspondentes
  servoLook.attach(PIN_SERVO_LOOK);
  servoGrab.attach(PIN_SERVO_GRAB);
  servoMove.attach(PIN_SERVO_MOVE);

  // Posicionamento inicial seguro dos servos (90 graus)
  servoLook.write(angleLook);
  servoGrab.write(angleGrab);
  servoMove.write(angleMove);

  delay(500);
}

// Função para ler a distância em centímetros do sensor HC-SR04
long readDistance() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duration = pulseIn(PIN_ECHO, HIGH, 20000); // Timeout de 20ms
  if (duration == 0) {
    return 999;
  }
  return duration * 0.034 / 2;
}

void loop() {
  // Processamento do comando completo recebido por Serial
  if (stringComplete) {
    inputString.trim();

    // Protocolo de comunicação:
    // "L:<graus>" -> Ajustar servo do olhar (0-180)
    // "G:<graus>" -> Ajustar servo da garra (0-180)
    // "M:<graus>" -> Ajustar servo de movimento (0-180)
    // "PING"      -> Retorna a distância atual imediatamente e confirma conexão

    if (inputString.startsWith("L:")) {
      int val = inputString.substring(2).toInt();
      if (val >= 0 && val <= 180) {
        angleLook = val;
        servoLook.write(angleLook);
        Serial.print("ACK:L:");
        Serial.println(angleLook);
      } else {
        Serial.println("ERR:L_OUT_OF_BOUNDS");
      }
    }
    else if (inputString.startsWith("G:")) {
      int val = inputString.substring(2).toInt();
      if (val >= 0 && val <= 180) {
        angleGrab = val;
        servoGrab.write(angleGrab);
        Serial.print("ACK:G:");
        Serial.println(angleGrab);
      } else {
        Serial.println("ERR:G_OUT_OF_BOUNDS");
      }
    }
    else if (inputString.startsWith("M:")) {
      int val = inputString.substring(2).toInt();
      if (val >= 0 && val <= 180) {
        angleMove = val;
        servoMove.write(angleMove);
        Serial.print("ACK:M:");
        Serial.println(angleMove);
      } else {
        Serial.println("ERR:M_OUT_OF_BOUNDS");
      }
    }
    else if (inputString == "PING") {
      long dist = readDistance();
      Serial.print("PONG:DIST:");
      Serial.println(dist);
    }
    else {
      Serial.print("ERR:UNKNOWN_CMD:");
      Serial.println(inputString);
    }

    // Limpa a string para o próximo comando
    inputString = "";
    stringComplete = false;
  }

  // Leitura de caracteres disponíveis na porta Serial
  while (Serial.available()) {
    char inChar = (char)Serial.read();
    if (inChar == '\n' || inChar == '\r') {
      if (inputString.length() > 0) {
        stringComplete = true;
      }
    } else {
      inputString += inChar;
    }
  }

  // Envio de distância periódico (a cada ~1 segundo se nenhuma interrupção ocorrer)
  static unsigned long lastDistTime = 0;
  if (millis() - lastDistTime > 1000) {
    long dist = readDistance();
    Serial.print("DIST:");
    Serial.println(dist);
    lastDistTime = millis();
  }
}
