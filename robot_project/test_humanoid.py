#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Testes Unitários para o Robô Humanoide Autônomo
-----------------------------------------------
Testa todos os módulos principais:
 - QLearningAgent (Reinforcement Learning & Persistência JSON)
 - SerialBridge (Comunicação Serial Arduino)
 - VisionProcessor (Visão Computacional OpenCV)
 - GeminiBrain (Inteligência Gemini)
 - HumanoidRobot (Integração e Decisão Autônoma)
"""

import os
import json
import unittest
import numpy as np
from humanoid_robot import (
    QLearningAgent,
    SerialBridge,
    VisionProcessor,
    GeminiBrain,
    HumanoidRobot
)


class TestQLearningAgent(unittest.TestCase):
    def setUp(self):
        self.q_file = "test_q_table.json"
        self.mem_file = "test_memory.json"
        self.agent = QLearningAgent(q_table_file=self.q_file, memory_file=self.mem_file)

    def tearDown(self):
        if os.path.exists(self.q_file):
            os.remove(self.q_file)
        if os.path.exists(self.mem_file):
            os.remove(self.mem_file)

    def test_state_key_discretization(self):
        s1 = self.agent.get_state_key(10, "centro", 90)
        self.assertEqual(s1, "D:PERIGO|OBJ:CENTRO|PAN:CENTRO")

        s2 = self.agent.get_state_key(25, "esquerda", 45)
        self.assertEqual(s2, "D:PROXIMO|OBJ:ESQUERDA|PAN:ESQUERDA")

        s3 = self.agent.get_state_key(50, "direita", 150)
        self.assertEqual(s3, "D:SEGURO|OBJ:DIREITA|PAN:DIREITA")

    def test_choose_action(self):
        action = self.agent.choose_action("D:SEGURO|OBJ:CENTRO|PAN:CENTRO")
        self.assertIn(action, self.agent.actions)

    def test_learning_and_persistence(self):
        state = "D:SEGURO|OBJ:NENHUM|PAN:CENTRO"
        next_state = "D:SEGURO|OBJ:CENTRO|PAN:CENTRO"
        action = "MOVE_FORWARD"
        reward = 10.0

        self.agent.learn(state, action, reward, next_state)

        # Verificar se salvou nos arquivos JSON
        self.assertTrue(os.path.exists(self.q_file))
        self.assertTrue(os.path.exists(self.mem_file))

        with open(self.q_file, 'r') as f:
            q_data = json.load(f)
            self.assertIn(state, q_data)
            self.assertGreater(q_data[state][action], 0.0)

        # Testar recarregamento de novo agente
        new_agent = QLearningAgent(q_table_file=self.q_file, memory_file=self.mem_file)
        self.assertIn(state, new_agent.q_table)


class TestSerialBridge(unittest.TestCase):
    def setUp(self):
        self.bridge = SerialBridge(simulated=True)

    def test_send_command_simulated(self):
        res = self.bridge.send_command("MOVE:FORWARD")
        self.assertEqual(res.get("status"), "OK")

    def test_read_telemetry_simulated(self):
        telemetry = self.bridge.read_telemetry()
        self.assertIn("distance_cm", telemetry)
        self.assertGreaterEqual(telemetry["distance_cm"], 0)


class TestVisionProcessor(unittest.TestCase):
    def setUp(self):
        self.vision = VisionProcessor(simulated=True)

    def test_process_frame_simulated(self):
        res = self.vision.process_frame()
        self.assertIn("object_detected", res)
        self.assertIn("position", res)

    def test_process_synthetic_frame(self):
        # Criar imagem sintética 100x100 BGR com objeto vermelho no centro
        synthetic_img = np.zeros((100, 300, 3), dtype=np.uint8)
        # Pintar bloco vermelho no meio (130 a 170 X)
        synthetic_img[:, 130:170] = (0, 0, 255) # Red em BGR

        real_vision = VisionProcessor(simulated=False)
        res = real_vision.process_frame(frame=synthetic_img)
        self.assertTrue(res["object_detected"])
        self.assertEqual(res["position"], "CENTRO")


class TestGeminiBrain(unittest.TestCase):
    def setUp(self):
        self.brain = GeminiBrain(api_key=None)

    def test_offline_query(self):
        res = self.brain.query("Olá")
        self.assertIn("[Gemini Offline]", res)


class TestHumanoidRobot(unittest.TestCase):
    def setUp(self):
        self.robot = HumanoidRobot(simulated=True)

    def test_calculate_reward_danger(self):
        telemetry = {"distance_cm": 10.0}
        vision = {"position": "NENHUM"}
        reward = self.robot.calculate_reward("S1", "MOVE_FORWARD", "S2", telemetry, vision)
        self.assertEqual(reward, -100.0)

    def test_calculate_reward_grab(self):
        telemetry = {"distance_cm": 20.0}
        vision = {"position": "CENTRO"}
        reward = self.robot.calculate_reward("S1", "GRAB_OBJECT", "S2", telemetry, vision)
        self.assertEqual(reward, 50.0)

    def test_step_execution(self):
        step_res = self.robot.step()
        self.assertIn("state", step_res)
        self.assertIn("action", step_res)
        self.assertIn("reward", step_res)

    def test_autonomous_loop(self):
        history = self.robot.run_autonomous_loop(iterations=2)
        self.assertEqual(len(history), 2)


if __name__ == "__main__":
    unittest.main()
