# 🤖 Projeto Robô Humanoide Autônomo Geral

Este projeto foi desenvolvido para dar vida a um **Robô Humanoide Autônomo** utilizando um **Arduino Nano** e um **Tablet Android** (rodando Python através do aplicativo **Pydroid 3**). O robô possui capacidades integradas de visão computacional, interação por voz com Inteligência Artificial, desvio de obstáculos e aprendizado contínuo por reforço.

---

## 🛠️ Arquitetura do Sistema

O robô combina o poder de processamento do Tablet Android (utilizado como a "cabeça" e inteligência principal do robô) com o controle direto de hardware em tempo real do Arduino Nano (atuando como o sistema nervoso motor/sensorial do robô).

```
 +---------------------------------------------------------+
 |                 TABLET ANDROID (Pydroid 3)             |
 |                                                         |
 |  +-------------------+  +----------------------------+  |
 |  |  Visão (OpenCV)   |  |   Voz & IA (Gemini API)    |  |
 |  +---------+---------+  +-------------+--------------+  |
 |            |                          |                 |
 |            v                          v                 |
 |  +---------------------------------------------------+  |
 |  |    Q-Learning (Tomada de Decisão Autônoma)        |  |
 |  |    - Persistência na Tabela Q (q_table.json)      |  |
 |  +------------------------+--------------------------+  |
 +---------------------------|-----------------------------+
                             | Conexão Serial (USB OTG)
                             v
 +---------------------------------------------------------+
 |                     ARDUINO NANO                        |
 |                                                         |
 |     +---------------------+     +-----------------+     |
 |     | Sensor Ultrassônico |     |  Servomotores   |     |
 |     |      (HC-SR04)      |     | (Braços, Pernas |     |
 |     +---------------------+     |    e Cabeça)    |     |
 |                                 +-----------------+     |
 +---------------------------------------------------------+
```

---

## 🔌 Hardware e Conexões (Pinagem Recomendada)

Para montar seu robô utilizando o kit iniciante com Arduino Nano, siga a pinagem recomendada abaixo:

### 1. Servomotores
* **Servo 1: Cabeça (Giro/Olhar)** -> Pino Digital **D3**
* **Servo 2: Braço Esquerdo (Pega/Movimento)** -> Pino Digital **D5**
* **Servo 3: Braço Direito (Pega/Movimento)** -> Pino Digital **D6**
* **Servo 4: Perna Esquerda (Passo/Desvio)** -> Pino Digital **D9**
* **Servo 5: Perna Direita (Passo/Desvio)** -> Pino Digital **D10**

> *Nota de Alimentação*: Servomotores consomem corrente elevada. Recomenda-se usar uma fonte de alimentação externa de 5V ou 6V (ex: 4 pilhas AA ou bateria) para alimentar os servos, conectando o GND da fonte externa ao GND do Arduino Nano.

### 2. Sensor Ultrassônico (HC-SR04)
* **Trigger** -> Pino Digital **D11**
* **Echo** -> Pino Digital **D12**
* **VCC** -> Pino **5V** do Arduino Nano
* **GND** -> Pino **GND** do Arduino Nano

---

## 📦 Estrutura dos Arquivos do Projeto

* `robot_nano/robot_nano.ino`: Código em C++ para carregar no Arduino Nano via IDE Arduino tradicional.
* `humanoid_robot.py`: Script Python principal que roda no Android (Pydroid 3), encarregado da tomada de decisões, IA, voz e visão computacional.
* `test_humanoid.py`: Suíte de testes unitários para validar a lógica do controlador sem depender do hardware físico conectado.
* `.gitignore`: Evita o versionamento de arquivos de cache compilados e da tabela de aprendizado por reforço em tempo real (`q_table.json`).

---

## ⚙️ Como Configurar e Executar

### Parte 1: Gravando o Código no Arduino Nano
1. Conecte seu Arduino Nano ao computador usando um cabo USB.
2. Abra a IDE do Arduino e carregue o arquivo `robot_nano/robot_nano.ino`.
3. Certifique-se de selecionar a placa **Arduino Nano** e a porta correspondente.
4. Clique em **Carregar (Upload)**.

### Parte 2: Configurando o Pydroid 3 no Tablet Android
1. Instale o aplicativo **Pydroid 3** no seu Tablet Android pela Google Play Store.
2. Abra o terminal do Pydroid 3 ou o menu do instalador de pacotes (PIP) e instale os pacotes necessários:
   ```bash
   pip install numpy opencv-python google-generativeai pyserial
   ```
3. Conecte o Tablet Android ao Arduino Nano usando um **Cabo USB OTG**.
4. Copie o script `humanoid_robot.py` para o armazenamento interno do tablet e abra-o no Pydroid 3.
5. Defina a chave de API do Gemini no seu ambiente ou passe-a diretamente como parâmetro ao instanciar o objeto:
   ```python
   # Exemplo de configuração da chave no script ou nas variáveis de ambiente do Android
   os.environ["GEMINI_API_KEY"] = "sua_chave_aqui"
   ```
6. Clique no botão de **Executar (Play)** no Pydroid 3. O robô começará a ler a telemetria do Arduino Nano automaticamente e a tomar decisões inteligentes!

---

## 🧠 Aprendizado por Reforço e Memória Persistente

O robô aprende como se comportar utilizando **Q-Learning**, que é um algoritmo de aprendizado por reforço.

1. **Estados:** O robô percebe se está `livre`, em `perigo` de colisão (obstáculo < 30cm) ou se há um `alvo_detectado` na câmera.
2. **Ações:** Ele pode decidir entre: `andar_frente`, `desviar_esquerda`, `desviar_direita`, `olhar_redor` ou `pegar_objeto`.
3. **Recompensas:**
   * Recebe recompensas positivas (+5.0, +10.0) se tomar a decisão certa (ex: desviar quando há perigo, ou agarrar quando vê um objeto).
   * Recebe penalidades negativas (-5.0, -2.0) caso erre (ex: andar em direção à parede ou tentar agarrar o vento).
4. **Memória Persistente:** O aprendizado de cada ciclo é salvo de maneira imediata no arquivo `q_table.json`. Quando o robô é reiniciado ou o tablet é desligado, ele não perde o conhecimento adquirido e continuará a ficar cada vez mais inteligente com o tempo!

---

## 🧪 Validando os Testes Unitários

Para garantir o funcionamento lógico perfeito do robô (comunicações simuladas, equações de Bellman do Q-learning e estruturação dos estados), você pode rodar a suíte de testes de forma nativa e isolada da seguinte forma:

```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```
