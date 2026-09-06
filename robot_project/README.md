# Robô Humanoide Autônomo Geral

Este projeto é um sistema completo de controle e inteligência para um **Robô Humanoide Autônomo**, projetado para rodar em um tablet Android através do **Pydroid 3** conectado via **USB OTG** a um **Arduino Nano**.

## 🏗️ Arquitetura do Sistema

```
+-----------------------------------------------------------------------+
|                       TABLET ANDROID (Pydroid 3)                      |
|                                                                       |
|  [Visão OpenCV]  <--->  [Agente Q-Learning]  <--->  [API Gemini Voz]  |
|   (2x Câmeras)         (Memória q_table.json)        (Interação)      |
|                                 |                                     |
|                        [HumanoidRobot Core]                           |
+-----------------------------------------------------------------------+
                                  |
                           USB OTG (Serial)
                                  v
+-----------------------------------------------------------------------+
|                             ARDUINO NANO                              |
|                                                                       |
|   [Servo 0: Olhar Pan]   [Servo 1: Olhar Tilt]  [Servo 2: Pega D]    |
|   [Servo 3: Braço E]     [Servo 4: Base/Pernas] [HC-SR04 Ultrassom]  |
+-----------------------------------------------------------------------+
```

---

## 🔌 Esquema de Ligação de Hardware

### 1. Arduino Nano -> Tablet
- **Conexão:** Cabo USB Mini-B conectado ao adapter **USB OTG** plugado no Tablet Android.

### 2. Servomotores (Kit Iniciante / SG90 / MG995)
> **Aviso de Alimentação:** Os servomotores devem ser alimentados por uma fonte externa de 5V/6V (4x pilhas AA ou fonte DC) com o **GND unificado** ao GND do Arduino Nano.

- **Servo 0 (Cabeça Pan / Olhar Horiz.):** Pino D5 (PWM)
- **Servo 1 (Cabeça Tilt / Olhar Vert.):** Pino D6 (PWM)
- **Servo 2 (Braço Direito / Pega):** Pino D9 (PWM)
- **Servo 3 (Braço Esquerdo):** Pino D10 (PWM)
- **Servo 4 (Base / Locomoção):** Pino D11 (PWM)

### 3. Sensor Ultrassônico HC-SR04
- **VCC:** 5V do Arduino
- **GND:** GND do Arduino
- **TRIG:** Pino D2
- **ECHO:** Pino D3

---

## 🧠 Recursos e Capacidades

1. **Visão Computacional (OpenCV):** Rastreamento e detecção visual para posicionamento de olhar (seguimento) e preparação para pega.
2. **Aprendizado por Reforço (Q-Learning):**
   - Agente autônomo com tomada de decisão (`FORWARD`, `TURN_LEFT`, `TURN_RIGHT`, `GRAB`, `LOOK_AROUND`, `STOP`).
   - Recompensas baseadas em desvio de obstáculos e sucesso na ação de pega.
3. **Memória Persistente:** Tabela Q-Learning é salva e recarregada automaticamente em `q_table.json`.
4. **Voz e Raciocínio (Google Gemini API):**
   - Comunicação interativa por voz/texto.
   - Processamento offline/local caso a API Key não esteja presente.

---

## 🚀 Como Configurar no Pydroid 3 (Android)

### 1. Gravar o Sketch no Arduino Nano
1. Abra a Arduino IDE no computador (ou app ArduinoDroid no Android).
2. Abra o arquivo `robot_nano/robot_nano.ino`.
3. Selecione a placa **Arduino Nano** e a porta correspondente.
4. Faça o upload do código para o Arduino Nano.

### 2. Configurar o Pydroid 3 no Tablet
1. Abra o **Pydroid 3** no tablet Android.
2. No menu **Pip**, instale as dependências executando:
   ```bash
   pip install numpy pyserial opencv-python google-generativeai
   ```
3. Copie a pasta `robot_project` para a memória interna do tablet.
4. Defina a sua API Key do Google Gemini (Opcional):
   ```bash
   export GEMINI_API_KEY="SuaChaveAPIAqui"
   ```
5. Conecte o Arduino Nano ao Tablet via adaptador USB OTG.

### 3. Executar o Robô
No terminal do Pydroid 3 ou na IDE do Pydroid, execute:
```bash
python3 humanoid_robot.py
```

---

## 🧪 Executando os Testes Unitários

Para garantir que todos os subsistemas (Q-Learning, simulação serial, visão e agente conversacional) estão funcionando corretamente, execute:

```bash
PYTHONPATH=. python3 test_humanoid.py
```
