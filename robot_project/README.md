# Robô Humanoide Autônomo com Aprendizado por Reforço, Visão Computacional e Gemini AI

Este projeto implementa o código e arquitetura completos para um **Robô Humanoide Autônomo** interativo, capaz de aprender continuamente com o tempo através de Aprendizado por Reforço (Q-Learning) com memória persistente, visão computacional (OpenCV) e inteligência conversacional/voz utilizando a API do Google Gemini.

O robô utiliza como cérebro de processamento superior um **Tablet Android** executando o **Pydroid 3** (ou PC antigo), conectado via cabo **USB OTG** a um **Arduino Nano** que controla a parte física (servomotores do kit iniciante e sensor ultrassônico HC-SR04).

---

## 🤖 Arquitetura do Sistema

```
+---------------------------------------------------------------+
|                       TABLET ANDROID                          |
|                  (Pydroid 3) / PC Antigo                      |
|                                                               |
|  +---------------------------------------------------------+  |
|  |                 humanoid_robot.py                       |  |
|  |                                                         |  |
|  |  [GeminiBrain]           -> Voz, Diálogo e Raciocínio   |  |
|  |  [VisionSystem]          -> Processamento Câmera OpenCV |  |
|  |  [RLAgent]               -> Q-Learning + q_table.json   |  |
|  |  [HumanoidRobotController]                              |  |
|  |  [SerialBridge]          -> Comunicação OTG Serial      |  |
|  +---------------------------------------------------------+  |
+------------------------------+--------------------------------+
                               | USB OTG (Serial 115200 baud)
                               v
+---------------------------------------------------------------+
|                        ARDUINO NANO                           |
|                    (robot_nano.ino)                           |
|                                                               |
|  - Servo Head Pan (D3)   -> Olhar Esquerda / Direita          |
|  - Servo Head Tilt (D5)  -> Olhar Cima / Baixo                |
|  - Servo Garra (D6)      -> Pega de Objetos (Abrir/Fechar)   |
|  - Servo Braço Esquerdo (D9)                                  |
|  - Servo Braço Direito (D10)                                  |
|  - Sensor Ultrassônico HC-SR04 (Trig D7 / Echo D8) -> Desvio   |
+---------------------------------------------------------------+
```

---

## 🛠️ Hardware Necessário

1. **Arduino Nano**
2. **Servomotores SG90 / MG90S** (Kit iniciante):
   - 2x Servos para o Pan/Tilt da Cabeça (Olhar)
   - 1x Servo para a Garra (Pega)
   - 2x Servos para os Braços/Movimentação
3. **Sensor Ultrassônico HC-SR04** (Detecção e desvio de obstáculos)
4. **Tablet Android com Pydroid 3** (Tela como "cara" do robô, câmeras integradas, microfone e alto-falante)
5. **Cabo Adaptador USB OTG** (Para conectar o Arduino Nano ao Tablet)
6. **Fonte de Alimentação Externa** (Ex: 5V 2A-3A para os servomotores, compartilhando o GND com o Arduino)

---

## 📌 Conexões de Pinos no Arduino Nano

- **Servomotores:**
  - **Pan da Cabeça (Olhar E/D):** Pino `D3`
  - **Tilt da Cabeça (Olhar C/B):** Pino `D5`
  - **Garra / Pega:** Pino `D6`
  - **Braço Esquerdo:** Pino `D9`
  - **Braço Direito:** Pino `D10`
- **Sensor Ultrassônico HC-SR04:**
  - **TRIG:** Pino `D7`
  - **ECHO:** Pino `D8`
  - **VCC:** 5V | **GND:** GND

---

## 💬 Comandos Seriais (Protocolo USB OTG)

A comunicação via porta Serial (Baudrate `115200`) aceita os comandos:

- `LOOK:<pan_angle>,<tilt_angle>` -> Ajusta o olhar da cabeça (ex: `LOOK:90,90` ou `LOOK:135,45`).
- `GRAB:<angle>` -> Abre ou fecha a garra (ex: `GRAB:0` para abrir, `GRAB:90` para fechar/pegar).
- `ARMS:<left_angle>,<right_angle>` -> Move os braços.
- `MOVE:<FORWARD|BACKWARD|LEFT|RIGHT|STOP>` -> Executa movimentações predefinidas.
- `PING` -> Solicita a distância em centímetros medida pelo sensor ultrassônico.

---

## 🚀 Como Executar

### 1. No Arduino Nano
1. Abra a IDE do Arduino no PC.
2. Abra o arquivo `robot_nano/robot_nano.ino`.
3. Selecione a placa **Arduino Nano** e a porta correspondente.
4. Faça o Upload do firmware.

### 2. No Tablet Android (Pydroid 3)
1. Conecte o Arduino Nano à porta USB do Tablet usando o **Adaptador USB OTG**.
2. Abra o aplicativo **Pydroid 3**.
3. Instale as bibliotecas necessárias no Pydroid (Terminal / Pip):
   ```bash
   pip install numpy opencv-python-headless pyserial google-generativeai
   ```
4. Exporte sua chave de API do Gemini (opcional para IA conversacional online):
   ```bash
   export GEMINI_API_KEY="sua_chave_api_aqui"
   ```
5. Execute o script principal:
   ```bash
   python humanoid_robot.py
   ```

---

## 🧠 Aprendizado por Reforço & Memória Persistente

O robô aprende continuamente a interagir com o ambiente através do algoritmo **Q-Learning**. A tabela de conhecimentos acumulados é salva automaticamente no arquivo `q_table.json`. Toda vez que o robô é reiniciado, ele recarrega esse arquivo e continua aprendendo de onde parou.

---

## 🧪 Executando os Testes Automatizados

No PC ou no Pydroid 3, execute a suíte de testes unitários a partir da raiz do projeto:

```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```
