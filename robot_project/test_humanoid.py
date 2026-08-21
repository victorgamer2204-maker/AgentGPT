"""
test_humanoid.py
Suíte de Testes Unitários para o Robô Humanoide Autônomo.
"""

import os
import json
import unittest
import numpy as np

from robot_project.humanoid_robot import (
    ArduinoBridge,
    VisualSystem,
    ReinforcementLearningAgent,
    GeminiVoiceAssistant,
    HumanoidRobotController
)


class TestArduinoBridge(unittest.TestCase):
    def setUp(self):
        self.bridge = ArduinoBridge(mock=True)

    def test_ping_pong(self):
        res = self.bridge.send_command("PING")
        self.assertEqual(res, "PONG")

    def test_read_distance(self):
        self.bridge.simulated_distance = 42.5
        dist = self.bridge.read_distance()
        self.assertEqual(dist, 42.0)

    def test_move_servo(self):
        res = self.bridge.move_servo(0, 120)
        self.assertEqual(res, "ACK:MOVE:0:120")
        self.assertEqual(self.bridge.simulated_angles[0], 120)

    def test_move_servo_clamping(self):
        self.bridge.move_servo(1, 200)
        self.assertEqual(self.bridge.simulated_angles[1], 180)
        self.bridge.move_servo(1, -50)
        self.assertEqual(self.bridge.simulated_angles[1], 0)

    def test_set_all_servos(self):
        res = self.bridge.set_all_servos(100, 80, 120, 60, 90)
        self.assertEqual(res, "ACK:ALL")
        self.assertEqual(self.bridge.simulated_angles, [100, 80, 120, 60, 90])


class TestVisualSystem(unittest.TestCase):
    def setUp(self):
        self.vision = VisualSystem(frame_width=640, frame_height=480)

    def test_calculate_tracking_angles_centered(self):
        # Caixa delimitadora exatamente no centro do frame (320, 240)
        # x=270, y=190, w=100, h=100 -> centro x=320, y=240
        pan, tilt = self.vision.calculate_tracking_angles((270, 190, 100, 100), current_pan=90, current_tilt=90)
        self.assertEqual(pan, 90)
        self.assertEqual(tilt, 90)

    def test_calculate_tracking_angles_off_center(self):
        # Objeto à esquerda do centro (x=100) -> pan deve aumentar para virar à esquerda
        pan, tilt = self.vision.calculate_tracking_angles((50, 190, 100, 100), current_pan=90, current_tilt=90)
        self.assertGreater(pan, 90)


class TestReinforcementLearningAgent(unittest.TestCase):
    def setUp(self):
        self.test_json = "test_q_table.json"
        if os.path.exists(self.test_json):
            os.remove(self.test_json)
        self.agent = ReinforcementLearningAgent(storage_path=self.test_json, epsilon=0.0)

    def tearDown(self):
        if os.path.exists(self.test_json):
            os.remove(self.test_json)

    def test_choose_action_greedy(self):
        state = "TEST_STATE"
        self.agent.q_table[state] = {
            "MOVE_FORWARD": 0.1,
            "TURN_LEFT": 0.9,
            "TURN_RIGHT": 0.2,
            "LOOK_AROUND": 0.0,
            "GRAB_OBJECT": 0.5
        }
        action = self.agent.choose_action(state)
        self.assertEqual(action, "TURN_LEFT")

    def test_update_q_and_persistence(self):
        state = "STATE_1"
        action = "MOVE_FORWARD"
        reward = 10.0
        next_state = "STATE_2"

        self.agent.update_q(state, action, reward, next_state)
        q_val = self.agent.get_q_value(state, action)
        self.assertGreater(q_val, 0.0)

        # Verifica arquivo persistido
        self.assertTrue(os.path.exists(self.test_json))
        with open(self.test_json, "r") as f:
            data = json.load(f)
        self.assertIn(state, data)


class TestGeminiVoiceAssistant(unittest.TestCase):
    def test_gemini_no_key(self):
        assistant = GeminiVoiceAssistant(api_key="")
        res = assistant.ask_gemini("Olá")
        self.assertIn("não configurada", res)


class TestHumanoidRobotController(unittest.TestCase):
    def setUp(self):
        self.test_q_json = "test_robot_q.json"
        if os.path.exists(self.test_q_json):
            os.remove(self.test_q_json)
        self.robot = HumanoidRobotController(q_table_path=self.test_q_json, mock=True)

    def tearDown(self):
        if os.path.exists(self.test_q_json):
            os.remove(self.test_q_json)

    def test_categorize_distance(self):
        self.assertEqual(self.robot.categorize_distance(10.0), "PERIGO_MUITO_PERTO")
        self.assertEqual(self.robot.categorize_distance(25.0), "PERTO")
        self.assertEqual(self.robot.categorize_distance(50.0), "MEDIO")
        self.assertEqual(self.robot.categorize_distance(100.0), "LIVRE")

    def test_categorize_target_position(self):
        self.assertEqual(self.robot.categorize_target_position(None), "SEM_ALVO")
        self.assertEqual(self.robot.categorize_target_position((50, 100, 50, 50)), "ESQUERDA")
        self.assertEqual(self.robot.categorize_target_position((290, 100, 60, 60)), "CENTRO")
        self.assertEqual(self.robot.categorize_target_position((500, 100, 50, 50)), "DIREITA")

    def test_compute_reward(self):
        # Punição por perigo próximo
        r_danger = self.robot.compute_reward(10.0, "MOVE_FORWARD", "SEM_ALVO")
        self.assertLess(r_danger, 0)

        # Recompensa por avanço livre
        r_free = self.robot.compute_reward(100.0, "MOVE_FORWARD", "SEM_ALVO")
        self.assertGreater(r_free, 0)

        # Recompensa por pega com alvo no centro
        r_grab = self.robot.compute_reward(100.0, "GRAB_OBJECT", "CENTRO")
        self.assertGreaterEqual(r_grab, 15.0)

    def test_step_execution(self):
        res = self.robot.step()
        self.assertIn("state", res)
        self.assertIn("action", res)
        self.assertIn("reward", res)
        self.assertIn("next_state", res)


if __name__ == "__main__":
    unittest.main()
