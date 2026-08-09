/*
  robot_nano.ino
  Código de firmware para Arduino Nano de robô humanoide autônomo.
  Este sketch controla os atuadores (servomotores para olhar, pegar e desviar) e lê
  o sensor ultrassônico HC-SR04, comunicando-se com o tablet Android (Pydroid 3) via Serial.

  Conexões físicas sugeridas:
  - Servomotor Olhar (Cabeça/Pan): Pino Digital 9
  - Servomotor Pega (Braço/Garra): Pino Digital 10
  - Servomotor Desvia (Movimento/Perna): Pino Digital 11
  - Sensor Ultrassônico HC-SR04:
    * Trigger: Pino Digital 12
    * Echo: Pino Digital 13
  - Alimentação externa (ex: 5V ou 6V para os servos, compartilhando o GND com o Arduino).
*/

#include <Servo.h>

// Definição dos pinos dos servomotores
const int PIN_SERVO_OLHAR = 9;
const int PIN_SERVO_PEGA = 10;
const int PIN_SERVO_DESVIA = 11;

// Definição dos pinos do sensor ultrassônico HC-SR04
const int PIN_TRIGGER = 12;
const int PIN_ECHO = 13;

// Objetos Servo
Servo servoOlhar;
Servo servoPega;
Servo servoDesvia;

// Variáveis de estado dos servos
int anguloOlhar = 90;
int anguloPega = 90;
int anguloDesvia = 90;

// Configuração inicial
void setup() {
  // Inicialização da comunicação Serial (taxa de 115200 bps para maior velocidade)
  Serial.begin(115200);
  while (!Serial) {
    ; // Aguarda a conexão da porta serial (necessário para alguns Arduinos)
  }

  // Configuração dos pinos do sensor ultrassônico
  pinMode(PIN_TRIGGER, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  digitalWrite(PIN_TRIGGER, LOW);

  // Inicializa e anexa os servos aos pinos correspondentes
  servoOlhar.attach(PIN_SERVO_OLHAR);
  servoPega.attach(PIN_SERVO_PEGA);
  servoDesvia.attach(PIN_SERVO_DESVIA);

  // Define posições iniciais (neutras)
  servoOlhar.write(anguloOlhar);
  servoPega.write(anguloPega);
  servoDesvia.write(anguloDesvia);

  // Envia mensagem de inicialização bem-sucedida para o Tablet
  Serial.println("INFO: Arduino Nano Inicializado com Sucesso!");
}

// Função para ler a distância medida pelo sensor ultrassônico (em cm)
float lerDistancia() {
  // Gera um pulso curto no Trigger
  digitalWrite(PIN_TRIGGER, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIGGER, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIGGER, LOW);

  // Mede o tempo de resposta do pulso no Echo
  long duracao = pulseIn(PIN_ECHO, HIGH, 30000); // Timeout de 30ms (~5 metros de limite)

  if (duracao == 0) {
    return 999.0; // Sem obstáculo detectado no limite de leitura
  }

  // Calcula a distância baseada na velocidade do som (340 m/s ou 0.034 cm/us)
  float distancia = (duracao * 0.034) / 2.0;
  return distancia;
}

// Loop principal de execução
void loop() {
  // Verifica se há dados disponíveis para leitura na Serial vindo do Tablet/Pydroid 3
  if (Serial.available() > 0) {
    String comando = Serial.readStringUntil('\n');
    comando.trim(); // Remove espaços em branco ou caracteres de quebra de linha adicionais

    // Processa o comando recebido
    if (comando.startsWith("LOOK:")) {
      // Comando para mover o servo do Olhar. Exemplo: "LOOK:120"
      int angulo = comando.substring(5).toInt();
      if (angulo >= 0 && angulo <= 180) {
        anguloOlhar = angulo;
        servoOlhar.write(anguloOlhar);
        Serial.print("ACK:LOOK=");
        Serial.println(anguloOlhar);
      } else {
        Serial.println("ERR:Angulo do Olhar invalido");
      }
    }
    else if (comando.startsWith("GRAB:")) {
      // Comando para mover o servo de Pega. Exemplo: "GRAB:45"
      int angulo = comando.substring(5).toInt();
      if (angulo >= 0 && angulo <= 180) {
        anguloPega = angulo;
        servoPega.write(anguloPega);
        Serial.print("ACK:GRAB=");
        Serial.println(anguloPega);
      } else {
        Serial.println("ERR:Angulo do Pega invalido");
      }
    }
    else if (comando.startsWith("AVOID:")) {
      // Comando para mover o servo de Desvio/Movimento. Exemplo: "AVOID:150"
      int angulo = comando.substring(6).toInt();
      if (angulo >= 0 && angulo <= 180) {
        anguloDesvia = angulo;
        servoDesvia.write(anguloDesvia);
        Serial.print("ACK:AVOID=");
        Serial.println(anguloDesvia);
      } else {
        Serial.println("ERR:Angulo do Desvia invalido");
      }
    }
    else if (comando == "GET_DIST") {
      // Solicitação para ler a distância medida pelo HC-SR04
      float dist = lerDistancia();
      Serial.print("DIST:");
      Serial.println(dist);
    }
    else if (comando == "STATUS") {
      // Retorna o status atual completo do robô
      float dist = lerDistancia();
      Serial.print("STATUS:Olhar=");
      Serial.print(anguloOlhar);
      Serial.print("|Pega=");
      Serial.print(anguloPega);
      Serial.print("|Desvia=");
      Serial.print(anguloDesvia);
      Serial.print("|Distancia=");
      Serial.println(dist);
    }
    else {
      // Comando não reconhecido
      Serial.print("ERR:Comando nao reconhecido: ");
      Serial.println(comando);
    }
  }

  // Pequeno delay para evitar sobrecarga de processamento
  delay(15);
}
