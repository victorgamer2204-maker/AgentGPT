# Robô Humanoide Autônomo com Aprendizado por Reforço (Pydroid 3 + Arduino Nano)

Este projeto contém o sistema completo de software para um **Robô Humanoide Autônomo Geral** que aprende com o tempo através de Aprendizado por Reforço (Q-Learning), possui memória persistente local, capacidades de visão computacional (rastreamento e desvio de obstáculos) e interação por voz inteligente (integração direta com o Google Gemini).

O projeto é otimizado para rodar diretamente de um **Tablet Android usando o aplicativo Pydroid 3** (conectado por cabo USB OTG ao Arduino Nano) ou de um computador antigo, utilizando a tela do tablet como a "cara" interativa do robô e interface de configuração manual.

## 🛠️ Arquitetura de Hardware do Robô

*   **Processamento Central:** Tablet Android (com Pydroid 3) ou Computador Antigo com teclado/mouse.
*   **Placa de Controle:** **Arduino Nano** (Não usa ESP32).
*   **Atuadores:** Servomotores (kit iniciante) conectados às articulações (braços, pernas e pescoço).
*   **Sensores:** Sensor ultrassônico **HC-SR04** (para detecção física de obstáculos).
*   **Visão:** Câmeras nativas do Tablet (frontais/traseiras) via OpenCV.
*   **Conexão:** Cabo USB OTG ligando o Tablet diretamente ao Arduino Nano.

---

## 📂 Estrutura de Arquivos Criados

*   `robot_nano/robot_nano.ino`: Código (Sketch C++) para gravação no Arduino Nano. Gerencia a leitura do HC-SR04 de forma não-bloqueante e controla a angulação de até 6 servomotores via comandos enviados pela porta Serial.
*   `humanoid_robot.py`: Script Python principal otimizado para Pydroid 3. Contém o controle por Q-Learning, visão computacional com OpenCV, comunicação serial e a interface de conversa inteligente com a API do Google Gemini.
*   `test_humanoid.py`: Suíte de testes automatizados para verificar e validar o algoritmo de aprendizado, cálculos de recompensa e o fluxo de dados.
*   `q_table.json`: Arquivo gerado em tempo de execução para manter a memória persistente das experiências aprendidas pelo robô.

---

## 🚀 Como Configurar e Executar

### 1. Preparação do Arduino Nano
1. Abra o arquivo `robot_nano/robot_nano.ino` na IDE do Arduino no seu computador.
2. Conecte os Servomotores nos pinos digitais do Arduino Nano conforme especificado:
   *   **Servo 0 (Pescoço Yaw):** Pino `3`
   *   **Servo 1 (Pescoço Pitch):** Pino `4`
   *   **Servo 2 (Braço Esquerdo):** Pino `5`
   *   **Servo 3 (Braço Direito):** Pino `6`
   *   **Servo 4 (Perna/Pé Esquerdo):** Pino `7`
   *   **Servo 5 (Perna/Pé Direito):** Pino `8`
3. Conecte o sensor ultrassônico **HC-SR04**:
   *   **TRIG_PIN:** Pino `11`
   *   **ECHO_PIN:** Pino `12`
   *   **VCC:** `5V`
   *   **GND:** `GND`
4. Selecione a placa **Arduino Nano** na IDE e faça o upload do código.

### 2. Configurando o Tablet Android (Pydroid 3)
1. Instale o **Pydroid 3** da Google Play Store no seu Tablet.
2. Abra o Pydroid 3, vá no menu lateral em **Pip** e instale as seguintes dependências:
   ```bash
   numpy
   opencv-python
   requests
   pyserial
   ```
   *(Caso não consiga instalar alguma biblioteca nativa no tablet, o script entrará automaticamente no modo simulado para garantir que o robô funcione mesmo sem hardware conectado!)*
3. Conecte o Arduino Nano ao Tablet Android usando o adaptador **Cabo USB OTG**.

### 3. Configurando a Inteligência (Google Gemini API)
1. Para dar a capacidade de fala e raciocínio ao robô, configure sua chave da API do Gemini. No terminal do Pydroid 3 ou no ambiente, defina a variável:
   ```bash
   export GEMINI_API_KEY="SUA_CHAVE_AQUI"
   ```
2. Se a chave não for fornecida, o robô continuará funcionando perfeitamente em modo de conversação offline básico local.

### 4. Executando o Robô
Rode o script `humanoid_robot.py` no Pydroid 3. O menu interativo aparecerá na tela do tablet permitindo:
1. **Iniciar Modo Autônomo (Aprendizado por Reforço):** O robô passará a andar, detectar obstáculos pelo HC-SR04, buscar rostos com a câmera do tablet e tomar decisões de locomoção, salvando tudo o que aprendeu no arquivo `q_table.json`.
2. **Conversar com o Robô:** Digite ou fale com o robô, que usará o modelo do Gemini para responder com personalidade e usar o motor de Text-to-Speech (Voz) do Android para falar de volta com você.
3. **Testar Motores Manualmente:** Permite ajustar os ângulos de cada servo para calibração rápida.
4. **Visualizar a Tabela Q:** Veja em tempo real as notas de recompensa que o robô atribuiu a cada ação dependendo de cada estado físico de perigo ou proximidade.

---

## 🧠 Como Funciona o Aprendizado (Reinforcement Learning)

O robô aprende por tentativa, erro e recompensa (Q-Learning):
*   **Estado:** Junção de `[Obstáculo_Detectado]` (Longe, Perto, Muito Perto) + `[Face_Detectada]` (Não, Esquerda, Centro, Direita).
*   **Ações:** Andar para Frente, Dar Ré (Desviar), Girar Cabeça (Olhar Esquerda/Direita) ou movimentar Pernas de forma direcional.
*   **Recompensas (Reward):**
    *   **Penalidade Extrema (-15):** Se colidir ou aproximar muito de um obstáculo físico.
    *   **Grande Recompensa (+20):** Se detectar perigo e conseguir usar a ação de Ré ou Giro para escapar e ficar livre de obstáculos.
    *   **Recompensa de Interação (+15):** Se girar o pescoço e conseguir alinhar o seu olhar visual centralizadamente com o rosto do usuário.

Toda vez que o robô faz uma escolha, ele grava as tabelas de notas em um arquivo local `q_table.json` para nunca esquecer as experiências de desvio de colisões e de interação social que aprendeu nas iterações anteriores!
