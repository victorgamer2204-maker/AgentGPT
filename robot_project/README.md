# Projeto Robô Humanoide Autônomo Geral 🤖✨

Este repositório contém o ecossistema de software para o desenvolvimento de um **Robô Humanoide Autônomo Geral** baseado no **Arduino Nano** e controlado por um dispositivo central rodando Python (como um **Tablet via Pydroid 3 com cabo USB OTG** ou PC antigo).

O robô conta com inteligência abstrata de alto nível através da **API Gemini do Google**, possui aprendizagem dinâmica por **Reforço (Q-Learning)** com **Memória Persistente**, recursos de **Visão Computacional (OpenCV)** para rastreamento de rosto/objetos, e interação por **Voz (TTS e STT)**.

---

## 🛠️ Arquitetura do Sistema e Conexões

O robô combina o poder de processamento do seu Tablet/PC (inteligência geral, visão, voz e RL) com a eficiência de hardware do Arduino Nano (controle preciso de motores e sensores em tempo real).

### 1. Esquema de Hardware e Conexões (Arduino Nano)
Para o seu kit iniciante de servomotores, use a seguinte pinagem no Arduino Nano:

*   **Pescoço - Eixo Horizontal (Pan):** `Pino Digital D3` (Servo 0)
*   **Pescoço - Eixo Vertical (Tilt):** `Pino Digital D5` (Servo 1)
*   **Braço Esquerdo / Garra (Pega):** `Pino Digital D6` (Servo 2)
*   **Braço Direito / Garra (Pega):** `Pino Digital D9` (Servo 3)
*   **Perna / Roda / Base Direcional Esquerda (Desvia):** `Pino Digital D10` (Servo 4)
*   **Perna / Roda / Base Direcional Direita (Desvia):** `Pino Digital D11` (Servo 5)
*   **Sensor Ultrassônico HC-SR04:**
    *   `VCC` ➡️ `5V` do Arduino
    *   `GND` ➡️ `GND` do Arduino
    *   `Trig` ➡️ `Pino Digital D12`
    *   `Echo` ➡️ `Pino Digital D13`

⚠️ **Nota Importante sobre Alimentação:** Servomotores consomem muita corrente. Evite alimentá-los diretamente pelo pino 5V do Arduino Nano conectado ao USB do Tablet para não causar reinicializações (resets). Recomenda-se usar um suporte de pilhas externo (como 4 pilhas AA de 1.2V/1.5V ou bateria 2S com regulador de tensão para 5V/6V) alimentando os servos e compartilhando o terra (`GND`) com o Arduino Nano.

---

## 🚀 Como Configurar e Rodar

### Passo 1: Carregar o Código no Arduino Nano
1. Conecte o seu Arduino Nano ao seu computador ou tablet.
2. Abra a IDE do Arduino.
3. Carregue o arquivo localizado em `robot_project/robot_nano/robot_nano.ino`.
4. No menu, selecione a placa **Arduino Nano** e a porta correspondente, então clique em **Carregar (Upload)**.

### Passo 2: Configurar o Ambiente no Tablet (Pydroid 3)
1. Instale o aplicativo **Pydroid 3** na Google Play Store no seu Tablet.
2. Conecte o Tablet ao Arduino Nano usando um **Cabo USB OTG**.
3. Abra o Pydroid 3 e instale as dependências abrindo o menu lateral ➡️ **Pip** e instalando as seguintes bibliotecas (ou rode os comandos abaixo no terminal do Pydroid):
   ```bash
   pip install pyserial opencv-python google-generativeai
   ```

### Passo 3: Configurar a Chave da API do Gemini
Para que o robô tenha inteligência de alto nível e voz interativa avançada:
1. Adquira sua chave de API gratuita do Google AI Studio.
2. Adicione-a nas variáveis de ambiente do seu sistema ou insira-a diretamente nas configurações do Pydroid 3 exportando o valor:
   ```bash
   export GEMINI_API_KEY="SUA_CHAVE_AQUI"
   ```

### Passo 4: Executar o Cérebro do Robô
Copie o script `robot_project/humanoid_robot.py` para o Pydroid 3 e execute-o.
*   **Interface Interativa:** O robô falará com você, iniciará o feed de vídeo da câmera frontal no tablet (que serve como "rosto" do robô) e você poderá conversar com ele escrevendo no console ou conversando diretamente.
*   **Comandos de Voz integrados:** Se você disser palavras como *"olhar"*, *"pegar"* ou *"desviar"*, o robô executará os movimentos físicos em tempo real.

---

## 🧠 Recursos Avançados do Cérebro (`humanoid_robot.py`)

1.  **Aprendizado por Reforço Autônomo (Q-Learning):**
    O robô mapeia as leituras de distância do sensor ultrassônico em estados discretos (`SEGURO`, `PROXIMO`, `PERTO`). Ele explora ações de movimentação de forma randômica ou segue a política aprendida para se manter longe de colisões. Ações bem-sucedidas são recompensadas positivamente, enquanto colisões geram punição. A matriz Q é salva localmente.
2.  **Memória Persistente:**
    Toda a experiência de aprendizado, histórico de conversas com você, calibrações de servos e tabela Q são guardadas de forma segura no arquivo de banco de dados `robot_memory.json` na raiz da pasta. O aprendizado persiste mesmo se você reiniciar o robô!
3.  **Rastreamento com OpenCV:**
    A câmera do Tablet rastreia rostos usando o algoritmo Haar Cascade. Quando um rosto se move, o robô calcula a distância relativa ao centro e rotaciona o pescoço (Servo 0 e Servo 1) para manter "contato visual" de forma autônoma.
