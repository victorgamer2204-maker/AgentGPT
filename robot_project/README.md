# Robô Humanoide Autônomo Geral Inteligente (Pydroid 3 & Arduino Nano)

Este diretório contém os códigos e especificações de hardware/software para desenvolver um robô humanoide autônomo interativo de uso geral. O sistema é baseado em um **Arduino Nano** para controle físico dos servomotores e sensores, e um **Tablet Android** executando o **Pydroid 3** atuando como o "cérebro" do robô, integrando Visão Computacional, Inteligência Artificial Generativa e Aprendizado por Reforço.

---

## 🚀 Funcionalidades

1. **Visão Computacional Avançada (OpenCV)**: Detecção de cores, formas e objetos pelo tablet para que o robô determine onde focar o olhar ou onde esticar a garra.
2. **Inteligência Artificial Generativa (Google Gemini API)**: Diálogos ricos, dinâmicos e contextualizados com a personalidade de um assistente robótico autônomo, falando em Português.
3. **Aprendizado por Reforço (RL - Q-Learning)**: O robô decide de forma inteligente as ações com base nas distâncias lidas e feedbacks de recompensa (colisões reduzem pontos, desvios corretos adicionam pontos). A tabela de aprendizado é persistida localmente no arquivo `q_table.json`.
4. **Comunicação por Cabo USB OTG (Serial)**: Envio estruturado de pacotes de comando para acionamento de servos e recepção contínua da leitura do sensor ultrassônico.
5. **Síntese de Voz (TTS)**: O robô fala de forma autônoma através dos alto-falantes do tablet Android.

---

## 🛠️ Arquitetura de Hardware e Conexões

### Componentes Utilizados:
- **Cérebro / Cara do Robô**: Tablet Android antigo (com suporte a USB OTG e câmera frontal/traseira).
- **Controlador Físico**: Arduino Nano V3.0 (Atmega328p).
- **Cabo de Comunicação**: Cabo USB OTG conectado do tablet para a porta USB Mini do Arduino Nano.
- **Sensoriamento**: 1x Sensor Ultrassônico HC-SR04 (posicionado na cabeça ou torso).
- **Atuadores (Servomotores do Kit Iniciante)**:
  - **Servo Olhar (Pan/Tilt)**: Pino Digital `D5`
  - **Servo Desvio (Direção/Quadril)**: Pino Digital `D6`
  - **Servo Pega (Garra de Manipulação)**: Pino Digital `D7`
  - **Servo Perna (Locomoção)**: Pino Digital `D8`

### Pinagem do Sensor HC-SR04 no Arduino Nano:
- `VCC` -> `5V` (ou fonte externa regulada)
- `GND` -> `GND`
- `Trig` -> Pino Digital `D2`
- `Echo` -> Pino Digital `D3`

> ⚠️ **Importante**: Servomotores podem consumir picos altos de corrente. Recomenda-se fortemente alimentar os servos usando uma fonte de energia externa (como um carregador de celular de 5V ou bateria externa) unindo os pinos `GND` da fonte externa e do Arduino Nano.

---

## 📂 Estrutura de Arquivos

```bash
robot_project/
├── robot_nano/
│   └── robot_nano.ino     # Sketch C++ para o Arduino Nano (Controle físico)
├── humanoid_robot.py      # Controlador de IA em Python para o Pydroid 3
├── test_humanoid.py       # Suíte de testes unitários da lógica do robô
├── .gitignore             # Ignora cache, pyc e banco de dados q_table.json
└── README.md              # Este manual explicativo do projeto
```

---

## ⚙️ Configuração e Instalação

### 1. Preparação no Arduino Nano
1. Abra o arquivo `robot_nano/robot_nano.ino` na IDE do Arduino no computador.
2. Selecione a placa **Arduino Nano** e o processador **ATmega328P** (utilize o Bootloader Antigo - *Old Bootloader* - se necessário).
3. Conecte o Arduino e faça o upload do código.

### 2. Configuração no Tablet Android (Pydroid 3)
1. Instale o aplicativo **Pydroid 3** diretamente pela Google Play Store.
2. Abra o Pydroid 3, vá no menu lateral em **Pip** e instale as seguintes dependências:
   - `opencv-python` (para a visão computacional)
   - `pyserial` (para comunicação via cabo OTG)
   - `numpy`
3. Salve o arquivo `humanoid_robot.py` no armazenamento interno do seu tablet.
4. Obtenha uma chave de API gratuita do Gemini no site do Google AI Studio e defina-a como variável de ambiente no seu Android ou passe-a diretamente no código.

---

## 📡 Protocolo de Comunicação Serial

A comunicação opera em `9600 bps` utilizando quebras de linha (`\n`) para delimitar mensagens.

### Comandos Tablet Android -> Arduino Nano:
- `M:OLHAR:angulo` -> Altera o ângulo do servo do olhar (Ex: `M:OLHAR:90`)
- `M:DESVIO:angulo` -> Altera o ângulo do servo de desvio (Ex: `M:DESVIO:120`)
- `M:PEGA:angulo` -> Altera o ângulo do servo da garra de manipulação (Ex: `M:PEGA:150`)
- `M:PERNA:angulo` -> Altera o ângulo do servo de locomoção (Ex: `M:PERNA:60`)
- `PING` -> Solicitação de presença. Retorna `PONG` para testar integridade do cabo.

### Telemetria Arduino Nano -> Tablet Android:
- `DIST:valor_cm` -> Envia continuamente a leitura de distância do sensor (Ex: `DIST:28.4`)
- `SYS:Iniciado` -> Log de reinicialização do Arduino Nano.
- `ACK:MOTOR:angulo` -> Confirmação de que o comando de ângulo foi recebido e aplicado.

---

## 🧠 Lógica do Aprendizado por Reforço (RL)

O robô aprende utilizando uma **Tabela Q** baseada em três estados discretizados de distância:
- **`PERTO`**: Obstáculo muito próximo (< 15 cm). O robô deve priorizar desviar ou parar.
- **`MEDIO`**: Obstáculo moderado (entre 15 cm e 40 cm). O robô deve iniciar manobra de desvio ou buscar garras de captura.
- **`LONGE`**: Caminho livre (> 40 cm). O robô deve priorizar avançar livremente.

As ações tomadas atualizam seus valores Q na tabela usando a equação de Bellman. A cada iteração, o progresso é persistido no arquivo local `q_table.json`, permitindo ao robô acumular e guardar seu conhecimento de interações passadas mesmo após ser desligado.
