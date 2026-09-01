# Projeto Robô Humanoide Autônomo Geral

Este projeto é um sistema autônomo completo para robôs humanoides de baixo custo construídos com Arduino Nano, servomotores de kit iniciante, sensor ultrassônico HC-SR04 e um dispositivo Android (Tablet ou Celular com câmera) rodando **Pydroid 3**.

---

## 🏗️ Arquitetura do Sistema

```
+-------------------------------------------------------------+
|              Tablet Android (Pydroid 3)                     |
|                                                             |
|  +---------------------+        +------------------------+  |
|  |   Visão Computat.   |        |    Google Gemini AI    |  |
|  |   (OpenCV Câmeras)  |        |    (Voz e Raciocínio)  |  |
|  +----------+----------+        +-----------+------------+  |
|             |                               |               |
|             v                               v               |
|  +-------------------------------------------------------+  |
|  |             Agente Q-Learning (RL)                   |  |
|  |          (Memória Persistente em JSON)                 |  |
|  +--------------------------+----------------------------+  |
+-----------------------------|-------------------------------+
                              | Comunicação USB OTG (Serial)
                              v
+-------------------------------------------------------------+
|                     Arduino Nano                            |
|                                                             |
|  +----------------------+      +-------------------------+  |
|  | Servomotores (Pinos  |      | Sensor Ultrassônico     |  |
|  | 3, 5, 6, 9, 10, 11)  |      | HC-SR04 (Trig: 7, Echo: 8)|
|  +----------------------+      +-------------------------+  |
+-------------------------------------------------------------+
```

---

## 🔌 Conexões de Hardware

### 1. Servomotores no Arduino Nano
- **Servomotor 1 (Cabeça Pan / Horizontal):** Pino Digital `D3`
- **Servomotor 2 (Cabeça Tilt / Vertical):** Pino Digital `D5`
- **Servomotor 3 (Braço Esquerdo):** Pino Digital `D6`
- **Servomotor 4 (Braço Direito):** Pino Digital `D9`
- **Servomotor 5 (Garra / Mão):** Pino Digital `D10`
- **Servomotor 6 (Base / Pernas):** Pino Digital `D11`
- **Alimentação:** Conectar todos os `VCC` (fios vermelhos) e `GND` (fios pretos/marrons) dos servos a uma fonte externa de **5V (2A a 3A min)**. **Atenção:** Conecte o GND da fonte externa ao GND do Arduino Nano!

### 2. Sensor Ultrassônico HC-SR04
- **VCC:** 5V do Arduino
- **GND:** GND do Arduino
- **Trig:** Pino Digital `D7`
- **Echo:** Pino Digital `D8`

### 3. Conexão Tablet / Android -> Arduino
- Utilize um cabo **USB OTG** conectado à porta microUSB / USB-C do Tablet e conectado via cabo USB Mini-B ao Arduino Nano.

---

## 💻 Instalação e Execução no Pydroid 3

### 1. Instalar Dependências no Pydroid 3
No Pydroid 3 (ou terminal Python), instale os pacotes requeridos:
```bash
pip install numpy opencv-python pyserial
```

### 2. Configurar a Chave da API Gemini
Defina a sua variável de ambiente no Android ou no script:
```bash
export GEMINI_API_KEY="Sua_Chave_API_Aqui"
```

### 3. Gravar o Sketch no Arduino Nano
Compile e grave o código contido em `robot_nano/robot_nano.ino` no seu Arduino Nano via IDE do Arduino ou aplicativo ArduinoDroid.

### 4. Executar o Controlador Principal
No Pydroid 3, abra e execute o arquivo `humanoid_robot.py`:
```bash
python humanoid_robot.py
```

---

## 🧪 Execução dos Testes Unitários

Para garantir que todos os módulos (Q-learning, Visão, Comunicação e Gemini) estejam funcionando corretamente, execute a suíte de testes:

```bash
PYTHONPATH=. python3 -m unittest test_humanoid.py
```

---

## 🧠 Recursos e Aprendizado por Reforço

- **Aprendizado por Reforço (Q-Learning):** O robô aprende continuamente a tomar as melhores ações (olhar, desviar de obstáculos, focar em alvos e pegar objetos) com base nas leituras dos sensores e câmeras.
- **Memória Persistente:** O arquivo `q_table.json` armazena os valores Q aprendidos. Mesmo desligando o robô, o conhecimento acumulado é preservado para as próximas execuções.
