# Robô Humanoide Autônomo Generalista (Pydroid 3 + Arduino Nano + Gemini)

Este repositório contém o código de controle autônomo e de hardware para a construção de um **Robô Humanoide Autônomo** utilizando um **Tablet Android** (como a face e cérebro com Pydroid 3) conectado via **USB Serial OTG** a um **Arduino Nano** (atuadores e sensores).

---

## 🛠️ Arquitetura do Sistema

```
+-------------------------------------------------------------+
|               TABLET ANDROID (Cérebro & Tela)              |
|                                                             |
|  - Visão Computacional (Câmeras do Tablet via OpenCV)      |
|  - Aprendizado por Reforço (Q-Learning + q_table.json)      |
|  - Voz & Raciocínio (Google Gemini API)                     |
|  - Interface Humano-Máquina (Console Interativo / Pydroid 3)|
+------------------------------+------------------------------+
                               |
                               | Cabo USB OTG (Serial @ 115200)
                               v
+-------------------------------------------------------------+
|                ARDUINO NANO (Corpo & Sensores)              |
|                                                             |
|  - Servomotores (Olhar Pan/Tilt, Braços/Garra, Rodas)       |
|  - Sensor Ultrassônico HC-SR04 (Desvio de obstáculos)       |
+-------------------------------------------------------------+
```

---

## 🔌 Esquema de Ligação do Hardware (Arduino Nano)

| Componente | Função | Pino Arduino Nano |
|---|---|---|
| Servo 0 | Cabeça - Pan (Olhar Horiz.) | `D3` |
| Servo 1 | Cabeça - Tilt (Olhar Vert.) | `D5` |
| Servo 2 | Braço / Garra Esquerda | `D6` |
| Servo 3 | Braço / Garra Direita | `D9` |
| Servo 4 | Motor Roda Esquerda | `D10` |
| Servo 5 | Motor Roda Direita | `D11` |
| HC-SR04 | Trig | `D7` |
| HC-SR04 | Echo | `D8` |

---

## 📡 Protocolo de Comunicação Serial (115200 Baud)

O tablet envia comandos de texto simples terminados por `\n` e o Arduino responde com confirmações (`ACK`) e telemetria contínua.

### Comandos Tablet -> Arduino:
- `LOOK <pan> <tilt>`: Ajusta ângulos da cabeça (0 a 180 graus). Ex: `LOOK 90 90`
- `MOVE <esq> <dir>`: Define movimento dos motores (0 a 180). Ex: `MOVE 120 120` (Avançar), `MOVE 90 90` (Parar)
- `GRIP <esq> <dir>`: Abre ou fecha as garras (0 a 180). Ex: `GRIP 90 90` (Pegar), `GRIP 0 0` (Soltar)
- `DIST`: Solicita medição ultrassônica imediata.
- `PING`: Teste de comunicação (Retorna `PONG`).

### Telemetria Arduino -> Tablet:
- `TELEMETRY DIST <distancia_cm>`: Distância calculada continuamente pelo HC-SR04 (a cada 100ms).

---

## 🚀 Como Executar no Pydroid 3 (Android)

### 1. Gravar o Sketch no Arduino Nano
1. Abra a IDE do Arduino no PC (ou ArduinoDroid no Android).
2. Abra o arquivo `robot_project/robot_nano/robot_nano.ino`.
3. Selecione a placa **Arduino Nano** e a porta correspondente.
4. Faça o upload do código.

### 2. Configurar o Pydroid 3 no Tablet
1. Instale as bibliotecas necessárias no menu PIP do Pydroid 3 (ou terminal):
   ```bash
   pip install numpy pyserial opencv-python google-generativeai
   ```
2. Defina a sua API Key do Gemini (opcional, para voz/raciocínio avançado):
   ```bash
   export GEMINI_API_KEY="SUA_CHAVE_API_AQUI"
   ```
3. Conecte o Arduino Nano ao Tablet usando o **Cabo USB OTG**.

### 3. Iniciar o Robô
No Pydroid 3, abra e execute o arquivo `humanoid_robot.py`:
```bash
python3 humanoid_robot.py
```

---

## 🧠 Aprendizado por Reforço & Memória Persistente

O robô aprende a tomar decisões autônomas usando **Q-Learning**:
- **Estados (`State`)**: Discretizados com base na distância ultrassônica (`MUITO_PERTO`, `PERTO`, `MEDIO`, `LONGE`) e detecção visual (`COM_ALVO`, `SEM_ALVO`).
- **Ações (`Actions`)**: `FORWARD`, `BACKWARD`, `TURN_LEFT`, `TURN_RIGHT`, `GRAB`, `RELEASE`, `LOOK_AROUND`, `STOP`.
- **Persistência**: Todo o aprendizado acumulado é salvo automaticamente no arquivo `q_table.json`. Ao reiniciar o robô, o conhecimento anterior é restaurado.

---

## 🧪 Executando os Testes Unitários

Para validar os componentes do código (simulações, tabela Q e integração Gemini):
```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```
