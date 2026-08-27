# Robô Humanoide Autônomo com Aprendizado por Reforço e Voz

Este projeto implementa o software completo para um robô humanoide autônomo construído com **Arduino Nano**, servomotores de um kit iniciante, **Tablet Android (executando Pydroid 3)** como a "cara"/cérebro do robô e integração com a **API do Google Gemini** para inteligência conversacional e respostas por voz.

---

## 🛠️ Componentes do Sistema

1. **Hardware / Atuadores e Sensores:**
   - **Arduino Nano** (conectado via USB OTG ao tablet).
   - **Servomotores SG90 / MG995**:
     - Servo Pan (Pino D3): Olhar/Cabeça horizontal.
     - Servo Tilt (Pino D5): Olhar/Cabeça vertical.
     - Servo Arm (Pino D6): Garra/Braço para pegar objetos.
     - Servo Walk (Pino D9): Locomoção / Desvio de rota.
   - **Sensor Ultrassônico HC-SR04**:
     - Trig (Pino D11)
     - Echo (Pino D12)

2. **Software & Inteligência (Tablet / Pydroid 3):**
   - **Aprendizado por Reforço (Q-Learning)**: O robô toma decisões em tempo real com base no estado atual e salva suas descobertas no arquivo `q_table.json` para **memória persistente** (aprende continuamente com o tempo).
   - **Visão Computacional (OpenCV)**: Suporte a câmeras (câmera do tablet ou externa via USB) para rastrear e detectar alvos.
   - **Comunicação Serial**: Envio de comandos ASCII leves via cabo OTG USB (`/dev/ttyUSB0` ou `/dev/ttyACM0`) com baud rate de **115200 bps**. Inclui modo de simulação automático na ausência de hardware físico conectado.
   - **Inteligência e Voz (Google Gemini API)**: Respostas conversacionais inteligentes usando a API oficial.

---

## 📐 Conexões de Pinos no Arduino Nano

| Componente | Pino do Arduino Nano | Descrição |
|------------|---------------------|-----------|
| Servo Pan | Pino D3 | Olhar / Movimento Horizontal |
| Servo Tilt | Pino D5 | Olhar / Movimento Vertical |
| Servo Arm | Pino D6 | Braço / Pega |
| Servo Walk | Pino D9 | Locomoção / Desvio |
| HC-SR04 Trig | Pino D11 | Emissor Ultrassônico |
| HC-SR04 Echo | Pino D12 | Receptor Ultrassônico |
| VCC | 5V | Alimentação dos sensores |
| GND | GND | Terra comum |

> ⚠️ **Nota:** Recomenda-se uma fonte externa de 5V (ou suporte de bateria 18650) para alimentar os servomotores, conectando o GND da fonte ao GND do Arduino.

---

## 🚀 Como Instalar e Rodar no Pydroid 3 (Android Tablet)

1. **Upload do Código no Arduino Nano:**
   - Abra o arquivo `robot_nano/robot_nano.ino` na Arduino IDE no computador (ou app ArduinoDroid no Android) e grave no Arduino Nano.

2. **Instalação das Dependências no Pydroid 3:**
   No terminal ou PIP do Pydroid 3, execute:
   ```bash
   pip install numpy opencv-python pyserial
   ```

3. **Configuração da API do Gemini (Opcional):**
   Exporte sua chave da API do Gemini no terminal antes de rodar ou configure no script:
   ```bash
   export GEMINI_API_KEY="SuaChaveAqui"
   ```

4. **Execução do Robô:**
   No Pydroid 3, execute o arquivo principal:
   ```bash
   python humanoid_robot.py
   ```

---

## 🧪 Rodando os Testes Unitários

Para rodar os testes unitários do controlador, execute o comando abaixo no terminal:

```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```

---

## 🧠 Como Funciona o Aprendizado por Reforço (Q-Learning)

- **Estados ($S$):** Combinação da distância dos obstáculos lida pelo HC-SR04 (`CLEAR`, `OBSTACLE_MEDIUM`, `OBSTACLE_CLOSE`) e visão do alvo (`TARGET_VISIBLE`, `NO_TARGET`).
- **Ações ($A$):** `MOVE_FORWARD`, `MOVE_BACKWARD`, `TURN_LEFT`, `TURN_RIGHT`, `GRAB`, `LOOK_AROUND`.
- **Recompensas ($R$):**
  - **-10.0**: Ao chegar muito perto de obstáculos.
  - **+20.0**: Ao efetuar a ação de pegar (`GRAB`) com um alvo visível na câmera.
  - **+2.0**: Ao explorar áreas livres.
- **Memória Persistente:** O arquivo `q_table.json` armazena a matriz Q. Mesmo após desligar o tablet ou encerrar o script, o robô continuará de onde parou e aprenderá cada vez mais com a experiência acumulada.
