#!/usr/bin/env python3
"""
Unit Tests for Humanoid Robot System
------------------------------------
Testa o agente Q-Learning, comunicação simulada com Arduino, módulo de visão e integração do robô.
"""

import os
import json
import unittest
from unittest.mock import MagicMock, patch

from humanoid_robot import ArduinoBridge, QLearningAgent, VisionModule, GeminiAgent, HumanoidRobot


class TestQLearningAgent(unittest.TestCase):
    def setUp(self):
        self.test_json = "test_q_table.json"
        if os.path.exists(self.test_json):
            os.remove(self.test_json)
        self.actions = ["FORWARD", "TURN_LEFT", "TURN_RIGHT", "GRAB"]
        self.agent = QLearningAgent(actions=self.actions, filepath=self.test_json, epsilon=0.0)

    def tearDown(self):
        if os.path.exists(self.test_json):
            os.remove(self.test_json)

    def test_state_key_generation(self):
        state1 = {"distance": 10.0, "target_position": "CENTER"}
        key1 = self.agent._get_state_key(state1)
        self.assertEqual(key1, "dist:CLOSE|pos:CENTER")

        state2 = {"distance": 25.0, "target_position": "LEFT"}
        key2 = self.agent._get_state_key(state2)
        self.assertEqual(key2, "dist:MEDIUM|pos:LEFT")

        state3 = {"distance": 50.0, "target_position": "NONE"}
        key3 = self.agent._get_state_key(state3)
        self.assertEqual(key3, "dist:FAR|pos:NONE")

    def test_update_and_persistence(self):
        state = {"distance": 10.0, "target_position": "CENTER"}
        next_state = {"distance": 30.0, "target_position": "NONE"}
        action = "TURN_LEFT"
        reward = 5.0

        # Atualização Q-learning
        self.agent.update(state, action, reward, next_state)

        state_key = self.agent._get_state_key(state)
        q_val = self.agent.get_q_value(state_key, action)
        self.assertGreater(q_val, 0.0)

        # Verificar se salvou em arquivo JSON
        self.assertTrue(os.path.exists(self.test_json))

        # Testar recarregamento
        new_agent = QLearningAgent(actions=self.actions, filepath=self.test_json, epsilon=0.0)
        reloaded_q_val = new_agent.get_q_value(state_key, action)
        self.assertEqual(q_val, reloaded_q_val)


class TestArduinoBridge(unittest.TestCase):
    def test_simulated_bridge(self):
        bridge = ArduinoBridge(port="/invalid/dev/tty", timeout=0.1)
        self.assertTrue(bridge.is_simulated)
        bridge.start_listening()

        # Enviar comandos de ângulo de servo
        bridge.set_servo_angle(0, 45)
        bridge.set_servo_angle(2, 180)
        self.assertEqual(bridge.servo_angles[0], 45)
        self.assertEqual(bridge.servo_angles[2], 180)

        # Ângulos limites (constrain 0 a 180)
        bridge.set_servo_angle(1, 200)
        self.assertEqual(bridge.servo_angles[1], 180)
        bridge.set_servo_angle(1, -50)
        self.assertEqual(bridge.servo_angles[1], 0)

        dist = bridge.get_distance()
        self.assertIsInstance(dist, float)
        bridge.stop()


class TestGeminiAgent(unittest.TestCase):
    def test_local_response_fallback(self):
        gemini = GeminiAgent(api_key="")
        resp = gemini.ask("olhar em volta")
        self.assertIn("Ajustando meu olhar", resp)

        resp2 = gemini.ask("pegar objeto")
        self.assertIn("Iniciando movimento", resp2)


class TestHumanoidRobot(unittest.TestCase):
    def setUp(self):
        self.test_json = "test_robot_q_table.json"
        if os.path.exists(self.test_json):
            os.remove(self.test_json)

    def tearDown(self):
        if os.path.exists(self.test_json):
            os.remove(self.test_json)

    def test_robot_step(self):
        robot = HumanoidRobot(arduino_port="/dev/simulated")
        robot.rl_agent.filepath = self.test_json
        robot.start()

        # Executar 3 passos de tomada de decisão e aprendizado
        for _ in range(3):
            robot.step()

        self.assertTrue(robot.running)
        robot.stop()


if __name__ == "__main__":
    unittest.main()
