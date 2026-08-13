# Robô Humanoide Autônomo com Aprendizado por Reforço (Q-Learning)

Este projeto contém o software completo para o desenvolvimento de um robô humanoide autônomo e interativo geral, capaz de aprender com o tempo, desviar de obstáculos, olhar/seguir faces, segurar objetos e interagir por voz utilizando inteligência artificial de alto nível.

A arquitetura foi projetada para rodar localmente em um tablet Android via aplicativo **Pydroid 3** (conectado a um **Arduino Nano** via USB OTG) e utilizar a **API do Google Gemini** para diálogos inteligentes e tomadas de decisão.

---

## 🛠️ Requisitos de Hardware

1. **Controlador:** Arduino Nano.
2. **Servomotores (Kit Iniciante):**
   - **Servo de Olhar / Cabeça (Pan):** Pino Digital `9`
   - **Servo de Garra / Pegar:** Pino Digital `10`
   - **Servo de Movimento / Desviar:** Pino Digital `11`
3. **Sensor Ultrassônico (HC-SR04):**
   - **Trig:** Pino Digital `2`
   - **Echo:** Pino Digital `3`
4. **Dispositivo Inteligente:** Tablet Android (com câmera frontal/traseira) rodando Pydroid 3, atuando como o "cérebro" e a "cara" do robô.
5. **Acessórios:** Cabo USB OTG (para conectar o tablet ao Arduino Nano).

---

## 📂 Estrutura do Projeto

* `robot_nano/robot_nano.ino`: Código C++ (Arduino Sketch) para controle direto dos servomotores e leitura do sensor de ultrassom.
* `humanoid_robot.py`: Script Python principal que implementa inteligência de alto nível, visão computacional, controle de voz com Gemini e aprendizado por reforço.
* `test_humanoid.py`: Suite de testes unitários para validar todo o comportamento inteligente do robô.
* `q_table.json`: Arquivo gerado de forma dinâmica e automática pelo agente de aprendizado por reforço para persistir o conhecimento aprendido pelo robô ao longo do tempo.

---

## 🤖 Algoritmo de Aprendizado por Reforço (Q-Learning)

O robô aprende por si mesmo o melhor comportamento para cada situação usando o algoritmo **Q-Learning**. O conhecimento acumulado é guardado de forma persistente no arquivo `q_table.json` para que ele continue evoluindo mesmo após ser reiniciado.

### Estados Discretizados (Sensores + Visão):
O robô mapeia as informações recebidas do sensor de distância e da visão computacional nos seguintes estados:
- **Distância:** `PROXIMO` (< 20cm), `MEDIO` (20-50cm), `LONGE` (> 50cm).
- **Visão:** `ESQUERDA`, `DIREITA`, `CENTRO`, `NENHUM` (conforme posição X detectada do objeto/rosto).
- **Alvo:** `face` (rosto humano), `object` (garra/objeto de cor), `none` (nada).

### Ações Possíveis:
- `0`: Olhar para esquerda
- `1`: Olhar para direita
- `2`: Centralizar olhar (olhar para 90 graus)
- `3`: Mover para frente
- `4`: Recuar e desviar de obstáculos
- `5`: Fechar garra (pegar)
- `6`: Abrir garra (soltar)

### Função de Recompensa:
O robô é recompensado positivamente por ações que ajudam a cumprir seus objetivos e penalizado por erros:
- **Desviar de obstáculos:** Se a distância for `< 20.0cm`, desviar dá recompensa de `+20.0`. Outras ações dão penalidade de `-15.0`.
- **Seguir rosto humano com olhar:** Olhar para a direção correta do rosto detectado dá recompensa de até `+15.0`.
- **Pegar objetos:** Fechar garra quando o objeto está perto e centralizado dá recompensa de `+25.0`.

---

## ⚡ Como Configurar e Rodar

### 1. Programando o Arduino Nano
1. Abra a IDE do Arduino no seu computador.
2. Copie e cole o código contido em `robot_project/robot_nano/robot_nano.ino`.
3. Conecte o seu Arduino Nano via cabo USB e grave o programa.

### 2. Configurando no Tablet Android (Pydroid 3)
1. Instale o aplicativo **Pydroid 3** no seu tablet Android pela Google Play Store.
2. Conecte o Arduino Nano ao tablet usando um adaptador **USB OTG**.
3. Instale as bibliotecas necessárias no terminal do Pydroid 3 ou através da aba "Pip" no aplicativo:
   ```bash
   pip install opencv-python numpy pyserial google-generativeai
   ```
4. Defina a sua API Key do Google Gemini no ambiente (opcional para rodar com fallback offline):
   ```bash
   export GEMINI_API_KEY="sua_chave_aqui"
   ```
5. Copie o script `humanoid_robot.py` para o armazenamento interno do tablet e execute-o.

---

## 🧪 Rodando os Testes Unitários

Para garantir a qualidade de software, execute os testes utilizando:
```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```
