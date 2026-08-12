#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
test_humanoid.py
Suíte de testes unitários para o controlador Python do robô humanoide autônomo.
Utiliza a biblioteca standard unittest do Python.
"""

import unittest
import os
import json
import shutil
from humanoid_robot import HumanoidRobot

class TestHumanoidRobot(unittest.TestCase):
    def setUp(self):
        # Usamos uma Q-table temporária para testes unitários isolados
        self.temp_q_table_path = "test_q_table.json"
        if os.path.exists(self.temp_q_table_path):
            os.remove(self.temp_q_table_path)

        self.robot = HumanoidRobot(q_table_path=self.temp_q_table_path)

    def tearDown(self):
        # Limpa o arquivo de testes criado
        if os.path.exists(self.temp_q_table_path):
            os.remove(self.temp_q_table_path)

    def test_inicializacao_robot(self):
        """Testa se a inicialização do robô ocorre com os valores padrão e a Q-table criada."""
        self.assertEqual(self.robot.q_table_path, self.temp_q_table_path)
        self.assertTrue(os.path.exists(self.temp_q_table_path))

        # Verifica se todos os estados foram carregados na Q-table
        for state in self.robot.states:
            self.assertIn(state, self.robot.q_table)
            for action in self.robot.actions:
                self.assertIn(action, self.robot.q_table[state])

    def test_obter_estado(self):
        """Testa a lógica de decodificação de estados com base nos sensores e visão."""
        # 1. Caso: Sem obstáculos e sem alvos
        self.robot.distancia_atual = 100
        estado = self.robot.obter_estado(detectou_alvo=False)
        self.assertEqual(estado, "livre")

        # 2. Caso: Obstáculo muito próximo (distância <= 30)
        self.robot.distancia_atual = 25
        estado = self.robot.obter_estado(detectou_alvo=False)
        self.assertEqual(estado, "perigo")

        # 3. Caso: Alvo detectado sem perigo iminente
        self.robot.distancia_atual = 80
        estado = self.robot.obter_estado(detectou_alvo=True)
        self.assertEqual(estado, "alvo_detectado")

    def test_atualizar_q_value(self):
        """Testa a atualização dos valores Q na tabela e sua persistência."""
        estado = "livre"
        acao = "andar_frente"
        recompensa = 10.0
        proximo_estado = "livre"

        # Valor Q inicial deve ser 0.0
        self.assertEqual(self.robot.q_table[estado][acao], 0.0)

        # Executa a atualização
        # Novo Valor Q esperado: 0.0 + 0.1 * [10.0 + 0.9 * max(Q(livre, ...)) - 0.0] = 0.1 * 10 = 1.0
        self.robot.atualizar_q_value(estado, acao, recompensa, proximo_estado)
        self.assertAlmostEqual(self.robot.q_table[estado][acao], 1.0)

        # Garante que o arquivo JSON foi persistido corretamente com o novo valor
        with open(self.temp_q_table_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            self.assertAlmostEqual(data[estado][acao], 1.0)

    def test_processar_visao_simulada(self):
        """Testa o processamento da visão computacional (modo simulado ou com frame)."""
        resultado = self.robot.processar_visao()
        self.assertIn("alvo_detectado", resultado)
        self.assertIn("x", resultado)
        self.assertIn("y", resultado)

    def test_conversar_gemini(self):
        """Testa se a interação com o Gemini retorna strings válidas (API real ou Mock de fallback)."""
        resposta = self.robot.conversar_gemini("Teste de conexão do robô")
        self.assertIsInstance(resposta, str)
        self.assertTrue(len(resposta) > 0)

    def test_enviar_comando_simulado(self):
        """Testa se os comandos de movimento atualizam o estado de posições dos servos localmente."""
        self.robot.enviar_comando("CMD:MOVE:C:120")
        self.assertEqual(self.robot.posicoes_servos["C"], 120)

        self.robot.enviar_comando("CMD:NEUTRO")
        for k in self.robot.posicoes_servos:
            self.assertEqual(self.robot.posicoes_servos[k], 90)

    def test_processar_linha_telemetria(self):
        """Testa o processamento da string de telemetria vinda do Arduino Nano."""
        linha = "DIST:35;C:110;BLE:80;BLD:90;PE:100;PD:95"
        self.robot.processar_linha_telemetria(linha)

        self.assertEqual(self.robot.distancia_atual, 35)
        self.assertEqual(self.robot.posicoes_servos["C"], 110)
        self.assertEqual(self.robot.posicoes_servos["BLE"], 80)
        self.assertEqual(self.robot.posicoes_servos["BLD"], 90)
        self.assertEqual(self.robot.posicoes_servos["PE"], 100)
        self.assertEqual(self.robot.posicoes_servos["PD"], 95)


if __name__ == "__main__":
    unittest.main()
