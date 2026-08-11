/**
 * @file robot_nano.ino
 * @brief Sketch Arduino Nano para controle do robô humanoide autônomo.
 *
 * Este programa controla os servomotores do robô e lê o sensor de distância
 * ultrassônico HC-SR04. A comunicação é realizada via Serial (USB OTG) a
 * uma taxa de 9600 bps com o tablet Android (rodando Python no Pydroid 3).
 *
 * Motores controlados:
 * - Servo Olhar (Pan/Tilt)
 * - Servo de Desvio (Direção/Cabeça ou Quadril)
 * - Servo de Garra (Pega/Manipulação)
 * - Servo de Locomoção (Movimento básico das pernas)
 *
 * Sensor Ultrassônico HC-SR04:
 * - Trigger Pin: 2
 * - Echo Pin: 3
 */

#include <Servo.h>

// Definição dos pinos para os servos
#define PIN_SERVO_OLHAR     5  // Pan/Tilt do olhar do robô
#define PIN_SERVO_DESVIO    6  // Direção ou quadril para desvio de obstáculos
#define PIN_SERVO_PEGA      7  // Garra de manipulação (pegar/soltar)
#define PIN_SERVO_PERNA     8  // Perna ou servo de locomoção principal

// Definição dos pinos do sensor ultrassônico HC-SR04
#define PIN_TRIG            2
#define PIN_ECHO            3

// Declaração dos objetos Servo
Servo servoOlhar;
Servo servoDesvio;
Servo servoPega;
Servo servoPerna;

// Estados iniciais das posições dos servos
int posOlhar = 90;
int posDesvio = 90;
int posPega = 90;
int posPerna = 90;

// Variáveis para leitura de comando serial
String inputString = "";
bool stringComplete = false;

// Intervalo para envio de telemetria (leitura de distância)
unsigned long ultimoEnvioDistancia = 0;
const unsigned long intervaloEnvio = 500; // Envia distância a cada 500ms

void setup() {
  // Inicialização da porta serial
  Serial.begin(9600);

  // Configuração dos pinos do sensor ultrassônico
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  // Associação dos pinos aos servos correspondentes
  servoOlhar.attach(PIN_SERVO_OLHAR);
  servoDesvio.attach(PIN_SERVO_DESVIO);
  servoPega.attach(PIN_SERVO_PEGA);
  servoPerna.attach(PIN_SERVO_PERNA);

  // Posicionamento inicial seguro dos servos (90 graus)
  servoOlhar.write(posOlhar);
  servoDesvio.write(posDesvio);
  servoPega.write(posPega);
  servoPerna.write(posPerna);

  // Reserva de espaço para a string de entrada serial
  inputString.reserve(50);

  // Mensagem de inicialização
  Serial.println("SYS:Iniciado");
}

void loop() {
  // Processamento do comando serial recebido
  if (stringComplete) {
    processarComando(inputString);
    inputString = "";
    stringComplete = false;
  }

  // Monitoramento e envio periódico da distância do HC-SR04
  unsigned long tempoAtual = millis();
  if (tempoAtual - ultimoEnvioDistancia >= intervaloEnvio) {
    long distancia = lerDistancia();
    Serial.print("DIST:");
    Serial.println(distancia);
    ultimoEnvioDistancia = tempoAtual;
  }
}

/**
 * @brief Lê a distância utilizando o sensor ultrassônico HC-SR04.
 * @return Distância medida em centímetros. Retorna -1 se houver erro ou leitura inválida.
 */
long lerDistancia() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  // Medição da duração do pulso de retorno no pino Echo
  long duracao = pulseIn(PIN_ECHO, HIGH, 30000); // Timeout de 30ms (~5 metros de alcance máx)

  if (duracao == 0) {
    return -1; // Leitura fora de alcance ou erro
  }

  // Conversão de microsegundos para centímetros (velocidade do som ~340m/s ou 29.1 microsegundos por cm)
  long distancia = duracao / 29.1 / 2.0;
  return distancia;
}

/**
 * @brief Processa comandos recebidos pela porta serial.
 * Formatos aceitos:
 * - "M:OLHAR:angulo" (ex: "M:OLHAR:120")
 * - "M:DESVIO:angulo" (ex: "M:DESVIO:45")
 * - "M:PEGA:angulo" (ex: "M:PEGA:10") -> para prender/pegar
 * - "M:PERNA:angulo" (ex: "M:PERNA:160")
 * - "PING" -> responde "PONG"
 * @param cmd String contendo o comando completo recebido.
 */
void processarComando(String cmd) {
  cmd.trim();

  if (cmd == "PING") {
    Serial.println("PONG");
    return;
  }

  if (cmd.startsWith("M:")) {
    // Parser simples de string
    int primeiroDoisPontos = cmd.indexOf(':', 2);
    if (primeiroDoisPontos != -1) {
      String motor = cmd.substring(2, primeiroDoisPontos);
      String valorStr = cmd.substring(primeiroDoisPontos + 1);
      int angulo = valorStr.toInt();

      // Validação do ângulo limite (0 a 180 graus)
      if (angulo >= 0 && angulo <= 180) {
        if (motor == "OLHAR") {
          posOlhar = angulo;
          servoOlhar.write(posOlhar);
          Serial.print("ACK:OLHAR:");
          Serial.println(posOlhar);
        } else if (motor == "DESVIO") {
          posDesvio = angulo;
          servoDesvio.write(posDesvio);
          Serial.print("ACK:DESVIO:");
          Serial.println(posDesvio);
        } else if (motor == "PEGA") {
          posPega = angulo;
          servoPega.write(posPega);
          Serial.print("ACK:PEGA:");
          Serial.println(posPega);
        } else if (motor == "PERNA") {
          posPerna = angulo;
          servoPerna.write(posPerna);
          Serial.print("ACK:PERNA:");
          Serial.println(posPerna);
        } else {
          Serial.print("ERR:Motor invalido: ");
          Serial.println(motor);
        }
      } else {
        Serial.print("ERR:Angulo fora de faixa (0-180): ");
        Serial.println(angulo);
      }
    } else {
      Serial.println("ERR:Formato de comando motor invalido");
    }
  } else {
    Serial.print("ERR:Comando desconhecido: ");
    Serial.println(cmd);
  }
}

/**
 * @brief Evento serial acionado automaticamente quando há dados disponíveis no buffer.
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
