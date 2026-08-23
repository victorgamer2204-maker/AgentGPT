# Projeto Robô Humanoide Autônomo Geral

Este projeto consiste em um sistema completo para desenvolvimento e controle de um **Robô Humanoide Autônomo** utilizando um **Android Tablet (executando Pydroid 3)** como cérebro/interface visual e um **Arduino Nano** como controlador dos atuadores e sensores de baixo nível.

---

## 🛠️ Arquitetura do Sistema

```
+-------------------------------------------------------------+
|                 TABLET / PYDROID 3 (CÉREBRO)                |
|  - Raciocínio & Fala: Gemini API (Google AI)                |
|  - Aprendizado por Reforço: Q-Learning com Q-Table JSON     |
|  - Visão Computacional: OpenCV (Detecção de Objetos)        |
|  - Menu de Configuração Interativo (Tela / CLI)             |
+------------------------------+------------------------------+
                               |
                               | Cabo USB OTG (Serial 115200)
                               v
+-------------------------------------------------------------+
|                  ARDUINO NANO (CORPO / CORTEZA)             |
|  - Servomotores (Cabeça: Pan/Tilt, Braços, Pernas)          |
|  - Sensor Ultrassônico (HC-SR04)                            |
+-------------------------------------------------------------+
```

---

## 📌 Componentes e Pinagem (Hardware)

### **Arduino Nano:**
* **Servo Cabeça Pan (Olhar Horizontal):** Pino Digital `D3`
* **Servo Cabeça Tilt (Olhar Vertical):** Pino Digital `D5`
* **Servo Braço Esquerdo:** Pino Digital `D6`
* **Servo Braço Direito:** Pino Digital `D9`
* **Servo Perna Esquerda (Movimento):** Pino Digital `D10`
* **Servo Perna Direita (Movimento):** Pino Digital `D11`
* **Sensor Ultrassônico HC-SR04:**
  * `TRIG`: Pino Digital `D7`
  * `ECHO`: Pino Digital `D8`
  * `VCC`: 5V / `GND`: GND

---

## 🚀 Como Executar no Pydroid 3 (Android Tablet)

1. **Instalar o Pydroid 3** na Google Play Store no Tablet.
2. Instalar dependências necessárias via menu **Pip** no Pydroid 3 ou via terminal:
   ```bash
   pip install numpy
   ```
3. Conectar o Arduino Nano ao Tablet via cabo **USB OTG**.
4. Abrir e executar o arquivo `humanoid_robot.py` no Pydroid 3.

---

## 💻 Como Carregar o Firmware no Arduino Nano

1. Abra a **Arduino IDE** no seu PC antigo.
2. Abra o arquivo `robot_project/robot_nano/robot_nano.ino`.
3. Selecione a placa `Arduino Nano` e a porta Serial correspondente.
4. Faça o **Upload** do código.

---

## 🧠 Recursos Principais de Software

1. **Aprendizado por Reforço (Reinforcement Learning):**
   - Implementado via algoritmo Q-Learning com atualização dinâmica de valores Q.
   - **Persistência de Memória:** O robô salva seu conhecimento continuamente no arquivo `q_table.json`, permitindo que ele aprenda com o tempo e nunca esqueça o que aprendeu.

2. **Visão Computacional (OpenCV):**
   - Utiliza a câmera do tablet para processar imagens, identificar alvos e determinar a orientação dos servomotores da cabeça (Olhar/Pan/Tilt).

3. **Integração com Gemini API:**
   - Permite interação por voz e texto com inteligência artificial para responder perguntas e tomar decisões de alto nível. Configurável através da variável de ambiente `GEMINI_API_KEY`.

4. **Modo Mock Integrado:**
   - Permite testar todo o código Python mesmo sem o Arduino estar fisicamente conectado.

---

## 🧪 Executando os Testes Unitários

Para executar os testes do projeto no terminal:

```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```
