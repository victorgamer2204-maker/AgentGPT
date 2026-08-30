# Robô Humanoide Autônomo (Pydroid 3 & Arduino Nano)

Este projeto implementa o software e firmware para um **Robô Humanoide Autônomo Geral** controlado por um tablet Android executando Pydroid 3, integrado a um **Arduino Nano** e servomotores.

---

## 📐 Arquitetura do Sistema

1. **Hardware / Microcontrolador (Arduino Nano)**
   - **Servomotores (6 Servos SG90 / MG996R):**
     - `Pin 3`: Cabeça (Pan / Horizontal)
     - `Pin 5`: Cabeça (Tilt / Vertical)
     - `Pin 6`: Braço Esquerdo
     - `Pin 9`: Braço Direito
     - `Pin 10`: Garra / Manipulador (Pegar)
     - `Pin 11`: Locomoção / Rotação
   - **Sensor Ultrassônico (HC-SR04):**
     - `Trig`: Pin 2
     - `Echo`: Pin 4
   - **Comunicação Serial:** USB OTG (Baudrate `115200`).

2. **Cérebro / Controlador (Pydroid 3 no Tablet Android)**
   - **Aprendizado por Reforço (Q-Learning):** Memória persistente gravada no arquivo `q_table.json`. O robô aprende a desviar de obstáculos e alcançar alvos com o tempo.
   - **Visão Computacional (OpenCV):** Processamento das câmeras do tablet/USB para orientar o robô ("olhar", "rastrear" e "pegar").
   - **Inteligência Vocal & Conversação (Google Gemini API):** Interação por voz utilizando a chave de API do Gemini.
   - **Interface Manual:** O tablet serve como a "cara" do robô e tela de configuração.

---

## 🚀 Como Configurar e Executar

### 1. Gravar o Firmware no Arduino Nano
1. Abra a Arduino IDE no PC antigo.
2. Abra o projeto `robot_project/robot_nano/robot_nano.ino`.
3. Selecione a placa **Arduino Nano** e grave o código.

### 2. Configurar o Pydroid 3 no Tablet Android
1. Conecte o Arduino Nano ao Tablet Android usando um adaptador **USB OTG**.
2. Abra o **Pydroid 3** no tablet.
3. Instale as dependências executando no terminal do Pydroid 3:
   ```bash
   pip install pyserial opencv-python numpy
   ```
4. Configure a chave da API do Google Gemini (opcional, para voz real):
   ```bash
   export GEMINI_API_KEY="sua_chave_aqui"
   ```

### 3. Executar o Controlador
Rode o script principal:
```bash
python humanoid_robot.py
```

---

## 🧪 Testes Unitários

Para rodar a suíte de testes unitários a partir do diretório raiz:
```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```

---

## 📡 Protocolo Serial (Formato das Mensagens)

- **Comando de Servo:** `MOVE:<servo_id>,<angulo>` (ex: `MOVE:0,90`)
- **Ação Predefinida:** `ACTION:<acao>` (ex: `ACTION:grab`, `ACTION:forward`, `ACTION:look_left`, `ACTION:stop`)
- **Telemetria enviada pelo Arduino:** `DIST:<distancia_cm>` (ex: `DIST:25`)
