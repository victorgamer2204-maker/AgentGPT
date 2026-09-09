# Robô Humanoide Autônomo com Aprendizado por Reforço, Visão e Voz Gemini

Este projeto é um sistema completo para desenvolvimento de um **Robô Humanoide Autônomo Geral** montado a partir de componentes acessíveis: **Arduino Nano**, servomotores, sensor ultrassônico **HC-SR04** e um **Tablet Android rodando Pydroid 3** atuando como cérebro central, tela interativa (rosto) e ponte para inteligência artificial.

---

## 📐 Arquitetura do Sistema

```
                         +-----------------------------------+
                         |      TABLET ANDROID (Pydroid 3)   |
                         |  - Visão Computacional (OpenCV)   |
                         |  - Aprendizado Reforço (Q-Learn)  |
                         |  - Voz & Inteligência Gemini API  |
                         |  - Memória Persistente (JSON)     |
                         |  - Interface Rosto do Robô        |
                         +-----------------+-----------------+
                                           |
                                      USB OTG (Serial 115200 baud)
                                           |
                         +-----------------+-----------------+
                         |          ARDUINO NANO             |
                         |  - Leitura Sensor HC-SR04         |
                         |  - Controle PWM de 6 Servos       |
                         +-----------------+-----------------+
                                           |
         +-----------------+---------------+-----------------+-----------------+
         |                 |               |                 |                 |
   [Cabeça Pan]     [Cabeça Tilt]     [Braço Esq]       [Braço Dir]     [Rodas Tração]
    Pino D3           Pino D5          Pino D6           Pino D9        Pinos D10 e D11
```

---

## 🛠️ Componentes de Hardware Necessários

1. **Arduino Nano** (Atmega328P, conectado via USB OTG)
2. **Tablet Android** com o aplicativo **Pydroid 3** instalado
3. **Cabo USB OTG** (Para ligar o Tablet ao Arduino Nano)
4. **Sensor Ultrassônico HC-SR04** (Medição de distância/obstáculos)
5. **6x Servomotores SG90 ou MG996R** (Cabeça Pan/Tilt, Braços Esquerdo/Direito, Tração Esquerda/Direita)
6. **Fonte de Alimentação Externa de 5V/3A** para os servomotores (Compartilhe o GND com o Arduino)

---

## 🔌 Diagrama de Conexões elétricas (Arduino Nano)

| Componente | Pino do Componente | Pino no Arduino Nano |
|---|---|---|
| **HC-SR04** | TRIG | Pino D2 |
| **HC-SR04** | ECHO | Pino D4 |
| **HC-SR04** | VCC / GND | 5V Externa / GND Comum |
| **Servo Cabeça Pan** | Sinal (Laranja/Amarelo) | Pino D3 |
| **Servo Cabeça Tilt** | Sinal (Laranja/Amarelo) | Pino D5 |
| **Servo Braço Esquerdo** | Sinal (Laranja/Amarelo) | Pino D6 |
| **Servo Braço Direito** | Sinal (Laranja/Amarelo) | Pino D9 |
| **Servo Tração Esquerda**| Sinal (Laranja/Amarelo) | Pino D10 |
| **Servo Tração Direita** | Sinal (Laranja/Amarelo) | Pino D11 |

---

## 🚀 Como Executar no Pydroid 3 (Tablet Android)

### 1. Gravar o Firmware no Arduino Nano
1. Abra a IDE do Arduino no PC antigo.
2. Abra o arquivo `robot_project/robot_nano/robot_nano.ino`.
3. Selecione a placa **Arduino Nano** e a porta correspondente.
4. Faça o **Upload** do código para o Arduino Nano.

### 2. Configurar o Pydroid 3 no Tablet
1. Baixe e instale o **Pydroid 3** na Google Play Store.
2. Abra o Pydroid 3 e instale os pacotes Python necessários via aba **Pip**:
   ```bash
   pip install pyserial numpy opencv-python google-generativeai
   ```
3. Conecte o Arduino Nano à porta USB do Tablet usando o adaptador **USB OTG**.

### 3. Executar o Controlador Principal
1. Abra o arquivo `robot_project/humanoid_robot.py` dentro do Pydroid 3.
2. (Opcional) Para ativar as respostas com voz via Gemini API, configure a variável de ambiente com sua chave:
   ```python
   import os
   os.environ["GEMINI_API_KEY"] = "Sua_Chave_Gemini_Aqui"
   ```
3. Pressione o botão **Play** no Pydroid 3.

---

## 🧠 Capacidades do Robô Humanoide Autônomo

1. **Aprendizado por Reforço (Q-Learning Persistente)**:
   - O robô toma decisões em tempo real com base no estado sensorial (distância de obstáculos e detecção visual).
   - Tabela Q é automaticamente salva no arquivo `q_table.json`, permitindo que o robô **aprenda com o tempo** e não perca o conhecimento ao ser desligado.

2. **Memória Persistente de Longo Prazo**:
   - Salva histórico de conversas, preferências e fatos no arquivo `memory.json`.

3. **Visão Computacional (OpenCV)**:
   - Suporte às duas câmeras do tablet (frente/trás).
   - **Pega (Grab)**: Rastreia objetos por cor em tempo real.
   - **Olhos/Rastreamento Facial**: Detecta rostos e direciona a cabeça para o interlocutor.
   - **Desvio de Obstáculos**: Análise de proximidade e contraste.

4. **Interação por Voz & Rosto no Tablet**:
   - Respostas naturais com **Google Gemini API**.
   - Interface ASCII/gráfica interativa exibida no tablet servindo como a "cara" do robô.

---

## 🧪 Execução de Testes Unitários

Para testar todos os componentes sem hardware conectado (modo simulação):
```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```
