# Projeto Robô Humanoide Autônomo com Pydroid 3 & Arduino Nano

Este projeto implementa o software de controle para um **Robô Humanoide Autônomo** desenvolvido para rodar em um tablet Android via **Pydroid 3**, integrado a um **Arduino Nano** conectado por cabo USB OTG.

---

## 📐 Arquitetura do Sistema

```
+-------------------------------------------------------------+
|                     TABLET ANDROID (Pydroid 3)             |
|                                                             |
|  +---------------------+        +------------------------+  |
|  |   API Google Gemini |        |  Visão Computacional   |  |
|  |  (Voz e Decisão)    |        |  (OpenCV / Câmeras)    |  |
|  +----------+----------+        +-----------+------------+  |
|             |                               |               |
|             v                               v               |
|  +-------------------------------------------------------+  |
|  |           HumanoidRobotController (Python)            |  |
|  |  - Agente RL (Q-Learning com Memória Q-Table JSON)    |  |
|  |  - Rosto Interativo / Display do Tablet               |  |
|  +--------------------------+----------------------------+  |
+-----------------------------|-------------------------------+
                              | USB Serial / OTG
                              v
+-------------------------------------------------------------+
|                        ARDUINO NANO                         |
|  - Controle de Servomotores (Cabeça, Braços, Garra, Pernas) |
|  - Leitura do Sensor Ultrassônico HC-SR04                   |
+-------------------------------------------------------------+
```

---

## 🛠️ Componentes e Materiais

1. **Hardware do Robô**:
   - Arduino Nano (Sem ESP32 necessário).
   - Sensor Ultrassônico HC-SR04.
   - Servomotores de kit iniciante (Cabeça Pan/Tilt, Braços, Garra, Movimento).
   - Adaptador USB OTG para conectar o Arduino ao Tablet Android.
2. **Tablet Android (Rosto e Cérebro do Robô)**:
   - Aplicativo **Pydroid 3** instalado.
   - 2 Câmeras (Frontal/Traseira para visão computacional).
   - Tela para exibir a expressão facial do robô e status de configuração.
3. **Software & APIs**:
   - Python 3 com bibliotecas `numpy` e `opencv-python` (opcional).
   - Chave de API da Google Gemini (`GEMINI_API_KEY`).

---

## 📁 Estrutura dos Arquivos

- `robot_nano/robot_nano.ino`: Código em C++ para gravação na IDE Arduino (Arduino Nano).
- `humanoid_robot.py`: Controlador principal Python (Serial, Q-Learning, Visão, Gemini e Interface).
- `test_humanoid.py`: Testes unitários do controlador e subsistemas do robô.
- `q_table.json`: Arquivo gerado automaticamente com a memória persistente de aprendizado por reforço.

---

## 🚀 Como Configurar e Executar

### 1. Gravar o Firmware no Arduino Nano
1. Abra a IDE Arduino no PC.
2. Abra o arquivo `robot_nano/robot_nano.ino`.
3. Selecione a placa **Arduino Nano** (processador ATmega328P).
4. Conecte o Arduino via USB e faça o upload da gravação.

### 2. Configurar o Pydroid 3 no Tablet Android
1. Abra o **Pydroid 3** no tablet.
2. Instale os pacotes necessários pelo menu *Pygments / Pip*:
   ```bash
   pip install numpy pyserial
   ```
3. (Opcional) Instale o OpenCV caso deseje usar o processamento completo de câmeras:
   ```bash
   pip install opencv-python
   ```
4. Conecte o Arduino Nano à porta Micro-USB/USB-C do tablet utilizando o **Adaptador USB OTG**.

### 3. Configurar a Chave da API Gemini
Defina a variável de ambiente com sua chave do Google Gemini no terminal do Pydroid 3 ou diretamente no script:
```bash
export GEMINI_API_KEY="SuaChaveAPIAqui"
```

### 4. Executar o Robô
No Pydroid 3, execute o arquivo `humanoid_robot.py`:
```bash
python humanoid_robot.py
```

---

## 🤖 Funcionalidades

- **Aprendizado por Reforço (Q-Learning)**: O robô aprende continuamente com o tempo a se desviar de obstáculos e navegar de forma eficiente. O aprendizado é mantido mesmo ao desligar o robô no arquivo `q_table.json`.
- **Interação por Voz (Gemini API)**: Capaz de entender comandos e conversar em português.
- **Capacidade de Pega e Movimento**: Comandos seriais simples (`GRAB:OPEN`, `GRAB:CLOSE`, `MOVE:FORWARD`, `HEAD:90:120`) controlam garra, braços e cabeça.
- **Rosto Interativo**: Exibe expressões faciais (HAPPY, NEUTRAL, ALERT, TALKING) na tela do tablet.
