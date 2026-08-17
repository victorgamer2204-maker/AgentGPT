#!/usr/bin/env python3
"""
Testes Unitários para o Projeto de Robô Humanoide Autônomo
-----------------------------------------------------------
Testa todos os módulos em `humanoid_robot.py`:
- ArduinoController (Comunicação Serial USB / Protocolo de servomotores)
- VisionSystem (Detecção de Rostos e Alvos com OpenCV)
- PersistentMemory (Armazenamento e Histórico)
- GeminiVoiceAssistant (Respostas e Fallback Offline)
- RLAgent (Equação Q-learning, Seleção de Ações e Persistência)
- HumanoidRobotController (Loop Autônomo)
"""

import os
import sys
import json
import unittest
import tempfile
import shutil

# Adiciona o diretório do projeto ao PATH
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from humanoid_robot import (
    ArduinoController,
    VisionSystem,
    PersistentMemory,
    GeminiVoiceAssistant,
    RLAgent,
    HumanoidRobotController
)


class TestArduinoController(unittest.TestCase):
    def setUp(self):
        self.arduino = ArduinoController(mock=True)

    def test_send_command_mock(self):
        resp = self.arduino.send_command("LOOK:90,90")
        self.assertEqual(resp, "OK:MOCK")

    def test_get_distance_mock(self):
        dist = self.arduino.get_distance()
        self.assertEqual(dist, 999.0)

    def test_servo_helper_methods(self):
        self.assertEqual(self.arduino.set_head(45, 90), "OK:MOCK")
        self.assertEqual(self.arduino.set_arms(100, 100), "OK:MOCK")
        self.assertEqual(self.arduino.set_movement(80, 100), "OK:MOCK")
        self.assertEqual(self.arduino.home(), "OK:MOCK")


class TestVisionSystem(unittest.TestCase):
    def setUp(self):
        self.vision = VisionSystem(mock=True)

    def test_capture_frame_mock(self):
        frame = self.vision.capture_frame()
        self.assertIsNotNone(frame)

    def test_detect_face_mock(self):
        face_info = self.vision.detect_face()
        self.assertTrue(face_info["detected"])
        self.assertIn("offset_x", face_info)
        self.assertIn("offset_y", face_info)

    def test_detect_target_object_mock(self):
        target_info = self.vision.detect_target_object()
        self.assertTrue(target_info["detected"])
        self.assertIn("ready_to_grab", target_info)


class TestPersistentMemory(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.memory_path = os.path.join(self.test_dir, "test_memory.json")
        self.memory = PersistentMemory(filepath=self.memory_path)

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_add_fact_and_persistence(self):
        self.memory.add_fact("O criador prefere o robô andando devagar.")
        self.assertIn("O criador prefere o robô andando devagar.", self.memory.memory_data["learned_facts"])

        # Reload memory from file
        new_memory = PersistentMemory(filepath=self.memory_path)
        self.assertIn("O criador prefere o robô andando devagar.", new_memory.memory_data["learned_facts"])

    def test_add_conversation(self):
        self.memory.add_conversation("user", "Olá robô!")
        self.assertEqual(len(self.memory.memory_data["conversation_history"]), 1)
        self.assertEqual(self.memory.memory_data["conversation_history"][0]["text"], "Olá robô!")


class TestGeminiVoiceAssistant(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.memory_path = os.path.join(self.test_dir, "test_memory.json")
        self.memory = PersistentMemory(filepath=self.memory_path)
        self.assistant = GeminiVoiceAssistant(api_key="", memory=self.memory)

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_offline_fallback(self):
        response = self.assistant.generate_response("Olá robô")
        self.assertIn("Olá!", response)

        response_grab = self.assistant.generate_response("pegar o objeto")
        self.assertIn("garra", response_grab)


class TestRLAgent(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.q_path = os.path.join(self.test_dir, "test_q_table.json")
        self.agent = RLAgent(filepath=self.q_path)

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_state_key_generation(self):
        key = self.agent.get_state_key(distance=10.0, target_detected=True, face_detected=False)
        self.assertEqual(key, "CRITICAL_NEAR_TARGET_YES_FACE_NO")

    def test_choose_action(self):
        state = "FAR_TARGET_NO_FACE_NO"
        action = self.agent.choose_action(state)
        self.assertIn(action, self.agent.actions)

    def test_q_value_update_and_persistence(self):
        state = "CRITICAL_NEAR_TARGET_NO_FACE_NO"
        action = "TURN_LEFT"
        reward = 10.0
        next_state = "FAR_TARGET_NO_FACE_NO"

        initial_q = self.agent.q_table.get(state, {}).get(action, 0.0)
        self.agent.update_q_value(state, action, reward, next_state)
        updated_q = self.agent.q_table[state][action]

        self.assertGreater(updated_q, initial_q)

        # Reload Q-table from file
        new_agent = RLAgent(filepath=self.q_path)
        self.assertEqual(new_agent.q_table[state][action], updated_q)

    def test_compute_reward(self):
        reward_avoid = self.agent.compute_reward(distance=10.0, target_detected=False, action_taken="TURN_LEFT")
        self.assertEqual(reward_avoid, 10.0)

        reward_crash = self.agent.compute_reward(distance=10.0, target_detected=False, action_taken="FORWARD")
        self.assertEqual(reward_crash, -20.0)

        reward_grab = self.agent.compute_reward(distance=50.0, target_detected=True, action_taken="GRAB")
        self.assertEqual(reward_grab, 25.0)  # 25.0 for GRAB when target is detected


class TestHumanoidRobotController(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.controller = HumanoidRobotController(mock=True)

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_run_autonomous_step(self):
        step_result = self.controller.run_autonomous_step()
        self.assertIn("state", step_result)
        self.assertIn("action", step_result)
        self.assertIn("reward", step_result)
        self.assertIn("next_state", step_result)


if __name__ == "__main__":
    unittest.main()
