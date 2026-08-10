/**
 * @file robot_nano.ino
 * @brief Firmware para o Robô Humanoide Autônomo (Arduino Nano).
 *
 * Este código controla os servomotores do kit iniciante (para ações de desviar, pegar, olhar)
 * e realiza a leitura do sensor ultrassônico HC-SR04 para detecção de obstáculos.
 * A comunicação é realizada via Serial (USB OTG) com o tablet Android (Pydroid 3).
 *
 * MAPEAMENTO DE PINOS (Hardware):
 * - Servo Olhar (Cabeça): Pin 9
 * - Servo Braço (Pegar/Membro): Pin 10
 * - Servo Garra (Pegar/Mão): Pin 11
 * - Servo Perna Esquerda (Desviar/Andar): Pin 5
 * - Servo Perna Direita (Desviar/Andar): Pin 6
 * - Sensor Ultrassônico HC-SR04:
 *   - Trigger: Pin 3
 *   - Echo: Pin 4
 *
 * IMPORTANTE PARA ALIMENTAÇÃO:
 * Não alimente os servomotores diretamente pelo pino 5V do Arduino Nano!
 * Use uma fonte de alimentação externa de 5V a 6V (como um pack de pilhas ou bateria)
 * dedicada aos servos, e interconecte o GND da fonte externa ao GND do Arduino.
 */

#include <Servo.h>

// Definição dos Pinos dos Servomotores
const int PIN_SERVO_OLHAR = 9;
const int PIN_SERVO_BRACO = 10;
const int PIN_SERVO_GARRA = 11;
const int PIN_SERVO_PERNA_ESQ = 5;
const int PIN_SERVO_PERNA_DIR = 6;

// Definição dos Pinos do Sensor Ultrassônico HC-SR04
const int PIN_TRIG = 3;
const int PIN_ECHO = 4;

// Instanciação dos Servos
Servo servoOlhar;
Servo servoBraco;
Servo servoGarra;
Servo servoPernaEsq;
Servo servoPernaDir;

// Variáveis para Controle de Estado
int anguloOlhar = 90;
int anguloBraco = 90;
int anguloGarra = 90;
int anguloPernaEsq = 90;
int anguloPernaDir = 90;

// Configuração Inicial do Sistema
void setup() {
  // Inicialização da porta serial a 115200 bps para comunicação rápida com o Tablet
  Serial.begin(115200);
  while (!Serial) {
    ; // Aguarda a conexão da porta serial (necessário para alguns Arduinos)
  }

  // Configuração dos pinos do sensor ultrassônico
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  digitalWrite(PIN_TRIG, LOW);

  // Associação dos pinos aos objetos Servo
  servoOlhar.attach(PIN_SERVO_OLHAR);
  servoBraco.attach(PIN_SERVO_BRACO);
  servoGarra.attach(PIN_SERVO_GARRA);
  servoPernaEsq.attach(PIN_SERVO_PERNA_ESQ);
  servoPernaDir.attach(PIN_SERVO_PERNA_DIR);

  // Inicialização dos servos em uma posição neutra (90 graus)
  posicionarNeutral();

  // Envia mensagem indicando inicialização bem-sucedida
  Serial.println("ROBOT_INIT_OK");
}

// Loop Principal do Firmware
void loop() {
  // Processamento de comandos vindos da comunicação serial (USB OTG)
  if (Serial.available() > 0) {
    String comandoCompleto = Serial.readStringUntil('\n');
    comandoCompleto.trim(); // Remove espaços e caracteres de nova linha
    processarComando(comandoCompleto);
  }
}

// Função para colocar todos os servos na posição neutra de calibração
void posicionarNeutral() {
  anguloOlhar = 90;
  anguloBraco = 90;
  anguloGarra = 90;
  anguloPernaEsq = 90;
  anguloPernaDir = 90;

  servoOlhar.write(anguloOlhar);
  servoBraco.write(anguloBraco);
  servoGarra.write(anguloGarra);
  servoPernaEsq.write(anguloPernaEsq);
  servoPernaDir.write(anguloPernaDir);
}

// Função para medir a distância utilizando o sensor ultrassônico
long medirDistancia() {
  // Limpa o Trigger
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);

  // Define o Trigger para HIGH por 10 microssegundos para emitir o pulso
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  // Lê o tempo de viagem da onda em microssegundos
  long duracao = pulseIn(PIN_ECHO, INPUT, 30000); // Timeout de 30ms (limita leitura a ~5 metros)

  if (duracao == 0) {
    return 999; // Retorna valor alto caso não encontre obstáculo no limite
  }

  // Calcula a distância em centímetros (velocidade do som é 340 m/s ou ~29 microssegundos por cm)
  long distancia = duracao / 29 / 2;
  return distancia;
}

// Processador de Protocolo de Comandos
// Protocolo aceita comandos no formato: "CMD,PARAM1,PARAM2"
void processarComando(String cmd) {
  if (cmd.length() == 0) return;

  // Comando de Ping/Ultrassônico simples
  if (cmd == "PING") {
    long dist = medirDistancia();
    Serial.print("DISTANCE:");
    Serial.println(dist);
    return;
  }

  // Comando para resetar a posição para o estado neutro
  if (cmd == "RESET") {
    posicionarNeutral();
    Serial.println("OK:RESET_SUCCESS");
    return;
  }

  // Comandos complexos com parâmetros
  int indexPrimeiraVirgula = cmd.indexOf(',');
  if (indexPrimeiraVirgula == -1) {
    Serial.println("ERROR:INVALID_CMD_FORMAT");
    return;
  }

  String tipoComando = cmd.substring(0, indexPrimeiraVirgula);
  String parametros = cmd.substring(indexPrimeiraVirgula + 1);

  if (tipoComando == "LOOK") {
    // Exemplo: LOOK,90
    int angulo = parametros.toInt();
    if (angulo >= 0 && angulo <= 180) {
      anguloOlhar = angulo;
      servoOlhar.write(anguloOlhar);
      Serial.print("OK:LOOK=");
      Serial.println(anguloOlhar);
    } else {
      Serial.println("ERROR:ANGLE_OUT_OF_BOUNDS");
    }
  }
  else if (tipoComando == "GRIP") {
    // Exemplo: GRIP,120 (Garra)
    int angulo = parametros.toInt();
    if (angulo >= 0 && angulo <= 180) {
      anguloGarra = angulo;
      servoGarra.write(anguloGarra);
      Serial.print("OK:GRIP=");
      Serial.println(anguloGarra);
    } else {
      Serial.println("ERROR:ANGLE_OUT_OF_BOUNDS");
    }
  }
  else if (tipoComando == "ARM") {
    // Exemplo: ARM,45 (Braço)
    int angulo = parametros.toInt();
    if (angulo >= 0 && angulo <= 180) {
      anguloBraco = angulo;
      servoBraco.write(anguloBraco);
      Serial.print("OK:ARM=");
      Serial.println(anguloBraco);
    } else {
      Serial.println("ERROR:ANGLE_OUT_OF_BOUNDS");
    }
  }
  else if (tipoComando == "MOVE") {
    // Exemplo: MOVE,pernaEsq,pernaDir -> MOVE,120,60
    int indexSegundaVirgula = parametros.indexOf(',');
    if (indexSegundaVirgula == -1) {
      Serial.println("ERROR:MOVE_PARAMS_MISSING");
      return;
    }
    String param1 = parametros.substring(0, indexSegundaVirgula);
    String param2 = parametros.substring(indexSegundaVirgula + 1);

    int angEsq = param1.toInt();
    int angDir = param2.toInt();

    if (angEsq >= 0 && angEsq <= 180 && angDir >= 0 && angDir <= 180) {
      anguloPernaEsq = angEsq;
      anguloPernaDir = angDir;
      servoPernaEsq.write(anguloPernaEsq);
      servoPernaDir.write(anguloPernaDir);
      Serial.print("OK:MOVE=");
      Serial.print(anguloPernaEsq);
      Serial.print(",");
      Serial.println(anguloPernaDir);
    } else {
      Serial.println("ERROR:MOVE_OUT_OF_BOUNDS");
    }
  }
  else if (tipoComando == "STATE") {
    // Envia o estado completo atual de sensores e atuadores
    long dist = medirDistancia();
    Serial.print("STATE:DIST=");
    Serial.print(dist);
    Serial.print(";OLHAR=");
    Serial.print(anguloOlhar);
    Serial.print(";BRACO=");
    Serial.print(anguloBraco);
    Serial.print(";GARRA=");
    Serial.print(anguloGarra);
    Serial.print(";PERNA_ESQ=");
    Serial.print(anguloPernaEsq);
    Serial.print(";PERNA_DIR=");
    Serial.println(anguloPernaDir);
  }
  else {
    Serial.print("ERROR:UNKNOWN_COMMAND:");
    Serial.println(tipoComando);
  }
}
