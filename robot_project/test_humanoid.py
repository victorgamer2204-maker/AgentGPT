#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Suíte de Testes Unitários para o Robô Humanoide Autônomo
--------------------------------------------------------
Testa as funcionalidades do Q-learning, protocolo de comandos com Arduino,
módulo de visão simulada e inteligência Gemini/offline.
"""

import os
import json
import tempfile
import unittest

from humanoid_robot import (
    QLearningAgent,
    VisionModule,
    GeminiVoiceModule,
    ArduinoBridge,
    HumanoidRobotController,
)


class TestQLearningAgent(unittest.TestCase):
    def setUp(self):
        self.actions = ["WALK_FORWARD", "TURN_LEFT", "TURN_RIGHT", "GRAB_OBJECT"]
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.q_path = os.path.join(self.tmp_dir.name, "test_q_table.json")
        self.agent = QLearningAgent(actions=self.actions, q_table_path=self.q_path)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_state_key_formatting(self):
        state = {"distance_cat": "CLOSE", "object_pos": "CENTER", "holding_object": False}
        key = self.agent._get_state_key(state)
        self.assertEqual(key, "dist:CLOSE|obj:CENTER|hold:False")

    def test_update_and_persistence(self):
        state1 = {"distance_cat": "CLOSE", "object_pos": "CENTER", "holding_object": False}
        state2 = {"distance_cat": "MEDIUM", "object_pos": "CENTER", "holding_object": False}
        action = "WALK_FORWARD"

        # Atualiza o valor Q
        new_q = self.agent.update(state1, action, reward=5.0, next_state=state2)
        self.assertGreater(new_q, 0.0)

        # Salva a Q-table
        save_res = self.agent.save_q_table()
        self.assertTrue(save_res)

        # Carrega em um novo agente
        new_agent = QLearningAgent(actions=self.actions, q_table_path=self.q_path)
        key = self.agent._get_state_key(state1)
        loaded_q = new_agent.get_q_value(key, action)
        self.assertAlmostEqual(new_q, loaded_q)


class TestArduinoBridge(unittest.TestCase):
    def setUp(self):
        # Utiliza modo simulado por padrão sem hardware conectado
        self.bridge = ArduinoBridge(port="/dev/non_existent_port")

    def tearDown(self):
        self.bridge.close()

    def test_simulated_command_and_telemetry(self):
        self.assertTrue(self.bridge.simulated)
        res = self.bridge.send_command(90, 45, 100, 100, 45, 90)
        self.assertTrue(res)

        telemetry = self.bridge.read_telemetry()
        self.assertIn("distance_cm", telemetry)
        self.assertIn("servos", telemetry)
        self.assertEqual(telemetry["servos"], [90, 45, 100, 100, 45, 90])


class TestVisionModule(unittest.TestCase):
    def setUp(self):
        self.vision = VisionModule(camera_index=-1)

    def tearDown(self):
        self.vision.release()

    def test_frame_processing_simulation(self):
        data = self.vision.process_frame()
        self.assertIn("detected", data)
        self.assertIn("position", data)
        self.assertIn("center_x", data)


class TestGeminiVoiceModule(unittest.TestCase):
    def test_offline_fallback(self):
        voice = GeminiVoiceModule(api_key="")
        response = voice.ask("Olá robô")
        self.assertIn("Modo Offline", response)


class TestHumanoidRobotController(unittest.TestCase):
    def setUp(self):
        self.controller = HumanoidRobotController(gemini_api_key="")

    def tearDown(self):
        self.controller.arduino.close()
        self.controller.vision.release()

    def test_autonomous_step_execution(self):
        action, reward = self.controller.run_autonomous_step()
        self.assertIn(action, HumanoidRobotController.ACTIONS)
        self.assertIsInstance(reward, float)


if __name__ == "__main__":
    unittest.main()
