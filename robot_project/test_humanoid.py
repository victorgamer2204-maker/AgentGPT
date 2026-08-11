# -*- coding: utf-8 -*-
import unittest
import os
import json
import shutil
from unittest.mock import MagicMock, patch

# Configura o PYTHONPATH para localizar o arquivo do robô
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from humanoid_robot import AgenteQlearning, ControladorRobo


class TestAgenteQlearning(unittest.TestCase):
    def setUp(self):
        self.teste_file = "q_table_test.json"
        # Garante que arquivo de teste antigo não interfira
        if os.path.exists(self.teste_file):
            os.remove(self.teste_file)
        self.agente = AgenteQlearning(filepath=self.teste_file)

    def tearDown(self):
        if os.path.exists(self.teste_file):
            os.remove(self.teste_file)

    def test_discretizacao_distancia(self):
        self.assertEqual(self.agente.discretizar_distancia(10), "PERTO")
        self.assertEqual(self.agente.discretizar_distancia(15), "PERTO")
        self.assertEqual(self.agente.discretizar_distancia(25), "MEDIO")
        self.assertEqual(self.agente.discretizar_distancia(40), "MEDIO")
        self.assertEqual(self.agente.discretizar_distancia(50), "LONGE")
        self.assertEqual(self.agente.discretizar_distancia(-1), "LONGE")

    def test_escolha_acao_explotacao(self):
        # Configura um valor Q super alto para uma ação específica
        self.agente.q_table["PERTO"]["DESVIAR_ESQUERDA"] = 100.0
        # Força epsilon a 0 (apenas explotação)
        self.agente.epsilon = 0.0

        acao = self.agente.escolher_acao("PERTO")
        self.assertEqual(acao, "DESVIAR_ESQUERDA")

    def test_atualizacao_q_valor(self):
        # Reseta o valor Q para garantir 0
        self.agente.q_table["LONGE"]["AVANCAR"] = 0.0
        self.agente.q_table["LONGE"]["PARAR"] = 0.0

        # Estado inicial LONGE, ação AVANCAR, recompensa 10, próximo estado LONGE
        # lr=0.1, df=0.9
        # novo_q = 0.0 + 0.1 * (10 + 0.9 * 0.0 - 0.0) = 1.0
        self.agente.atualizar_q_valor("LONGE", "AVANCAR", 10, "LONGE")
        self.assertEqual(self.agente.q_table["LONGE"]["AVANCAR"], 1.0)

    def test_persistencia_salvamento(self):
        self.agente.q_table["LONGE"]["PEGAR_OBJETO"] = 42.0
        self.agente.salvar_q_table()

        # Cria um novo agente apontando para o mesmo arquivo json
        novo_agente = AgenteQlearning(filepath=self.teste_file)
        self.assertEqual(novo_agente.q_table["LONGE"]["PEGAR_OBJETO"], 42.0)


class TestControladorRobo(unittest.TestCase):
    def setUp(self):
        self.teste_file = "q_table_controlador_test.json"
        if os.path.exists(self.teste_file):
            os.remove(self.teste_file)

        # Mocking do PySerial para o controlador rodar em testes
        self.patcher_serial = patch('humanoid_robot.serial')
        self.mock_serial_mod = self.patcher_serial.start()

        # Guardamos a referência do construtor original para evitar recursão infinita no mock
        self.original_init = AgenteQlearning.__init__

        def mock_init(self_agente, *args, **kwargs):
            kwargs['filepath'] = "q_table_controlador_test.json"
            self.original_init(self_agente, *args, **kwargs)

        self.patcher_agent = patch('humanoid_robot.AgenteQlearning.__init__', mock_init)
        self.patcher_agent.start()

        self.controlador = ControladorRobo(porta_serial="MOCK_PORT", gemini_api_key="MOCK_KEY")

    def tearDown(self):
        self.patcher_agent.stop()
        self.patcher_serial.stop()
        if os.path.exists(self.teste_file):
            os.remove(self.teste_file)

    def test_calcular_recompensa(self):
        # Perto de obstáculo e avança -> penalidade severa
        rec_colisao = self.controlador.calcular_recompensa("PERTO", "AVANCAR", 5, "Nenhum")
        self.assertTrue(rec_colisao < 0)

        # Perto de obstáculo e desvia -> recompensa positiva
        rec_desvio = self.controlador.calcular_recompensa("PERTO", "DESVIAR_ESQUERDA", 5, "Nenhum")
        self.assertTrue(rec_desvio > 0)

        # Médio alcance com objeto vermelho e pega -> recompensa positiva de captura
        rec_captura = self.controlador.calcular_recompensa("MEDIO", "PEGAR_OBJETO", 25, "ObjetoVermelho")
        self.assertTrue(rec_captura >= 20)

    def test_enviar_comando_simulacao(self):
        # Sem conexão serial real, deve fingir com sucesso e retornar True
        self.controlador.serial_conn = None
        sucesso = self.controlador.enviar_comando("M:PERNA:90")
        self.assertTrue(sucesso)

    @patch('urllib.request.urlopen')
    def test_interagir_gemini_mock(self, mock_urlopen):
        # Configura o mock do urllib para responder com um JSON válido simulando a API do Gemini
        mock_response = MagicMock()
        mock_response.read.return_value = json.dumps({
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "Estou de olho no obstáculo! Movendo com segurança."}
                        ]
                    }
                }
            ]
        }).encode('utf-8')
        mock_response.__enter__.return_value = mock_response
        mock_urlopen.return_value = mock_response

        fala = self.controlador.interagir_gemini("Obstáculo detectado!")
        self.assertEqual(fala, "Estou de olho no obstáculo! Movendo com segurança.")


if __name__ == "__main__":
    unittest.main()
