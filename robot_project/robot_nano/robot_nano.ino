/**
 * @file robot_nano.ino
 * @brief Código do Arduino Nano para controle do Robô Humanoide Autônomo.
 *
 * Este programa controla os servomotores do robô (braços, pernas e cabeça) e
 * realiza a leitura do sensor ultrassônico HC-SR04 para detecção de obstáculos.
 * Ele interage com o tablet Android (rodando Python no Pydroid 3) via porta Serial (USB OTG).
 *
 * Pinagem recomendada:
 * - Servos:
 *   - Servo 1: Cabeça (Giro/Olhar) -> Pin 3
 *   - Servo 2: Braço Esquerdo (Pega/Movimento) -> Pin 5
 *   - Servo 3: Braço Direito (Pega/Movimento) -> Pin 6
 *   - Servo 4: Perna Esquerda (Passo/Desvio) -> Pin 9
 *   - Servo 5: Perna Direita (Passo/Desvio) -> Pin 10
 * - Sensor Ultrassônico HC-SR04:
 *   - Trigger -> Pin 11
 *   - Echo -> Pin 12
 */

#include <Servo.h>

// Definições de Pinos para Servos
const int PIN_SERVO_CABECA = 3;
const int PIN_SERVO_BRACO_ESQ = 5;
const int PIN_SERVO_BRACO_DIR = 6;
const int PIN_SERVO_PERNA_ESQ = 9;
const int PIN_SERVO_PERNA_DIR = 10;

// Definições de Pinos para o Sensor Ultrassônico
const int PIN_TRIG = 11;
const int PIN_ECHO = 12;

// Objetos Servo
Servo servoCabeca;
Servo servoBracoEsq;
Servo servoBracoDir;
Servo servoPernaEsq;
Servo servoPernaDir;

// Posições iniciais / neutras dos servos (graus)
const int POS_NEUTRA_CABECA = 90;
const int POS_NEUTRA_BRACO_ESQ = 90;
const int POS_NEUTRA_BRACO_DIR = 90;
const int POS_NEUTRA_PERNA_ESQ = 90;
const int POS_NEUTRA_PERNA_DIR = 90;

// Variáveis para temporização de leituras e comandos
unsigned long ultimoTempoSensor = 0;
const unsigned long intervaloSensor = 100; // Lê sensor a cada 100ms

void setup() {
  // Inicialização da comunicação Serial
  Serial.begin(115200);
  while (!Serial) {
    ; // Aguarda conexão serial (importante para USB nativo, opcional no Nano)
  }

  // Configuração dos pinos do sensor ultrassônico
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  // Inicialização e fixação dos servos em suas posições neutras
  servoCabeca.attach(PIN_SERVO_CABECA);
  servoBracoEsq.attach(PIN_SERVO_BRACO_ESQ);
  servoBracoDir.attach(PIN_SERVO_BRACO_DIR);
  servoPernaEsq.attach(PIN_SERVO_PERNA_ESQ);
  servoPernaDir.attach(PIN_SERVO_PERNA_DIR);

  moverTodosParaNeutro();
}

void loop() {
  // 1. Processar comandos vindos do Python (Android/Pydroid 3 via USB OTG)
  processarComandosSeriais();

  // 2. Realizar leituras periódicas do sensor ultrassônico e enviar telemetria
  unsigned long tempoAtual = millis();
  if (tempoAtual - ultimoTempoSensor >= intervaloSensor) {
    ultimoTempoSensor = tempoAtual;
    long distancia = medirDistancia();
    enviarTelemetria(distancia);
  }
}

/**
 * @brief Move todos os servos para suas posições neutras de calibração.
 */
void moverTodosParaNeutro() {
  servoCabeca.write(POS_NEUTRA_CABECA);
  servoBracoEsq.write(POS_NEUTRA_BRACO_ESQ);
  servoBracoDir.write(POS_NEUTRA_BRACO_DIR);
  servoPernaEsq.write(POS_NEUTRA_PERNA_ESQ);
  servoPernaDir.write(POS_NEUTRA_PERNA_DIR);
}

/**
 * @brief Mede a distância em centímetros usando o sensor HC-SR04.
 * @return Distância em centímetros ou -1 se houver falha de leitura.
 */
long medirDistancia() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  long duracao = pulseIn(PIN_ECHO, HIGH, 30000); // Timeout de 30ms (~5 metros)
  if (duracao == 0) {
    return -1; // Leitura inválida ou sem obstáculos próximos
  }

  // Cálculo da distância em centímetros (velocidade do som = 343 m/s)
  long distanciaCm = duracao * 0.0343 / 2;
  return distanciaCm;
}

/**
 * @brief Envia telemetria de distância e posições dos servos para o Python.
 */
void enviarTelemetria(long distancia) {
  // Formato: DIST:<distancia_cm>;C:<cabeça>;BLE:<braço_esq>;BLD:<braço_dir>;PE:<perna_esq>;PD:<perna_dir>
  Serial.print("DIST:");
  Serial.print(distancia);
  Serial.print(";C:");
  Serial.print(servoCabeca.read());
  Serial.print(";BLE:");
  Serial.print(servoBracoEsq.read());
  Serial.print(";BLD:");
  Serial.print(servoBracoDir.read());
  Serial.print(";PE:");
  Serial.print(servoPernaEsq.read());
  Serial.print(";PD:");
  Serial.println(servoPernaDir.read());
}

/**
 * @brief Processa comandos seriais vindos do tablet Android.
 * Comandos esperados (com terminação '\n'):
 * - CMD:MOVE:<servo_id>:<angulo> -> Move um servo específico
 *   - servo_id: C (cabeça), BLE (braço esquerdo), BLD (braço direito), PE (perna esquerda), PD (perna direita)
 *   - angulo: 0 a 180
 * - CMD:NEUTRO -> Move todos os servos para a posição inicial
 * - CMD:ACAO:PISCAR -> Exemplo de ação conjugada
 */
void processarComandosSeriais() {
  if (Serial.available() > 0) {
    String comando = Serial.readStringUntil('\n');
    comando.trim();

    if (comando.startsWith("CMD:MOVE:")) {
      // Exemplo: CMD:MOVE:C:120
      int indexPrimeiroDoisPontos = comando.indexOf(':', 9);
      if (indexPrimeiroDoisPontos != -1) {
        String servoId = comando.substring(9, indexPrimeiroDoisPontos);
        String anguloStr = comando.substring(indexPrimeiroDoisPontos + 1);
        int angulo = anguloStr.toInt();

        // Limita o ângulo de segurança do servo
        angulo = constrain(angulo, 0, 180);

        if (servoId.equals("C")) {
          servoCabeca.write(angulo);
        } else if (servoId.equals("BLE")) {
          servoBracoEsq.write(angulo);
        } else if (servoId.equals("BLD")) {
          servoBracoDir.write(angulo);
        } else if (servoId.equals("PE")) {
          servoPernaEsq.write(angulo);
        } else if (servoId.equals("PD")) {
          servoPernaDir.write(angulo);
        }
      }
    } else if (comando.equals("CMD:NEUTRO")) {
      moverTodosParaNeutro();
    }
  }
}
