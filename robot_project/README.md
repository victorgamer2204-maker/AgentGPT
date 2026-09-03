# Projeto Robô Humanoide Autônomo Geral

Este projeto disponibiliza o sistema completo para construção, controle e aprendizado contínuo de um **Robô Humanoide Autônomo** utilizando um **Arduino Nano** conectado via **USB OTG** a um **Tablet Android** (rodando o aplicativo **Pydroid 3**).

---

## 📐 Arquitetura do Sistema

```
[ Sensor HC-SR04 ] <---> [ Arduino Nano ] <=== USB OTG ===> [ Tablet Android (Pydroid 3) ]
[ Servomotores   ] <---/                                    ├─ OpenCV (Visão)
                                                            ├─ Q-Learning (Reforço: q_table.json)
                                                            ├─ Gemini API (Voz & IA Interativa)
                                                            └─ Display ("Cara do Robô" & Menu)
```

1. **Arduino Nano (`robot_nano/robot_nano.ino`)**: Atua como a placa controladora de baixo nível, movimentando os servomotores e realizando a leitura em tempo real do sensor ultrassônico HC-SR04.
2. **Tablet Android com Pydroid 3 (`humanoid_robot.py`)**: Funciona como o cérebro do robô e tela interativa ("cara do robô"). Executa o algoritmo de aprendizado por reforço (Q-Learning), visão computacional (OpenCV) e inteligência conversacional via API Google Gemini.

---

## 🔌 Esquema Elétrico e Conexões no Arduino Nano

| Componente | Função no Robô | Pino no Arduino Nano |
| :--- | :--- | :--- |
| **Servo 0** | Olhar Cabeça Horizontal (Pan) | Pino **D5** |
| **Servo 1** | Olhar Cabeça Vertical (Tilt) | Pino **D6** |
| **Servo 2** | Braço Esquerdo (Pega/Movimento) | Pino **D9** |
| **Servo 3** | Braço Direito (Pega/Movimento) | Pino **D10** |
| **Servo 4** | Garra (Abrir / Fechar Pega) | Pino **D11** |
| **Servo 5** | Mobilidade / Pernas (Desviar/Avançar) | Pino **D12** |
| **HC-SR04 TRIG** | Emissor Ultrassônico | Pino **D2** |
| **HC-SR04 ECHO** | Receptor Ultrassônico | Pino **D3** |

*Nota: Alimente os servomotores com uma fonte externa dedicada de 5V/6V (compartilhando o GND com o Arduino Nano) para evitar quedas de tensão no Arduino.*

---

## 🧠 Capacidades Autônomas e Aprendizado

- **Visão Computacional (Olhar / Pegar)**: Processa os frames da câmera do tablet via OpenCV para localizar objetos e alinhar o olhar e a garra do robô.
- **Aprendizado por Reforço (Q-Learning)**: O robô aprende sozinho com o tempo a desviar de obstáculos e alcançar objetos através de recompensas e penalidades.
- **Memória Persistente (`q_table.json`)**: A tabela de conhecimento do aprendizado é salva automaticamente em disco e recarregada sempre que o robô é ligado, permitindo evolução contínua.
- **Interatividade e Voz (Google Gemini API)**: Responde a perguntas do usuário, descreve seu estado atual e toma decisões de alto nível.
- **Tela do Tablet ("Cara do Robô")**: Exibe expressões faciais dinâmicas de acordo com o estado do ambiente (ex: feliz, olhando, pegando, desviando).

---

## 🚀 Como Instalar e Executar no Pydroid 3 (Tablet)

1. **Instalar Dependências no Pydroid 3**:
   No Pydroid 3, abra o menu **Pip** e instale:
   - `numpy`
   - `opencv-python`
   - `pyserial`

2. **Carregar o Firmware no Arduino Nano**:
   - Abra o arquivo `robot_nano/robot_nano.ino` na Arduino IDE em um computador e grave o código no Arduino Nano.

3. **Conectar o Hardware**:
   - Conecte o Arduino Nano ao tablet utilizando um cabo **USB OTG**.

4. **Configurar a Chave de API do Gemini (Opcional)**:
   - Defina a variável de ambiente no Android/Pydroid 3 ou configure no menu manual:
     ```bash
     export GEMINI_API_KEY="SuaChaveDeAPI"
     ```

5. **Executar o Controlador**:
   - Execute o script principal:
     ```bash
     python3 humanoid_robot.py
     ```

---

## 🧪 Executando os Testes Unitários

Para validar todo o funcionamento dos módulos (mock de serial, aprendizado por reforço, visão computacional e agente Gemini), rode do diretório raiz:

```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```
