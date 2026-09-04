#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import json
import unittest
import tempfile
from humanoid_robot import (
    QLearningAgent,
    SerialRobotBridge,
    ComputerVisionModule,
    GeminiVoiceBrain,
    HumanoidRobotController
)


class TestHumanoidRobot(unittest.TestCase):

    def setUp(self):
        # Arquivo temporário para testar persistência da Q-table
        self.temp_dir = tempfile.TemporaryDirectory()
        self.q_file = os.path.join(self.temp_dir.name, "test_q_table.json")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_q_learning_agent_persistence(self):
        """Testa aprendizado por reforço e salvamento/carregamento da tabela Q."""
        agent = QLearningAgent(storage_file=self.q_file, epsilon=0.0)
        state1 = {"distance": "NEAR", "object_detected": False}
        state2 = {"distance": "CLEAR", "object_detected": False}

        # Inicialmente a tabela deve estar vazia ou não conter o estado
        action = agent.choose_action(state1, explore=False)
        self.assertIn(action, agent.actions)

        # Treina o agente com recompensa
        agent.learn(state1, "turn_left", 10.0, state2)
        self.assertTrue(os.path.exists(self.q_file))

        # Re-carrega em uma nova instância para verificar a memória persistente
        new_agent = QLearningAgent(storage_file=self.q_file, epsilon=0.0)
        state1_key = agent._get_state_key(state1)
        self.assertIn(state1_key, new_agent.q_table)
        self.assertGreater(new_agent.q_table[state1_key]["turn_left"], 0.0)

    def test_serial_robot_bridge_mock(self):
        """Testa o comportamento mock do envio de comandos serial e leitura de ultrassom."""
        bridge = SerialRobotBridge(mock=True)
        resp_servo = bridge.move_servo(3, 90)
        self.assertEqual(resp_servo, "OK:SIMULATED")

        dist = bridge.read_distance()
        self.assertIsInstance(dist, (int, float))
        self.assertGreaterEqual(dist, 0)

    def test_computer_vision_module_mock(self):
        """Testa módulo de visão em modo mock."""
        vision = ComputerVisionModule(mock=True)
        info = vision.detect_objects()
        self.assertIn("object_detected", info)
        self.assertIn("center_x", info)
        self.assertIn("center_y", info)

    def test_gemini_voice_brain_mock(self):
        """Testa a integração mock do cérebro Gemini."""
        brain = GeminiVoiceBrain(api_key="")
        response = brain.process_voice_and_think("Olá robô!", context="Livre")
        self.assertIn("Robô Humanoide Simulado", response)

    def test_humanoid_controller_step(self):
        """Testa o ciclo completo de controle do robô."""
        controller = HumanoidRobotController(mock_hardware=True)
        controller.rl_agent.storage_file = self.q_file

        state, action, reward, next_state = controller.step()
        self.assertIn("distance", state)
        self.assertIn(action, controller.rl_agent.actions)
        self.assertIsInstance(reward, float)
        self.assertIn("distance", next_state)


if __name__ == "__main__":
    unittest.main()
