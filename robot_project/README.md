# Robô Humanoide Autônomo Interativo

Este projeto implementa o sistema de controle para um **Robô Humanoide Autônomo** utilizando um **Tablet Android (Pydroid 3)** conectado a um **Arduino Nano** via cabo USB OTG, com integração da **API Google Gemini**, **Visão Computacional (OpenCV)** e **Aprendizado por Reforço (Q-Learning com Memória Persistente JSON)**.

---

## 📐 Hardware Utilizado

1. **Placa Principal de Microcontrole**: Arduino Nano (ATmega328P)
2. **Processamento Central & Interface**: Tablet Android rodando Pydroid 3 (atuando como a face interativa e tela de configuração do robô)
3. **Conectividade**: Cabo USB OTG (comunicação Serial USB @ 115200 baud rate)
4. **Sensores**:
   - Sensor de Distância Ultrassônico HC-SR04
   - Câmeras do Tablet (Visão Computacional para rastreamento de objetos)
5. **Atuadores (Servomotores do Kit Iniciante)**:
   - Servos do Olhar / Cabeça (Pan & Tilt)
   - Servos dos Braços / Garras (Pega)
   - Servos de Locomoção / Rodas contínuas (Movimentação e Desvio)

---

## 🔌 Pinagem do Arduino Nano

| Componente | Pino Arduino Nano | Função |
| :--- | :--- | :--- |
| **HC-SR04 Trig** | Pino D2 | Gatilho Ultrassônico |
| **HC-SR04 Echo** | Pino D3 | Leitura do Eco Ultrassônico |
| **Servo Pan Cabeça** | Pino D4 | Movimento horizontal do olhar |
| **Servo Tilt Cabeça**| Pino D5 | Movimento vertical do olhar |
| **Servo Braço Esquerdo** | Pino D6 | Controle do braço/garra esquerda |
| **Servo Braço Direito** | Pino D7 | Controle do braço/garra direita |
| **Motor Esquerdo** | Pino D8 | Locomoção esquerda |
| **Motor Direito** | Pino D9 | Locomoção direita |

---

## 🧠 Arquitetura de Software

```
+-------------------------------------------------------------+
|                     TABLET ANDROID (Pydroid 3)             |
|                                                             |
|  +-------------------+              +--------------------+  |
|  | Google Gemini API |              | Visão Computacional|  |
|  |  (Voz e Razão)    |              |   (OpenCV Frame)   |  |
|  +---------+---------+              +---------+----------+  |
|            |                                  |             |
|            +----------------+-----------------+             |
|                             |                               |
|                     +-------v-------+                       |
|                     | HumanoidRobot |                       |
|                     +-------+-------+                       |
|                             |                               |
|                 +-----------v-----------+                   |
|                 | Q-Learning RL Agent   |                   |
|                 | (Memória Persistente) |                   |
|                 +-----------+-----------+                   |
|                             |                               |
+-----------------------------|-------------------------------+
                              | Serial USB OTG (JSON / Cmds)
                              v
+-------------------------------------------------------------+
|                       ARDUINO NANO                          |
|  - Controle de Servos (Cabeça, Braços, Locomoção)          |
|  - Leitura Contínua do Sensor Ultrassônico HC-SR04          |
+-------------------------------------------------------------+
```

---

## 🚀 Como Executar

### 1. Gravar o Firmware no Arduino Nano
1. Abra a Arduino IDE no PC ou no Android (ex: ArduinoDroid).
2. Abra o arquivo `robot_project/robot_nano/robot_nano.ino`.
3. Selecione a placa **Arduino Nano** e a porta correspondente.
4. Faça o upload do código.

### 2. Configurar o Pydroid 3 no Tablet
1. Conecte o Arduino Nano à porta USB do Tablet usando um adaptador USB OTG.
2. No Pydroid 3, instale as dependências executando no terminal ou via Pip:
```bash
pip install numpy
```
3. Opcionalmente defina sua chave da API do Google Gemini:
```bash
export GEMINI_API_KEY="Sua_Chave_API_Aqui"
```
4. Execute o robô:
```bash
python3 robot_project/humanoid_robot.py
```

---

## 🧪 Como Executar os Testes Unitários

Para validar o funcionamento de todos os módulos (Q-Learning, Comunicação Serial, Visão, Gemini e Robô):

```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```

---

## 📂 Arquivos Gerados de Memória Persistente

O robô aprende dinamicamente com as interações do ambiente. As tabelas de aprendizado por reforço são armazenadas nos arquivos:
- `q_table.json`: Tabela Q contendo os pesos aprendidos para cada par (Estado, Ação).
- `memory.json`: Histórico das últimas 100 interações e recompensas acumuladas.
