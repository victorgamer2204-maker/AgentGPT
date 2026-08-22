# Projeto Robô Humanoide Autônomo com Aprendizado por Reforço e Visão

Este projeto implementa o software de controle para um **Robô Humanoide Autônomo Geral** executado diretamente em um tablet Android via **Pydroid 3**, integrado a um **Arduino Nano** para controle de servo motores e sensores.

---

## 📐 Arquitetura do Sistema

1. **Cérebro / Controlador (Pydroid 3 no Tablet Android)**
   - **Visão Computacional (OpenCV):** Detecção e rastreamento de alvos / rostos usando as câmeras do tablet.
   - **Aprendizado por Reforço (Q-Learning):** Tomada de decisão autônoma (olhar, pegar, desviar, locomover) com persistência em `q_table.json`.
   - **Inteligência Vocal e Cognitiva (Google Gemini API):** Respostas em linguagem natural e capacidade interativa.
   - **Interface USB-OTG Serial:** Envio de comandos simples (`MOVE:<acao>`, `SERVO:<pin>:<angulo>`) e recepção de dados de telemetria (`DIST:<cm>`).

2. **Atuador / Corpo (Arduino Nano + Servo Motores)**
   - **Pinos dos Servos:**
     - `D3`: Servo Pan (Olhar Horizontal)
     - `D5`: Servo Tilt (Olhar Vertical)
     - `D6`: Servo Braço / Elevação (Pega)
     - `D9`: Servo Garra (Abrir/Fechar)
     - `D10`: Servo Motor Esquerdo (Continuous Servo)
     - `D11`: Servo Motor Direito (Continuous Servo)
   - **Sensor Ultrassônico HC-SR04:**
     - `D7`: TRIG
     - `D8`: ECHO

---

## 🛠️ Eschema de Conexão Arduino Nano

| Componente | Pino do Componente | Pino do Arduino Nano |
|------------|--------------------|----------------------|
| Servo Olhar Pan | Sinal (Laranja/Amarelo) | `D3` |
| Servo Olhar Tilt | Sinal (Laranja/Amarelo) | `D5` |
| Servo Braço | Sinal (Laranja/Amarelo) | `D6` |
| Servo Garra | Sinal (Laranja/Amarelo) | `D9` |
| Motor Esquerdo | Sinal (Laranja/Amarelo) | `D10` |
| Motor Direito | Sinal (Laranja/Amarelo) | `D11` |
| Sensor HC-SR04 | Trigger | `D7` |
| Sensor HC-SR04 | Echo | `D8` |
| Alimentação VCC | VCC / Servos | Fonte Externa 5V (GND comum) |

---

## 🚀 Como Executar

### 1. Arduino Nano
Carregue o código `robot_nano/robot_nano.ino` no seu Arduino Nano usando a Arduino IDE em um PC ou o aplicativo ArduinoDroid.

### 2. Configuração no Pydroid 3 (Android)
No tablet Android (conectado ao Arduino Nano via cabo USB-OTG):
1. Instale o **Pydroid 3** da Play Store / APK.
2. No Pydroid 3, abra o Terminal ou a aba de pacotes e instale os pacotes necessários:
   ```bash
   pip install numpy opencv-python pyserial google-generativeai
   ```
3. Opcional: Para ativar a API Gemini de voz, defina a variável de ambiente:
   ```bash
   export GEMINI_API_KEY="SUA_CHAVE_API_GEMINI"
   ```
4. Execute o controlador principal:
   ```bash
   python humanoid_robot.py
   ```

---

## 🧪 Executando os Testes Unitários

Para validar os componentes sem necessidade de hardware físico conectado:
```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```
