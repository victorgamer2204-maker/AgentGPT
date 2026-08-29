"""
Testes Unitários para o Robô Humanoide Autônomo
Testa os módulos de Q-Learning, Serial Hardware Bridge, Visão Computacional, Gemini Brain e Controller.
"""

import os
import json
import unittest
from unittest.mock import MagicMock, patch

from humanoid_robot import (
    QLearningAgent,
    SerialHardwareBridge,
    ComputerVisionSystem,
    GeminiVoiceBrain,
    HumanoidRobotController
)


class TestQLearningAgent(unittest.TestCase):

    def setUp(self):
        self.test_q_table_path = "test_q_table.json"
        self.actions = ["MOVE_FORWARD", "TURN_LEFT", "GRAB_OBJECT"]
        self.agent = QLearningAgent(
            actions=self.actions,
            q_table_path=self.test_q_table_path
        )

    def tearDown(self):
        if os.path.exists(self.test_q_table_path):
            os.remove(self.test_q_table_path)

    def test_state_key(self):
        state = {"distance": "NEAR", "target_visible": True}
        key = self.agent.get_state_key(state)
        self.assertIn('"distance": "NEAR"', key)
        self.assertIn('"target_visible": true', key)

    def test_update_and_persistence(self):
        state_key = '{"distance": "NEAR"}'
        next_state_key = '{"distance": "FAR"}'
        action = "TURN_LEFT"

        # Valor inicial deve ser 0.0
        self.agent.choose_action(state_key)
        self.assertEqual(self.agent.q_table[state_key][action], 0.0)

        # Atualiza com recompensa +10.0
        self.agent.update(state_key, action, 10.0, next_state_key)
        updated_val = self.agent.q_table[state_key][action]
        self.assertGreater(updated_val, 0.0)

        # Salva e recarrega
        self.agent.save_q_table()
        self.assertTrue(os.path.exists(self.test_q_table_path))

        new_agent = QLearningAgent(
            actions=self.actions,
            q_table_path=self.test_q_table_path
        )
        self.assertAlmostEqual(new_agent.q_table[state_key][action], updated_val)


class TestSerialHardwareBridge(unittest.TestCase):

    def setUp(self):
        self.bridge = SerialHardwareBridge()

    def tearDown(self):
        self.bridge.close()

    def test_simulated_ping(self):
        resp = self.bridge.send_command("PING")
        self.assertEqual(resp, "PONG")

    def test_simulated_distance(self):
        dist = self.bridge.get_distance()
        self.assertIsInstance(dist, int)
        self.assertGreater(dist, 0)

    def test_simulated_servo_command(self):
        resp = self.bridge.send_command("SERVO:3,120")
        self.assertTrue(resp.startswith("ACK:SIMULATED"))


class TestComputerVisionSystem(unittest.TestCase):

    def setUp(self):
        self.vision = ComputerVisionSystem()

    def tearDown(self):
        self.vision.release()

    def test_detect_target(self):
        found, x, y = self.vision.detect_target()
        self.assertIsInstance(found, bool)
        self.assertIsInstance(x, int)
        self.assertIsInstance(y, int)


class TestGeminiVoiceBrain(unittest.TestCase):

    def test_offline_reply(self):
        brain = GeminiVoiceBrain(api_key="")
        reply = brain.talk_and_think("Olá")
        self.assertIn("Resposta simulada", reply)


class TestHumanoidRobotController(unittest.TestCase):

    def setUp(self):
        self.test_q_file = "test_robot_q.json"
        self.controller = HumanoidRobotController()
        self.controller.rl_agent.q_table_path = self.test_q_file

    def tearDown(self):
        self.controller.shutdown()
        if os.path.exists(self.test_q_file):
            os.remove(self.test_q_file)

    def test_step_execution(self):
        # Executa um ciclo completo do robô
        self.controller.step()
        self.assertGreater(len(self.controller.rl_agent.q_table), 0)

    def test_interact_with_user(self):
        response = self.controller.interact_with_user("Como você está?")
        self.assertIsInstance(response, str)


if __name__ == "__main__":
    unittest.main()
