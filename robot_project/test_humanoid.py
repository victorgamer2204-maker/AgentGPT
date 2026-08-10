#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
test_humanoid.py - Suíte de testes unitários para o Robô Humanoide Autônomo.
Cobre funcionalidades de tomada de decisão (Q-learning), comunicação serial simulada,
cálculo de recompensas e persistência de dados.
"""

import os
import unittest
import json
import shutil
from humanoid_robot import RobotQLearning, RobotSerialBridge, RobotCognitiveAI, AutonomousHumanoidRobot


class TestRobotQLearning(unittest.TestCase):
    def setUp(self):
        # Define um arquivo temporário de teste para a Q-table
        self.test_db_path = "test_q_table_temp.json"
        if os.path.exists(self.test_db_path):
            os.remove(self.test_db_path)
        self.brain = RobotQLearning(storage_path=self.test_db_path)

    def tearDown(self):
        # Limpa o arquivo temporário de testes
        if os.path.exists(self.test_db_path):
            os.remove(self.test_db_path)

    def test_get_state_key(self):
        """Testa a geração correta das chaves de estado de sensores discretizados."""
        # Distância próxima sem obstáculo visual e sem objeto
        state1 = self.brain.get_state_key(10, False, False)
        self.assertEqual(state1, "PERTO_LIVRE_CAM_NO_OBJ")

        # Distância média com obstáculo visual e sem objeto
        state2 = self.brain.get_state_key(30, True, False)
        self.assertEqual(state2, "MEDIO_OBS_CAM_NO_OBJ")

        # Distância longa sem obstáculo visual e com objeto para pegar
        state3 = self.brain.get_state_key(100, False, True)
        self.assertEqual(state3, "LONGE_LIVRE_CAM_OBJ_FOUND")

    def test_q_table_initialization(self):
        """Verifica se os valores Q de um novo estado começam todos zerados (0.0)."""
        state = "PERTO_OBS_CAM_NO_OBJ"
        q_values = self.brain.get_q_values(state)

        # Todas as ações possíveis devem estar na tabela Q para este estado
        for action in self.brain.actions:
            self.assertIn(action, q_values)
            self.assertEqual(q_values[action], 0.0)

    def test_choose_action(self):
        """Testa se a escolha de ação retorna uma ação válida dentro das possíveis."""
        state = "MEDIO_LIVRE_CAM_NO_OBJ"
        action = self.brain.choose_action(state)
        self.assertIn(action, self.brain.actions)

    def test_update_q_value_and_persistence(self):
        """Verifica a atualização de um valor Q e a persistência em arquivo JSON."""
        state = "LONGE_LIVRE_CAM_NO_OBJ"
        action = "AVANCAR"
        reward = 10
        next_state = "MEDIO_LIVRE_CAM_NO_OBJ"

        # Aplica a atualização de Q-learning
        self.brain.update_q_value(state, action, reward, next_state)

        # Lê o valor atualizado da Q-table em memória
        updated_q = self.brain.get_q_values(state)[action]
        self.assertGreater(updated_q, 0.0)

        # Verifica se o arquivo JSON foi criado e contém a chave gravada corretamente
        self.assertTrue(os.path.exists(self.test_db_path))
        with open(self.test_db_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            self.assertIn(state, data)
            self.assertIn(action, data[state])
            self.assertEqual(data[state][action], updated_q)


class TestRobotSerialBridge(unittest.TestCase):
    def setUp(self):
        self.serial = RobotSerialBridge()

    def test_mock_initial_state(self):
        """Garante que o estado inicial simulado (Mock) esteja configurado perfeitamente."""
        self.assertTrue(self.serial.mock_mode)
        self.assertEqual(self.serial.mock_distance, 50)
        self.assertEqual(self.serial.mock_servos["OLHAR"], 90)

    def test_send_command_ping(self):
        """Verifica a resposta simulada para o comando PING."""
        self.serial.mock_distance = 25
        response = self.serial.send_command("PING")
        self.assertEqual(response, "DISTANCE:25")

    def test_send_command_look(self):
        """Verifica se o comando de olhar altera o servo correspondente."""
        response = self.serial.send_command("LOOK,120")
        self.assertEqual(response, "OK:LOOK=120")
        self.assertEqual(self.serial.mock_servos["OLHAR"], 120)

    def test_send_command_move(self):
        """Testa o comando de movimento das pernas."""
        response = self.serial.send_command("MOVE,100,80")
        self.assertEqual(response, "OK:MOVE=100,80")
        self.assertEqual(self.serial.mock_servos["PERNA_ESQ"], 100)
        self.assertEqual(self.serial.mock_servos["PERNA_DIR"], 80)

    def test_send_command_state(self):
        """Testa se o comando STATE retorna a string formatada correta do estado do Arduino."""
        self.serial.mock_distance = 15
        self.serial.mock_servos["OLHAR"] = 60
        response = self.serial.send_command("STATE")
        self.assertIn("STATE:DIST=15;", response)
        self.assertIn(";OLHAR=60;", response)


class TestAutonomousHumanoidRobot(unittest.TestCase):
    def setUp(self):
        self.test_db_path = "test_q_table_robot_temp.json"
        if os.path.exists(self.test_db_path):
            os.remove(self.test_db_path)

        self.robot = AutonomousHumanoidRobot()
        # Sobrescreve banco de dados de persistência do robô para os testes
        self.robot.brain = RobotQLearning(storage_path=self.test_db_path)

    def tearDown(self):
         if os.path.exists(self.test_db_path):
            os.remove(self.test_db_path)

    def test_calculate_reward_obstacle_avoidance(self):
        """Verifica a lógica de recompensas para o comportamento de fuga de colisão."""
        # Estado perto com obstáculo na câmera -> Ação de desviar/girar deve ser premiada positivamente
        state_danger = "PERTO_OBS_CAM_NO_OBJ"
        next_state_safe = "LONGE_LIVRE_CAM_NO_OBJ"

        reward_turn = self.robot.calculate_reward(state_danger, "GIRAR_ESQ", next_state_safe)
        reward_forward = self.robot.calculate_reward(state_danger, "AVANCAR", state_danger)

        # Fugir do obstáculo deve ter recompensa maior que continuar batendo de frente
        self.assertGreater(reward_turn, reward_forward)

    def test_calculate_reward_object_grabbing(self):
        """Verifica a recompensa de conseguir pegar um objeto de interesse."""
        state_obj = "LONGE_LIVRE_CAM_OBJ_FOUND"
        next_state = "LONGE_LIVRE_CAM_NO_OBJ"

        reward_grab = self.robot.calculate_reward(state_obj, "PEGAR", next_state)
        reward_stop = self.robot.calculate_reward(state_obj, "PARAR", state_obj)

        # Ação PEGAR deve ser fortemente recompensada quando um objeto está visível
        self.assertGreater(reward_grab, 0)
        self.assertGreater(reward_grab, reward_stop)

    def test_update_cycle_step(self):
        """Executa um ciclo único completo do loop autônomo de controle e valida os resultados."""
        self.assertEqual(self.robot.total_steps, 0)
        self.robot.update_cycle()

        # Garante que um passo do ciclo rodou, registrou steps, atualizou histórico e tomou ações
        self.assertEqual(self.robot.total_steps, 1)
        self.assertEqual(len(self.robot.rewards_history), 1)
        self.assertIn(self.robot.last_action, self.robot.brain.actions)


if __name__ == "__main__":
    unittest.main()
