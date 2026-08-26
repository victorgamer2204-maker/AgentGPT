# Robô Humanoide Autônomo Geral (Pydroid 3 + Arduino Nano)

Este projeto implementa o software e o firmware completos para um **Robô Humanoide Autônomo** interativo, capaz de aprender continuamente através de **Aprendizado por Reforço (Q-Learning) com memória persistente**, visão computacional, interação de voz alimentada pela **API Google Gemini** e controle de servos/sensores via **Arduino Nano** conectado por USB OTG a um Tablet Android executando **Pydroid 3**.

---

## 📐 Arquitetura do Sistema e Hardware

- **Processador Principal / Cérebro**: Tablet Android (executando Pydroid 3)
  - **Interface Visual**: A tela do tablet atua como o rosto interativo do robô (expressões faciais em tela).
  - **Câmeras**: Câmera do tablet para visão computacional (rastreamento de objetos, cores e movimento).
  - **Voz e IA**: Google Gemini API para conversação interativa, raciocínio contextual e saída de voz.
- **Microcontrolador de Atuadores/Sensores**: Arduino Nano (conectado ao tablet via cabo USB OTG)
  - **Servomotores (Kit Iniciante)**:
    - Pino Digital 3: Pan da Cabeça (Olhar para os lados)
    - Pino Digital 5: Tilt da Cabeça (Olhar para cima/baixo)
    - Pino Digital 6: Braço Esquerdo
    - Pino Digital 9: Braço Direito
    - Pino Digital 10: Garra/Mão Esquerda
    - Pino Digital 11: Garra/Mão Direita
  - **Sensor de Distância**: Ultrassônico HC-SR04 (Pino 2 = Trigger, Pino 4 = Echo).

---

## 🔌 Ligação e Esquema elétrico (Hardware)

```
       +-----------------------+
       | Tablet Android        |
       | (Pydroid 3 / Câmeras) |
       +-----------+-----------+
                   | (Cabo USB OTG)
                   v
         +-------------------+
         |   Arduino Nano    |
         +---------+---------+
    +--------------+--------------+
    |                             |
[ HC-SR04 ]                 [ Servomotores ]
Trig: Pino D2              Head Pan:  Pino D3
Echo: Pino D4              Head Tilt: Pino D5
VCC: 5V                    Braço Esq: Pino D6
GND: GND                   Braço Dir: Pino D9
                           Garra Esq: Pino D10
                           Garra Dir: Pino D11
```

*Nota*: Recomenda-se alimentação externa de 5V (pelo menos 2A) dedicada para os servomotores, unindo o GND do Arduino com o GND da fonte externa.

---

## 📡 Protocolo de Comunicação Serial (9600 Baud)

O código em Python (`humanoid_robot.py`) envia comandos de texto simples terminados em `\n` para o firmware do Arduino (`robot_nano.ino`):

- `SERVO:<pino>:<angulo>`: Ajusta o ângulo (0 a 180°) de um servo específico. Exemplo: `SERVO:3:90`.
- `POS:<head_pan>:<head_tilt>:<arm_l>:<arm_r>:<grip_l>:<grip_r>`: Atualiza a pose completa de todos os servos em um único comando. Exemplo: `POS:90:90:45:45:90:90`.
- `DIST`: Executa a leitura do sensor HC-SR04 e retorna `DIST:<centimetros>`.
- `PING`: Testa a conexão serial e retorna `PONG:DIST=<centimetros>`.

---

## 🧠 Aprendizado por Reforço e Memória Persistente

O robô aprende a tomar decisões autônomas (como olhar, pegar objetos e desviar de obstáculos) utilizando o algoritmo **Q-Learning**.
- **Estados**: Derivados dos dados do sensor ultrassônico (perto, médio, longe) e do sistema de visão computacional (objeto no centro, esquerda, direita ou ausente).
- **Ações**: `look_left`, `look_right`, `look_center`, `grab_object`, `release_object`, `step_forward`, `step_backward`, `avoid_obstacle`.
- **Memória Persistente**: A tabela de valores Q ($Q(s, a)$) é salva automaticamente no arquivo `q_table.json`. O aprendizado acumulado é preservado mesmo após reiniciar o robô ou o Pydroid 3.

---

## 🚀 Como Executar

### 1. Gravar o Firmware no Arduino Nano
 Abra a pasta `robot_nano/` na Arduino IDE e grave o arquivo `robot_nano.ino` na placa Arduino Nano.

### 2. Configurar o Pydroid 3 no Tablet Android
1. Instale o **Pydroid 3** na Play Store.
2. Instale as dependências executando no terminal do Pydroid 3:
   ```bash
   pip install numpy opencv-python pyserial google-generativeai
   ```
3. (Opcional) Configure sua chave da API Gemini definindo a variável de ambiente:
   ```bash
   export GEMINI_API_KEY="SUA_CHAVE_AQUI"
   ```

### 3. Executar o Controlador do Robô
Conecte o Arduino Nano ao Tablet com o cabo OTG e execute:
```bash
python3 humanoid_robot.py
```

Irá abrir o menu interativo com o rosto do robô em ASCII, onde você pode acionar o **Modo Autônomo**, testar os servos, conversar via Gemini AI ou monitorar a memória Q-Table.

---

## 🧪 Testes de Unidade

Para rodar os testes automatizados do sistema a partir do diretório raiz:
```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```
