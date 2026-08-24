"""
Suíte de testes unitários para a classe HumanoidRobot.
"""

import json
import os
import tempfile
import unittest

from humanoid_robot import HumanoidRobot


class TestHumanoidRobot(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.q_table_file = os.path.join(self.temp_dir.name, "test_q_table.json")
        self.robot = HumanoidRobot(
            port="/dev/ttyUSB0",
            baudrate=115200,
            q_table_path=self.q_table_file,
            mock_hardware=True
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_initialization(self):
        self.assertTrue(self.robot.mock_hardware)
        self.assertTrue(self.robot.serial_connected)
        self.assertEqual(self.robot.last_distance, 100.0)
        self.assertEqual(self.robot.head_pan_angle, 90)

    def test_state_discretization(self):
        state1 = self.robot.get_state(10.0, target_detected=False)
        self.assertEqual(state1, "VERY_CLOSE_NO_TARGET")

        state2 = self.robot.get_state(25.0, target_detected=True)
        self.assertEqual(state2, "CLOSE_TARGET_VISIBLE")

        state3 = self.robot.get_state(50.0, target_detected=False)
        self.assertEqual(state3, "CLEAR_NO_TARGET")

    def test_q_learning_update_and_persistence(self):
        state = "VERY_CLOSE_NO_TARGET"
        action = "BACKWARD"
        reward = 10.0
        next_state = "CLEAR_NO_TARGET"

        # Q inicial deve ser 0.0
        initial_q = self.robot.get_q_value(state, action)
        self.assertEqual(initial_q, 0.0)

        # Atualizar Q
        self.robot.update_q(state, action, reward, next_state)
        new_q = self.robot.get_q_value(state, action)
        self.assertGreater(new_q, 0.0)

        # Verificar se salvou em arquivo JSON
        self.assertTrue(os.path.exists(self.q_table_file))
        with open(self.q_table_file, "r", encoding="utf-8") as f:
            saved_data = json.load(f)
        self.assertIn(state, saved_data)
        self.assertEqual(saved_data[state][action], new_q)

    def test_move_command(self):
        self.assertTrue(self.robot.move("FORWARD"))
        self.assertTrue(self.robot.move("LOOK_LEFT"))
        self.assertEqual(self.robot.head_pan_angle, 120)
        self.assertTrue(self.robot.move("LOOK_RIGHT"))
        self.assertEqual(self.robot.head_pan_angle, 90)
        self.assertFalse(self.robot.move("INVALID_ACTION"))

    def test_reward_calculation(self):
        # Evitar obstáculo muito próximo deve render recompensa positiva
        reward_avoid = self.robot.calculate_reward("VERY_CLOSE_NO_TARGET", "BACKWARD", 10.0)
        self.assertGreater(reward_avoid, 0)

        # Mover para frente perto de obstáculo deve ser penalizado
        reward_crash = self.robot.calculate_reward("VERY_CLOSE_NO_TARGET", "FORWARD", 10.0)
        self.assertLess(reward_crash, 0)

        # Pegar objeto visível deve render recompensa
        reward_grab = self.robot.calculate_reward("CLEAR_TARGET_VISIBLE", "GRAB", 50.0, target_detected=True)
        self.assertGreater(reward_grab, 10.0)

    def test_autonomous_step(self):
        step_result = self.robot.autonomous_step()
        self.assertIn("state", step_result)
        self.assertIn("action", step_result)
        self.assertIn("reward", step_result)
        self.assertIn(step_result["action"], HumanoidRobot.ACTIONS)


if __name__ == "__main__":
    unittest.main()
