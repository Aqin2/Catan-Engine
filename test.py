#worlds worst test cases

import unittest
from pettingzoo.test import api_test
from copy import deepcopy
from caten_env import CatanEnv
import json
import enum
from actions import *
import filecmp
from game import *
import time

class TestCatanEnv(unittest.TestCase):
    def test_api(self):
        api_test(CatanEnv(['a_0', 'b_1', 'c_2', 'd_3']), verbose_progress=True)
    
    def test_action_mask(self):
        env = CatanEnv(['a_0', 'b_1', 'c_2', 'd_3'])
        env.reset(seed=None)
        i = 0
        for agent in env.agent_iter():
            i += 1
            if i >= 10000:
                print('warning: took very long')
                break
            obs, rew, term, trunc, info = env.last()
            if term or trunc:
                break
            
            action_mask = env.game.get_action_mask()
            legal = env.action_space(agent).sample(action_mask)
            env.step(legal)
        

    def test_deterministic(self):
        i = 0

        env = CatanEnv(['a_0', 'b_1', 'c_2', 'd_3'])
        seed = time.time_ns()
        env.reset(seed=seed)

        actions = []

        for agent in env.agent_iter():
            if i >= 1000:
                break
            i += 1

            obs, rew, term, trunc, info = env.last()
            if term or trunc:
                break
            
            action_mask = env.game.get_action_mask()

            legal = env.action_space(agent).sample(action_mask)
            env.step(legal)

        state_1 = deepcopy(env.game)

        with open('game_1.json', 'w+') as f:
            history = deepcopy(state_1.history)
            history['actions'] = [to_json_obj(action) for action in history['actions']]

            f.write(json.dumps(history, indent=2))
            f.close()
        
        state_2 = Game(['a_0', 'b_1', 'c_2', 'd_3'], seed=seed)

        with open('game_1.json', 'r') as f:
            obj = json.loads(f.read())
            assert json.dumps(obj['actions']) == json.dumps([to_json_obj(action) for action in state_1.history['actions']])
            for action in obj['actions']:
                assert state_2.step(create_action(action['type'], action['kwargs']))

        with open('game_2.json', 'w+') as f:
            history = deepcopy(state_2.history)
            history['actions'] = [to_json_obj(action) for action in history['actions']]

            f.write(json.dumps(history, indent=2))
            f.close()

        assert filecmp.cmp('game_1.json', 'game_2.json')




if __name__ == '__main__':
    unittest.main()
