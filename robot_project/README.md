# Projeto Robô Humanoide Autônomo Geral

Este projeto é um sistema completo para um **Robô Humanoide Autônomo Geral**, desenvolvido para rodar diretamente via **Pydroid 3** em um Tablet Android (conectado via USB OTG) ou PC, controlando um **Arduino Nano** com servomotores e sensores.

---

## 🚀 Arquitetura e Recursos

1. **Memória Persistente & Aprendizado por Reforço (RL - Q-Learning)**:
   - Aprenzenagem autônoma contínua ao interagir com o ambiente.
   - Salva e carrega automaticamente o aprendizado na memória persistente `q_table.json`.

2. **Visão Computacional (OpenCV)**:
   - Rastreamento de objetos e alvos no ambiente.
   - Detecção para alinhamento de olhar e movimentos de pega.

3. **Inteligência Interativa e Voz (API Google Gemini)**:
   - Integração com a API do Gemini para raciocínio, diálogo interativo e interpretação contextual do estado do robô.

4. **Controle de Hardware via Arduino Nano**:
   - Controle de servomotores para cabeça (olhar / pan-tilt) e braços/garras (pega).
   - Sensor ultrassônico HC-SR04 para desvio autônomo de obstáculos.
   - Comunicação serial via cabo USB OTG com modo de simulação automático (caso esteja rodando sem o Arduino conectado).

---

## 🛠️ Esquema de Ligação do Arduino Nano

| Componente / Função | Pino no Arduino Nano |
|---|---|
| Sensor Ultrassônico Trig | Pino D12 |
| Sensor Ultrassônico Echo | Pino D11 |
| Servo Cabeça (Pan - Girar Olhar) | Pino D3 (PWM) |
| Servo Cabeça (Tilt - Inclinar Olhar) | Pino D5 (PWM) |
| Servo Braço Esquerdo | Pino D6 (PWM) |
| Servo Garra Esquerda | Pino D9 (PWM) |
| Servo Braço Direito | Pino D10 (PWM) |
| Servo Garra Direita | Pino D13 |

---

## 📱 Instalação e Execução no Pydroid 3 (Tablet Android)

1. **Instalar Pacientes / Bibliotecas no Pydroid 3**:
   No menu Pip do Pydroid 3, instale:
   ```bash
   pip install pyserial opencv-python google-generativeai numpy
   ```

2. **Configuração da Chave da API Gemini (Opcional para voz/diálogo)**:
   Configure a variável de ambiente ou informe no código:
   ```bash
   export GEMINI_API_KEY="SUA_CHAVE_API_AQUI"
   ```

3. **Carregar o código no Arduino Nano**:
   Abra a Arduino IDE no PC ou aplicativo equivalente no Tablet e grave o sketch localizado em `robot_project/robot_nano/robot_nano.ino`.

4. **Executar o Controlador**:
   Conecte o Arduino Nano na porta USB OTG do Tablet e execute no Pydroid 3:
   ```bash
   python3 humanoid_robot.py
   ```

---

## 🧪 Execução de Testes Unitários

Para testar todos os componentes (mesmo sem hardware físico conectado):

```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```
