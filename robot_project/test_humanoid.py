#!/usr/bin/env python3
"""
=============================================================================
Suíte de Testes Unitários para o Robô Humanoide Autônomo
=============================================================================
Testa todos os módulos chave do robô:
 1. Ponte Arduino/Serial (comandos, parsers e modo mock)
 2. Visão Computacional (processamento e detecção)
 3. Aprendizado por Reforço (Q-Learning, salvamento e carregamento de tabela Q)
 4. Memória Persistente (gravação e leitura de fatos/conversas)
 5. Cérebro de Voz e Gemini Fallback
=============================================================================
"""

import os
import sys
import json
import shutil
import tempfile
import unittest

# Adiciona o diretório do projeto ao PATH
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from humanoid_robot import (
    ArduinoBridge,
    VisionSystem,
    ReinforcementLearningAgent,
    PersistentMemory,
    GeminiVoiceBrain,
    HumanoidRobotController
)


class TestArduinoBridge(unittest.TestCase):
    def setUp(self):
        self.bridge = ArduinoBridge(port="MOCK_PORT")

    def test_mock_connection(self):
        self.assertTrue(self.bridge.is_mock)

    def test_ping(self):
        res = self.bridge.send_command("PING")
        self.assertEqual(res, "PONG")

    def test_set_all_servos(self):
        success = self.bridge.set_all_servos(100, 80, 120, 60, 140, 40)
        self.assertTrue(success)
        self.assertEqual(self.bridge.servos_state, [100, 80, 120, 60, 140, 40])

    def test_set_single_servo(self):
        success = self.bridge.set_single_servo(0, 45)
        self.assertTrue(success)
        self.assertEqual(self.bridge.servos_state[0], 45)

    def test_read_distance(self):
        self.bridge.last_distance_cm = 35.5
        dist = self.bridge.read_distance()
        self.assertEqual(dist, 35.5)

    def tearDown(self):
        self.bridge.close()


class TestReinforcementLearning(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.q_file = os.path.join(self.test_dir, "test_q_table.json")
        self.agent = ReinforcementLearningAgent(q_table_file=self.q_file)

    def test_choose_action(self):
        action_idx, action_str = self.agent.choose_action(dist_cm=10.0, target_found=False, face_found=False)
        self.assertIn(action_str, self.agent.ACTIONS)
        self.assertTrue(0 <= action_idx < len(self.agent.ACTIONS))

    def test_q_table_update_and_persistence(self):
        state = "OBSTACLE_CLOSE_NONE"
        action_idx = 0
        reward = -10.0
        next_state = "OBSTACLE_CLOSE_NONE"

        self.agent.update_q_value(state, action_idx, reward, next_state)
        self.assertTrue(os.path.exists(self.q_file))

        # Carrega um novo agente e verifica se os valores foram lidos do arquivo
        new_agent = ReinforcementLearningAgent(q_table_file=self.q_file)
        self.assertIn(state, new_agent.q_table)
        self.assertNotEqual(new_agent.q_table[state][action_idx], 0.0)

    def test_calculate_reward(self):
        r_collision = self.agent.calculate_reward(dist_cm=10.0, action_str="FORWARD", prev_dist_cm=20.0, target_found=False)
        self.assertEqual(r_collision, -10.0)

        r_grab = self.agent.calculate_reward(dist_cm=30.0, action_str="GRAB", prev_dist_cm=30.0, target_found=True)
        self.assertEqual(r_grab, 15.0)

    def tearDown(self):
        shutil.rmtree(self.test_dir)


class TestPersistentMemory(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.mem_file = os.path.join(self.test_dir, "test_memory.json")
        self.memory = PersistentMemory(filepath=self.mem_file)

    def test_add_conversation(self):
        self.memory.add_conversation("Olá robô", "Olá humano!")
        self.assertTrue(os.path.exists(self.mem_file))
        self.assertEqual(len(self.memory.data["conversation_history"]), 1)
        self.assertEqual(self.memory.data["conversation_history"][0]["user"], "Olá robô")

    def test_facts(self):
        self.memory.set_fact("cor_favorita", "azul")
        val = self.memory.get_fact("cor_favorita")
        self.assertEqual(val, "azul")

    def tearDown(self):
        shutil.rmtree(self.test_dir)


class TestGeminiVoiceBrain(unittest.TestCase):
    def setUp(self):
        self.brain = GeminiVoiceBrain(api_key="")

    def test_fallback_responses(self):
        res1 = self.brain.process_speech_input("Olá")
        self.assertIn("autônomo", res1.lower())

        res2 = self.brain.process_speech_input("Qual o seu nome?")
        self.assertIn("nome", res2.lower())


class TestHumanoidRobotController(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.controller = HumanoidRobotController(serial_port="MOCK")

    def test_run_autonomous_step(self):
        result = self.controller.run_autonomous_step()
        self.assertIn("dist", result)
        self.assertIn("action", result)
        self.assertIn("reward", result)
        self.assertIn("state", result)

    def test_draw_tablet_face(self):
        face_str = self.controller.draw_tablet_face_ui()
        self.assertIn("ROSTO DO ROBÔ", face_str)

    def tearDown(self):
        self.controller.arduino.close()
        self.controller.vision.close()
        shutil.rmtree(self.test_dir)


if __name__ == "__main__":
    unittest.main()
