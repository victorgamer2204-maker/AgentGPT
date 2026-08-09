# Projeto Robô Humanoide Autônomo Geral (Pydroid 3 & Arduino Nano)

Este diretório contém a arquitetura de software completa para o desenvolvimento de um **Robô Humanoide Autônomo Geral**, projetado especificamente para ser controlado via **Pydroid 3** em um tablet Android conectado via USB OTG a um **Arduino Nano**.

O robô possui inteligência avançada, aprendendo continuamente por **Aprendizado por Reforço (Q-Learning)** com persistência de memória local, integrando visão computacional, chatbot avançado via **Google Gemini API** e capacidade de interação de voz.

---

## 🚀 Arquitetura e Estrutura de Arquivos

O projeto é estruturado de forma limpa, modular e extensivamente documentada em português:

```text
robot_project/
├── robot_nano/
│   └── robot_nano.ino     # Firmware completo para o Arduino Nano (atuadores e sensor)
├── humanoid_robot.py       # Controlador Python unificado rodando no tablet Android (Pydroid 3)
├── test_humanoid.py       # Suíte completa de testes unitários do robô
└── README.md              # Este guia detalhado de montagem e funcionamento (em português)
```

---

## 🛠️ Montagem do Hardware e Conexões (Arduino Nano)

Como você está utilizando um **kit iniciante** com um **Arduino Nano** e servomotores comuns, as conexões elétricas e mecânicas devem seguir o seguinte esquema:

### Atuadores (Servomotores)
1. **Servo de Olhar (Pan da Cabeça)**: Responsável por mover a cabeça horizontalmente para buscar objetos e monitorar o ambiente.
   * **Pino de Sinal**: Conectar ao **Pino Digital 9** do Arduino Nano.
2. **Servo de Pega (Garra/Braço)**: Responsável por fechar e abrir a garra robótica para pegar objetos.
   * **Pino de Sinal**: Conectar ao **Pino Digital 10** do Arduino Nano.
3. **Servo de Desvio (Movimentação/Rodas/Pernas)**: Aciona o mecanismo físico de manobra para desviar de colisões.
   * **Pino de Sinal**: Conectar ao **Pino Digital 11** do Arduino Nano.

### Sensor Ultrassônico (HC-SR04)
Utilizado para medir a distância física até obstáculos em tempo real:
* **Trigger (Gatilho)**: Conectar ao **Pino Digital 12** do Arduino Nano.
* **Echo (Eco)**: Conectar ao **Pino Digital 13** do Arduino Nano.
* **VCC**: Conectar ao pino de **5V** do Arduino Nano.
* **GND**: Conectar ao pino **GND** do Arduino Nano.

⚠️ **Dica de Alimentação Importante:**
Servomotores demandam muita corrente elétrica. Não alimente todos os 3 servos diretamente pelo pino 5V do Arduino Nano, pois isso causará quedas de energia no microcontrolador. Use uma fonte externa (ex: suporte para 4 pilhas recarregáveis AA de 1.2V ou fonte de 5V) para alimentar o positivo e negativo dos servos, ligando o **GND** da fonte externa diretamente ao **GND do Arduino Nano** (GND comum).

---

## 🧠 Recursos do Software (`humanoid_robot.py`)

O código Python centraliza os conceitos mais avançados de robótica cognitiva de forma simplificada e robusta para rodar no Pydroid 3:

1. **Aprendizado por Reforço (Q-Learning)**:
   * Mapeia os estados do robô (`OBJETO_DETECTADO_SEM_OBSTACULO`, `SEM_OBJETO_OBSTACULO_PRESENTE`, etc.).
   * Toma ações inteligentes utilizando a política epsilon-greedy para equilibrar exploração do desconhecido e explotação do melhor comportamento aprendido.
   * Salva a tabela Q aprendida de forma persistente e imediata em um arquivo local `q_table.json`, permitindo que o robô lembre de tudo mesmo após ser desligado.
2. **Visão Computacional (OpenCV)**:
   * Captura frames usando as câmeras integradas do próprio tablet (que funciona como a face/tela do robô).
   * Processa a imagem para detectar objetos brilhantes de interesse ou grandes massas de obstáculos visuais.
   * Possui fallback simulado inteligente se as permissões de câmera do Pydroid 3 estiverem restritas.
3. **Inteligência Conversacional (Google Gemini API)**:
   * Chatbot natural configurado com personalidade de robô humanoide amigável.
   * Respostas interativas em português.
   * Caso o tablet fique offline, o sistema ativa um banco de respostas inteligentes local.
4. **Comunicação Serial USB OTG**:
   * Comunica-se de forma assíncrona com o Arduino Nano a 115200 bps.
   * Caso o Arduino não esteja acoplado no momento da inicialização, o Python ativa automaticamente um simulador do hardware para testes de bancada.
5. **Menu de Configuração Manual**:
   * Uma interface interativa que permite movimentar os servos individualmente de 0 a 180 graus, ler a distância do sensor ultrassônico e visualizar a tabela de aprendizado por reforço.

---

## 💻 Instruções de Uso no Pydroid 3 (Android)

1. **Instalação das dependências no Pydroid 3**:
   Abra o menu lateral do Pydroid 3, vá em **Pip** e instale as bibliotecas necessárias:
   * `pyserial` (Para comunicação USB OTG com o Arduino)
   * `google-generativeai` (Para o chatbot do Gemini)
   * `opencv-python` (Se disponível na sua arquitetura Android para visão computacional)
   * `plyer` (Para síntese de voz nativa no tablet)

2. **Como Executar o Controlador**:
   Carregue o arquivo `humanoid_robot.py` no aplicativo Pydroid 3 e pressione o botão amarelo **Play**.
   Você terá a opção de iniciar no modo autônomo de aprendizado imediato ou abrir o painel de testes manuais dos servos.

---

## 🧪 Como Rodar os Testes Unitários

Para garantir o perfeito funcionamento e integridade de todos os algoritmos lógicos e simulações, você pode rodar os testes unitários integrados a partir do terminal com o seguinte comando:

```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```

Isso validará o comportamento do algoritmo de Q-Learning, a persistência de arquivos JSON, o processamento de respostas do Gemini e a simulação de comandos seriais com o Arduino Nano.
