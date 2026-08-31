#!/usr/bin/env python3
"""
Unit tests for Humanoid Robot Controller & Modules
"""

import os
import unittest
import tempfile
from robot_project.humanoid_robot import (
    ArduinoBridge,
    PersistentMemory,
    QLearningAgent,
    VisionSystem,
    GeminiVoiceAssistant,
    HumanoidRobotController
)


class TestHumanoidRobot(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.memory_file = os.path.join(self.temp_dir.name, "test_memory.json")
        self.q_table_file = os.path.join(self.temp_dir.name, "test_q_table.json")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_arduino_bridge_mock(self):
        bridge = ArduinoBridge(mock=True)
        resp_ping = bridge.send_command("PING")
        self.assertEqual(resp_ping, "PONG")

        resp_move = bridge.send_command("MOVE:WALK_FWD")
        self.assertEqual(resp_move, "ACK:WALK_FWD")

        dist = bridge.update_sensors()
        self.assertIsInstance(dist, float)
        bridge.close()

    def test_persistent_memory(self):
        memory = PersistentMemory(filepath=self.memory_file)
        memory.set_fact("robot_color", "blue")
        self.assertEqual(memory.get_fact("robot_color"), "blue")

        memory.log_interaction("Oi", "Olá!")
        self.assertEqual(len(memory.data["interaction_history"]), 1)
        self.assertEqual(memory.data["interaction_history"][0]["user"], "Oi")

        # Reload check
        memory2 = PersistentMemory(filepath=self.memory_file)
        self.assertEqual(memory2.get_fact("robot_color"), "blue")
        self.assertEqual(len(memory2.data["interaction_history"]), 1)

    def test_q_learning_agent(self):
        actions = ["WALK_FWD", "TURN_LEFT", "GRAB_OBJECT"]
        agent = QLearningAgent(actions=actions, q_table_file=self.q_table_file, epsilon=0.0)

        state_1 = "OBSTACLE_VERY_CLOSE_NO_TARGET"
        state_2 = "PATH_CLEAR_NO_TARGET"

        # Initially all values 0.0
        action_chosen = agent.choose_action(state_1)
        self.assertIn(action_chosen, actions)

        # Learn reward for TURN_LEFT in state_1
        agent.learn(state_1, "TURN_LEFT", reward=10.0, next_state_str=state_2)
        q_vals = agent._get_q_values(state_1)
        self.assertGreater(q_vals["TURN_LEFT"], 0.0)

        # With epsilon=0.0 (exploitation), TURN_LEFT should be chosen
        best_action = agent.choose_action(state_1)
        self.assertEqual(best_action, "TURN_LEFT")

        # Persistence check
        self.assertTrue(os.path.exists(self.q_table_file))
        agent2 = QLearningAgent(actions=actions, q_table_file=self.q_table_file)
        self.assertGreater(agent2._get_q_values(state_1)["TURN_LEFT"], 0.0)

    def test_vision_system_fallback(self):
        vision = VisionSystem()
        result = vision.capture_and_detect_target()
        self.assertIn("detected", result)
        self.assertIn("center_x", result)
        vision.release()

    def test_gemini_assistant_offline(self):
        assistant = GeminiVoiceAssistant(api_key=None)
        response = assistant.generate_response("Como você funciona?")
        self.assertIn("[Modo Offline]", response)

    def test_robot_controller_autonomous_step(self):
        controller = HumanoidRobotController(mock_serial=True)
        controller.memory = PersistentMemory(filepath=self.memory_file)
        controller.agent = QLearningAgent(
            actions=controller.actions,
            q_table_file=self.q_table_file,
            epsilon=0.5
        )

        controller.run_autonomous_step()
        self.assertTrue(os.path.exists(self.q_table_file))
        controller.cleanup()


if __name__ == "__main__":
    unittest.main()
