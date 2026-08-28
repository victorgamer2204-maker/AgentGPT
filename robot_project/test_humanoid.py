"""
Suíte de Testes Unitários para o Robô Humanoide Autônomo.
Testa os componentes de comunicação Arduino, Q-Learning, Visão e Gemini.
"""

import os
import json
import unittest
import numpy as np

from humanoid_robot import (
    ArduinoBridge,
    QLearningAgent,
    VisionModule,
    GeminiVoiceAssistant,
    HumanoidRobotController
)


class TestArduinoBridge(unittest.TestCase):
    def setUp(self):
        self.bridge = ArduinoBridge(simulation=True)

    def tearDown(self):
        self.bridge.close()

    def test_simulation_commands(self):
        self.assertTrue(self.bridge.look(90, 90))
        self.assertTrue(self.bridge.move(120, 120))
        self.assertTrue(self.bridge.grip(90, 90))
        self.assertTrue(self.bridge.send_command("PING"))

    def test_telemetry_read(self):
        dist = self.bridge.read_telemetry()
        self.assertIsInstance(dist, float)
        self.assertGreaterEqual(dist, 0.0)


class TestQLearningAgent(unittest.TestCase):
    def setUp(self):
        self.test_file = "test_q_table.json"
        if os.path.exists(self.test_file):
            os.remove(self.test_file)
        self.agent = QLearningAgent(storage_path=self.test_file, epsilon=0.0)

    def tearDown(self):
        if os.path.exists(self.test_file):
            os.remove(self.test_file)

    def test_update_and_persistence(self):
        state = "PERTO_COM_ALVO"
        action = "GRAB"
        reward = 30.0
        next_state = "PERTO_SEM_ALVO"

        # Atualiza a tabela Q
        self.agent.update(state, action, reward, next_state)

        # Verifica se o valor Q mudou
        q_val = self.agent.get_q_value(state, action)
        self.assertGreater(q_val, 0.0)

        # Verifica se o arquivo JSON foi criado e tem conteúdo válido
        self.assertTrue(os.path.exists(self.test_file))
        with open(self.test_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            self.assertIn(state, data)
            self.assertEqual(data[state][action], q_val)

        # Testa recarga em nova instância do agente
        agent_reloaded = QLearningAgent(storage_path=self.test_file, epsilon=0.0)
        self.assertEqual(agent_reloaded.get_q_value(state, action), q_val)

    def test_choose_action(self):
        state = "LONGE_SEM_ALVO"
        action = self.agent.choose_action(state)
        self.assertIn(action, self.agent.actions)


class TestVisionModule(unittest.TestCase):
    def setUp(self):
        self.vision = VisionModule()

    def test_capture_frame_simulation(self):
        frame = self.vision.capture_frame(camera_id=0)
        self.assertIsNotNone(frame)
        self.assertIsInstance(frame, np.ndarray)

    def test_detect_target(self):
        frame = self.vision.capture_frame(camera_id=0)
        found, target_type, pos = self.vision.detect_target(frame)
        self.assertIsInstance(found, bool)
        self.assertIsInstance(target_type, str)
        self.assertEqual(len(pos), 2)


class TestGeminiVoiceAssistant(unittest.TestCase):
    def setUp(self):
        self.assistant = GeminiVoiceAssistant(api_key="")

    def test_fallback_response(self):
        response = self.assistant.process_command("Olá robô", {"distancia_cm": 50})
        self.assertIsInstance(response, str)
        self.assertTrue(len(response) > 0)


class TestHumanoidRobotController(unittest.TestCase):
    def setUp(self):
        self.controller = HumanoidRobotController(simulation=True)
        # Sobrescreve a tabela q de teste para evitar poluição
        self.controller.agent.storage_path = "test_controller_q.json"

    def tearDown(self):
        if os.path.exists("test_controller_q.json"):
            os.remove("test_controller_q.json")

    def test_discretized_state(self):
        st1 = self.controller.get_discretized_state(10.0, True, (100, 100))
        self.assertEqual(st1, "MUITO_PERTO_COM_ALVO")

        st2 = self.controller.get_discretized_state(150.0, False, (0, 0))
        self.assertEqual(st2, "LONGE_SEM_ALVO")

    def test_compute_reward(self):
        r_collision = self.controller.compute_reward(10.0, "FORWARD", False)
        self.assertEqual(r_collision, -50.0)

        r_grab = self.controller.compute_reward(20.0, "GRAB", True)
        self.assertEqual(r_grab, 30.0)

    def test_autonomous_step(self):
        res = self.controller.run_autonomous_step()
        self.assertIn("state", res)
        self.assertIn("action", res)
        self.assertIn("reward", res)


if __name__ == "__main__":
    unittest.main()
