"""
Unit tests for Humanoid Robot Controller modules.
"""

import os
import tempfile
import unittest
from humanoid_robot import (
    MockSerial,
    ArduinoBridge,
    QLearningAgent,
    VisionModule,
    GeminiVoiceBrain,
    HumanoidRobotController
)


class TestArduinoBridge(unittest.TestCase):
    def setUp(self):
        self.bridge = ArduinoBridge(use_mock=True)

    def test_read_distance_mock(self):
        dist = self.bridge.read_distance()
        self.assertEqual(dist, 45.0)

    def test_set_servo(self):
        resp = self.bridge.set_servo(ArduinoBridge.PIN_HEAD_PAN, 120)
        self.assertIn("ACK SET PIN 3 -> 120", resp)

    def test_set_pose(self):
        resp = self.bridge.set_pose(90, 90, 100, 100, 45, 90)
        self.assertEqual(resp, "ACK POSE APPLIED")
        self.assertEqual(self.bridge.current_pose, [90, 90, 100, 100, 45, 90])

    def tearDown(self):
        self.bridge.close()


class TestQLearningAgent(unittest.TestCase):
    def setUp(self):
        self.temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".json")
        self.temp_file.close()
        self.actions = ["AVANCAR", "RECUAR", "PEGAR", "DESVIAR"]
        self.agent = QLearningAgent(actions=self.actions, filepath=self.temp_file.name)

    def test_choose_action(self):
        action = self.agent.choose_action(("LIVRE", False))
        self.assertIn(action, self.actions)

    def test_update_and_persistence(self):
        state = ("LIVRE", False)
        action = "AVANCAR"
        reward = 10.0
        next_state = ("MEDIO", False)

        self.agent.update(state, action, reward, next_state)
        q_val = self.agent.get_q_value(self.agent._get_state_key(state), action)
        self.assertGreater(q_val, 0.0)

        # Re-inicializa agente para testar carregamento de arquivo
        new_agent = QLearningAgent(actions=self.actions, filepath=self.temp_file.name)
        new_q_val = new_agent.get_q_value(new_agent._get_state_key(state), action)
        self.assertEqual(q_val, new_q_val)

    def tearDown(self):
        if os.path.exists(self.temp_file.name):
            os.remove(self.temp_file.name)


class TestVisionModule(unittest.TestCase):
    def setUp(self):
        self.vision = VisionModule()

    def test_compute_head_tracking_angles(self):
        # Target na direita e abaixo do centro (400, 300) para tela (320, 240)
        target = (200, 150)
        frame_size = (320, 240)
        pan, tilt = self.vision.compute_head_tracking_angles(target, frame_size, current_pan=90, current_tilt=90)

        # Como target_x (200) > center_x (160), err_x > 0, pan diminui
        self.assertLess(pan, 90)
        # Como target_y (150) > center_y (120), err_y > 0, tilt aumenta
        self.assertGreater(tilt, 90)


class TestHumanoidRobotController(unittest.TestCase):
    def setUp(self):
        self.temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".json")
        self.temp_file.close()
        self.controller = HumanoidRobotController(use_mock=True)
        self.controller.rl_agent.filepath = self.temp_file.name

    def test_discretized_state(self):
        state1 = self.controller.get_discretized_state(10.0, True)
        self.assertEqual(state1, ("MUITO_PERTO", True))

        state2 = self.controller.get_discretized_state(35.0, False)
        self.assertEqual(state2, ("MEDIO", False))

        state3 = self.controller.get_discretized_state(80.0, False)
        self.assertEqual(state3, ("LIVRE", False))

    def test_calculate_reward(self):
        reward_danger = self.controller.calculate_reward(10.0, "AVANCAR")
        self.assertEqual(reward_danger, -10.0)

        reward_evade = self.controller.calculate_reward(10.0, "DESVIAR")
        self.assertEqual(reward_evade, 5.0)

        reward_grab = self.controller.calculate_reward(25.0, "PEGAR")
        self.assertEqual(reward_grab, 10.0)

    def test_step_cycle(self):
        res = self.controller.step(user_input="Oi")
        self.assertIn("distance", res)
        self.assertIn("action", res)
        self.assertIn("reward", res)
        self.assertIn("speech_response", res)

    def tearDown(self):
        if os.path.exists(self.temp_file.name):
            os.remove(self.temp_file.name)
        self.controller.arduino.close()


if __name__ == "__main__":
    unittest.main()
