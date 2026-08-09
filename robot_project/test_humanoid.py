# -*- coding: utf-8 -*-
"""
test_humanoid.py
Testes unitários automatizados para o sistema do robô humanoide autônomo.
"""

import unittest
import os
import json
import shutil
from unittest.mock import MagicMock, patch

from humanoid_robot import AgenteQLearning, ConexaoArduino, InteligenciaRobo, HumanoidRobotController

class TestAgenteQLearning(unittest.TestCase):
    def setUp(self):
        # Usa um arquivo de tabela Q temporário para testes
        self.arquivo_teste = "q_table_test.json"
        if os.path.exists(self.arquivo_teste):
            os.remove(self.arquivo_teste)
        self.agente = AgenteQLearning(arquivo_q_table=self.arquivo_teste)

    def tearDown(self):
        # Remove o arquivo temporário após o teste
        if os.path.exists(self.arquivo_teste):
            os.remove(self.arquivo_teste)

    def test_inicializacao_vazia(self):
        """Garante que a tabela Q começa vazia e inicializa corretamente."""
        self.assertEqual(len(self.agente.q_table), 0)
        valores = self.agente.obter_valores_q("ESTADO_TESTE")
        self.assertEqual(len(valores), len(self.agente.acoes))
        for acao in self.agente.acoes:
            self.assertEqual(valores[acao], 0.0)

    def test_atualizacao_q_learning(self):
        """Garante que a fórmula de atualização Q está correta."""
        estado = "SEM_OBJETO_SEM_OBSTACULO"
        acao = "OLHAR_E_BUSCAR"
        recompensa = 10.0
        proximo_estado = "OBJETO_DETECTADO_SEM_OBSTACULO"

        # Executa a atualização
        self.agente.atualizar_q(estado, acao, recompensa, proximo_estado)

        # O novo valor Q deve ser: Q(s, a) + alpha * (R + gamma * max Q(s', a') - Q(s, a))
        # No início, Q(s,a) = 0.0, Q(s', a') = 0.0
        # Novo Q = 0.0 + 0.1 * (10.0 + 0.9 * 0.0 - 0.0) = 1.0
        valores = self.agente.obter_valores_q(estado)
        self.assertAlmostEqual(valores[acao], 1.0)

    def test_persistencia_json(self):
        """Garante que a tabela Q é persistida no disco em formato JSON."""
        estado = "ESTADO_PERSISTENTE"
        self.agente.obter_valores_q(estado)
        self.agente.salvar_q_table()

        self.assertTrue(os.path.exists(self.arquivo_teste))

        # Cria um novo agente carregando o mesmo arquivo
        novo_agente = AgenteQLearning(arquivo_q_table=self.arquivo_teste)
        self.assertIn(estado, novo_agente.q_table)


class TestConexaoArduinoSimulada(unittest.TestCase):
    def setUp(self):
        # Desativa serial física para usar o simulador
        self.arduino = ConexaoArduino(porta="/dev/ttyUSB_MOCK_TEST")

    def test_comandos_simulados(self):
        """Testa o envio de comandos seriais simulados e as respostas correspondentes."""
        resp_look = self.arduino.enviar_comando("LOOK:120")
        self.assertEqual(resp_look, "ACK:LOOK=120")

        resp_grab = self.arduino.enviar_comando("GRAB:45")
        self.assertEqual(resp_grab, "ACK:GRAB=45")

        resp_avoid = self.arduino.enviar_comando("AVOID:180")
        self.assertEqual(resp_avoid, "ACK:AVOID=180")

        resp_dist = self.arduino.enviar_comando("GET_DIST")
        self.assertTrue(resp_dist.startswith("DIST:"))

        resp_status = self.arduino.enviar_comando("STATUS")
        self.assertTrue(resp_status.startswith("STATUS:"))


class TestInteligenciaRobo(unittest.TestCase):
    def test_fallback_offline(self):
        """Testa o fallback de inteligência offline caso a API do Gemini não esteja configurada/disponível."""
        ia = InteligenciaRobo(api_key=None)
        resposta_olhar = ia.responder("Quero que você olhe ao redor")
        self.assertIn("cabeça", resposta_olhar.lower())

        resposta_quem = ia.responder("Quem é você?")
        self.assertIn("robô", resposta_quem.lower())


class TestHumanoidRobotController(unittest.TestCase):
    def setUp(self):
        self.arquivo_teste = "q_table_controller_test.json"
        if os.path.exists(self.arquivo_teste):
            os.remove(self.arquivo_teste)

        with patch('humanoid_robot.AgenteQLearning.salvar_q_table'):
            self.controller = HumanoidRobotController(porta_serial="/dev/ttyUSB_MOCK_TEST")
            self.controller.agente_ql.arquivo_q_table = self.arquivo_teste

    def tearDown(self):
        if os.path.exists(self.arquivo_teste):
            os.remove(self.arquivo_teste)

    def test_recompensa(self):
        """Valida que a função de recompensa incentiva ações corretas e desencoraja as perigosas."""
        # Evitar obstáculo deve dar recompensa positiva se houver perigo
        r_desviar = self.controller.avaliar_recompensa("SEM_OBJETO_OBSTACULO_PRESENTE", "DESVIAR_OBSTACULO", "SEM_OBJETO_SEM_OBSTACULO")
        self.assertGreater(r_desviar, 0.0)

        # Pegar objeto deve dar grande recompensa se houver objeto e for seguro
        r_pegar = self.controller.avaliar_recompensa("OBJETO_DETECTADO_SEM_OBSTACULO", "PEGAR_OBJETO", "SEM_OBJETO_SEM_OBSTACULO")
        self.assertGreater(r_pegar, 0.0)

        # Pegar objeto sob risco de colisão deve ser fortemente penalizado
        r_perigo = self.controller.avaliar_recompensa("OBJETO_DETECTADO_OBSTACULO_PRESENTE", "PEGAR_OBJETO", "SEM_OBJETO_OBSTACULO_PRESENTE")
        self.assertLess(r_perigo, 0.0)

    @patch('humanoid_robot.VozRobo.ouvir', return_value="sair")
    @patch('humanoid_robot.VozRobo.falar')
    def test_ciclo_autonomo_simulado(self, mock_falar, mock_ouvir):
        """Executa um ciclo autônomo completo em modo de teste para validar o fluxo de execução."""
        # Executa apenas 1 ciclo
        self.controller.iniciar_ciclo_autonomo(ciclos_limite=1)
        self.assertTrue(mock_falar.called)


if __name__ == "__main__":
    unittest.main()
