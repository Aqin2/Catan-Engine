from enum import Enum
from collections import deque
from copy import copy
import time

from globals import *
from entities import *
from actions import *
from board import Board
from player import Player

class Game:
    roll_p = np.convolve(np.full((6,), 1 / 6), np.full((6,), 1 / 6))
    DEV_CARD_COST = {
        Resource.wool: 1,
        Resource.wheat: 1,
        Resource.ore: 1
    }
    DEV_CARDS = [DevType.knight] * 14 + [DevType.victory_point] * 5 + [DevType.monopoly] * 2 + \
        [DevType.road_build] * 2 + [DevType.monopoly] * 2
    SETTLEMENT_COST = {
        Resource.brick: 1,
        Resource.wood: 1,
        Resource.wool: 1,
        Resource.wheat: 1
    }
    CITY_COST = {
        Resource.wheat: 2,
        Resource.ore: 3,
    }
    ROAD_COST = {
        Resource.brick: 1,
        Resource.wood: 1
    }

    def __init__(self, player_names: list[str], seed=None, logging=False):
        self.player_names = player_names
        self.seed = seed
        if self.seed == None:
            self.seed = time.time_ns()

        self.random = np.random.default_rng(seed=self.seed)

        #player info
        self.players = [Player(name, i) for i, name in enumerate(player_names)]
        self.board = Board(self.players, seed=self.seed)

        #start, prod, or action
        self.step_fn = self.step_start
        self.action_queue = deque()
        for player in self.players:
            self.action_queue.append((player, ActionType.settlement))
            self.action_queue.append((player, ActionType.road))
        for player in reversed(self.players):
            self.action_queue.append((player, ActionType.settlement))
            self.action_queue.append((player, ActionType.road))

        self.cur_turn_player = self.players[0]
        self.cur_player = self.players[0]

        self.starting = True

        #current player info for current turn
        self.has_played_dev = False
        self.has_rolled = False
        self.played_knight = False

        #longest road, largest army, winner
        self.p_longest_road: Player | None = None
        self.p_largest_army: Player | None = None
        self.winner: Player | None = None

        #game resources and dev cards
        self.resources = dict()
        for resource in Resource:
            self.resources[resource] = 19

        self.dev_cards = copy(Game.DEV_CARDS)
        self.random.shuffle(self.dev_cards)

        #used for logging
        self.info: list[str] = []
        self.logging = logging
        self.history = {
            'seed': self.seed,
            'players': self.player_names,
            'actions': []
        }

    def log_info(self, msg: str):
        if self.logging:
            self.info.append(msg)

    def step(self, action: Action):
        self.cur_player = self.get_cur_player()
        self.info = []
        r = self.step_fn(action)
        if r:
            self.history['actions'].append(action)
        return r

    def step_start(self, action: Action):
        if action.type != self.action_queue[0][1]:
            #invalid action, returns false
            return False
        r = False
        if action.type == ActionType.settlement:
            r = self.place_settlement(action, starting=True)
            if r:
                self.action_queue.popleft()

        if action.type == ActionType.road:
            r = self.place_road(action, starting=True)
            if r:
                self.action_queue.popleft()
                if len(self.action_queue) == 0:
                    self.step_fn = self.step_main
                    self.starting = False
        return r
    
    def step_main(self, action: Action):
        use_queue = len(self.action_queue) > 0
        
        if use_queue:
            if action.type != self.action_queue[0][1]:
                return False

        r = False
        
        match action.type:
            case ActionType.end_turn:
                r = self.end_turn(action)
            case ActionType.settlement:
                r = self.place_settlement(action)
            case ActionType.city:
                r = self.place_city(action)
            case ActionType.road:
                r = self.place_road(action)
            case ActionType.play_dev:
                r = self.play_dev(action)
            case ActionType.buy_dev:
                r = self.buy_dev(action)
            case ActionType.roll:
                r = self.roll(action)
            case ActionType.bank_trade:
                r = self.bank_trade(action)
            case ActionType.move_robber:
                r = self.move_robber(action)
            case ActionType.steal:
                r = self.steal(action)
            case ActionType.monopoly:
                r = self.monopoly(action)
            case ActionType.invention:
                r = self.invention(action)
            case ActionType.discard:
                r = self.discard(action)
        
        if r and use_queue:
            self.action_queue.popleft()
        return r
    
    def end_turn(self, action: EndTurnAction):
        if not self.can_end_turn():
            return False
        self.advance_player()
        return True

    def can_end_turn(self):
        return self.has_rolled

    def place_settlement(self, action: SettlementAction, starting=False):
        if not self.can_place_settlement(starting=starting):
            return False
            
        r = self.board.place_settlement(action.node_idx, self.cur_player, starting)
        if not r:
            return False
        
        if not starting:
            self.pay_cost(self.cur_player, Game.SETTLEMENT_COST)

        self.log_info('built a settlement')

        self.check_victory()
        return True

    def can_place_settlement(self, starting=False):
        if (not starting) and (not self.has_rolled):
            return False
        if self.cur_player.rem_settlements <= 0:
            return False
        if not starting:
            if not self.cur_player.can_afford(Game.SETTLEMENT_COST):
                return False
            
        return True
    
    def place_city(self, action: CityAction):
        if not self.can_place_city():
            return False

        r = self.board.place_city(action.node_idx, self.cur_player)
        if not r:
            return False
        
        self.pay_cost(self.cur_player, Game.CITY_COST)
        self.log_info('built a city')

        self.check_victory()
        return True
    
    def can_place_city(self):
        if not self.has_rolled:
            return False
        if self.cur_player.rem_cities <= 0:
            return False
        if not self.cur_player.can_afford(Game.CITY_COST):
            return False
        if not np.any(self.cur_player.available_cities):
            return False
        return True
    
    def place_road(self, action: RoadAction, starting=False):
        if not self.can_place_road(starting=starting):
            return False
    
        r = self.board.place_road(action.edge_idx, self.cur_player, starting=starting)
        if not r:
            return False
    
        self.cur_player.rem_roads -= 1

        if self.cur_player.road_dev_count > 0:
            self.cur_player.road_dev_count -= 1
            if self.cur_player.road_dev_count > 0 and np.any(self.cur_player.available_roads):
                self.action_queue.append((self.cur_player, ActionType.road))
        elif not starting:
            self.pay_cost(self.cur_player, Game.ROAD_COST)

        self.log_info('built a road')

        self.check_longest_road(self.cur_player)
        return True
    
    def can_place_road(self, starting=False):
        if self.cur_player.rem_roads <= 0:
            return False
        
        if self.cur_player.road_dev_count <= 0:
            if not starting:
                if not self.has_rolled:
                    return False
                if not self.cur_player.can_afford(Game.ROAD_COST):
                    return False

        if not np.any(self.cur_player.available_roads):
            return False
        
        return True

    def play_dev(self, action: PlayDevAction):
        if not self.can_play_dev():
            return False
        dev_type = action.dev_type
        #cant play dev cards on the turn they were bought
        if self.cur_player.dev_cards[dev_type] - self.cur_player.dev_cards_cur_turn[dev_type] <= 0:
            return False

        match action.dev_type:
            case DevType.knight:
                self.action_queue.append((self.cur_player, ActionType.move_robber))
                self.played_knight = True
            case DevType.monopoly:
                self.action_queue.append((self.cur_player, ActionType.monopoly))
            case DevType.road_build:
                self.cur_player.road_dev_count = min(2, self.cur_player.rem_roads)
                if self.cur_player.road_dev_count > 0 and np.any(self.cur_player.available_roads):
                    self.action_queue.append((self.cur_player, ActionType.road))

            case DevType.invention:
                self.action_queue.append((self.cur_player, ActionType.invention))
            case _:
                #cant play victory point dev card
                return False
            
        self.has_played_dev = True
        return True
    
    def can_play_dev(self):
        if self.has_played_dev:
            return False
        for dev_type in DevType:
            if dev_type == DevType.victory_point:
                break
            if self.cur_player.dev_cards[dev_type] - self.cur_player.dev_cards_cur_turn[dev_type] > 0:
                return True

        return False
        
    def buy_dev(self, action: BuyDevAction):
        if not self.can_buy_dev():
            return False
        dev_card = self.dev_cards.pop()
        self.cur_player.dev_cards[dev_card] += 1
        self.cur_player.dev_cards_cur_turn[dev_card] += 1

        self.pay_cost(self.cur_player, Game.DEV_CARD_COST)

        self.log_info('bought a dev card')
        self.check_victory()
        return True
    
    def can_buy_dev(self):
        if not self.has_rolled:
            return False
        if len(self.dev_cards) <= 0:
            return False
        if not self.cur_player.can_afford(Game.DEV_CARD_COST):
            return False
        return True
        
    def roll(self, action: RollAction):
        if not self.can_roll():
            return False
        
        self.has_rolled = True
        roll_n = self.get_roll_n()
        
        self.log_info(f'rolled a {roll_n}')

        if roll_n == 7:
            self.handle_discards()
            self.action_queue.append((self.cur_player, ActionType.move_robber))
        else:
            self.gen_resources(roll_n)
        return True
    
    def can_roll(self):
        return not self.has_rolled
    
    def handle_discards(self):
        idx = self.cur_player.index
        for i in range(idx, idx + len(self.players)):
            player = self.players[i % len(self.players)]
            if np.sum(list(player.resources.values())) >= 7:
                self.action_queue.append((player, ActionType.discard))
                
                self.log_info(f'{player.name} must discard')
        
    
    def discard(self, action: DiscardAction):
        if len(self.action_queue) > 0:
            if self.action_queue[0][1] != ActionType.discard:
                return False
        else:
            return False
        
        player: Player = self.action_queue[0][0]
        if np.sum(list(action.resources.values())) < np.sum(list(player.resources.values())) // 2:
            return False
        
        if not player.can_afford(action.resources):
            return False
        
        self.pay_cost(player, action.resources)

        return True

    def gen_resources(self, roll_n):
        total_gen = dict()
        gen_players: dict[str, list[Player]] = dict()
        for resource in Resource:
            total_gen[resource] = 0
            gen_players[resource] = []

        for player in self.players:
            for resource in Resource:
                gen = player.resources_gen[roll_n][resource] - player.resources_block[roll_n][resource]
                if gen > 0:
                    total_gen[resource] += gen
                    gen_players[resource].append(player)

        for resource in Resource:
            if self.resources[resource] < total_gen[resource]:
                #if less than required resources, only give the resources if only one player can generate them
                if len(gen_players[resource]) == 1:
                    player = gen_players[resource][0]
                    #give all that remains

                    self.log_info(f'{player.name} got {self.resources[resource]} {resource.value}')

                    player.resources[resource] += self.resources[resource]
                    self.resources[resource] = 0
            else:
                for player in gen_players[resource]:
                    gen = player.resources_gen[roll_n][resource] - player.resources_block[roll_n][resource]

                    self.log_info(f'{player.name} got {gen} {resource.value}')

                    player.resources[resource] += gen
                    self.resources[resource] -= gen

            
    def move_robber(self, action: MoveRobberAction):
        r = self.board.move_robber(action.tile_idx)
        if not r:
            return False
        
        self.log_info('moved the robber')
        steal_candidates = self.get_steal_candidates()

        if self.played_knight:
            self.cur_player.num_knights_played += 1

        #only add steal action if more than 1 eligible player to steal from
        if len(steal_candidates) > 1:
            self.action_queue.append((self.cur_player, ActionType.steal))
        elif len(steal_candidates) == 1:
            self.steal(StealAction(steal_candidates[0].index))

        #recalculate blocked resources
        for player in self.players:
            player.reset_resource_block()

        robber_tile = self.board.robber_tile
        if robber_tile.resource is None:
            #nothing blocked if robber is on desert
            return True

        for node in robber_tile.adj_nodes:
            if node.player:
                node.player.resources_block[robber_tile.number][robber_tile.resource] += node.value

        return True
    
    def get_steal_candidates(self):
        robber_tile = self.board.robber_tile
        candidates: list[Player] = []
        for node in robber_tile.adj_nodes:
            #must have a player and must not be self
            if node.player and node.player != self.cur_player and node.player not in candidates:
                #and must have at least 1 resource
                if np.all(list(node.player.resources.values())):
                    candidates.append(node.player)
        
        return candidates
    
    def steal(self, action: StealAction):
        if action.player_idx < 0 or action.player_idx >= len(self.players):
            return False
        #cant steal from yourself
        if action.player_idx == self.cur_player.index:
            return False

        player = self.players[action.player_idx]

        robber_tile = self.board.robber_tile
        for node in robber_tile.adj_nodes:
            if node.player == player:
                if np.all(list(node.player.resources.values())):
                    resource_arr = np.array(list(node.player.resources.values()))
                    total = np.sum(resource_arr)
                    stolen: Resource = self.random.choice(list(node.player.resources.keys()), p=resource_arr / total)

                    node.player.resources[stolen] -= 1
                    self.cur_player.resources[stolen] += 1

                    self.log_info(f'{self.cur_player.name} stole {stolen.value} from {player.name}')

                    return True
                else:
                    #player has no resources to steal from
                    return False
        
        #player has no settlement/city on robber tile
        return False

    def monopoly(self, action: MonopolyAction):
        if self.resources[action.resource] + self.cur_player.resources[action.resource] == 19:
            #no one has wanted resource
            #might still be allowed if player is dumb
            return False
        
        for player in self.players:
            if player != self.cur_player:
                self.cur_player.resources[action.resource] += player.resources[action.resource]
                player.resources[action.resource] = 0

        self.log_info(f'{self.cur_player.name} monopolized {action.resource.value}')

        return True
    
    def invention(self, action: InventionAction):
        if np.sum(list(action.resources.values())) != 2:
            return False

        for resource in Resource:
            if action.resources[resource] > self.resources[resource]:
                #not enough resources
                return False
        
        for resource in Resource:
            self.cur_player.resources[resource] += action.resources[resource]
            self.resources[resource] -= action.resources[resource]
            self.log_info(f'{self.cur_player.name} got {action.resources[resource]} {resource.value} from invention')

        return True


    def bank_trade(self, action: BankTradeAction):
        if not self.can_bank_trade():
            return False
        
        for resource in Resource:
            if action.trade_for[resource] > self.resources[resource]:
                return False
            if action.trade_in[resource] < self.cur_player.resources[resource]:
                return False
        
        total_for = np.sum(list(action.trade_for.values()))
        
        total_in = 0
        n_tradeable = dict()

        for resource in Resource:
            n_tradeable[resource] = action.trade_in[resource] // self.cur_player.bank_trade_rates[resource]
            total_in += n_tradeable[resource]

        if total_in < total_for:
            #not giving enough for trade
            return False
        
        total_in = 0
        for resource in Resource:
            amt = max(n_tradeable[resource], total_for - total_in)
            total_in += amt
            self.cur_player.resources[resource] -= amt

            self.log_info(f'{self.cur_player.name} gave bank {amt} {resource.value}')

            if total_in >= total_for:
                break
    
        for resource in Resource:
            self.cur_player.resources[resource] += action.trade_for[resource]
            self.log_info(f'{self.cur_player.name} took {action.trade_for[resource]} {resource.value} from bank')
        
        return True
    
    def can_bank_trade(self):
        return self.has_rolled
    
    def can_player_trade(self):
        return self.has_rolled
    
    def pay_cost(self, player: Player, cost: dict[Resource, int]):
        player.pay_cost(cost)

        for resource in Resource:
            self.resources[resource] += cost.get(resource, 0)
    
    def check_longest_road(self, player: Player):
        self.board.check_longest_road(player)
        
        flag = False
        for player in self.players:
            if player.longest_road_len < 5:
                continue
            
            if self.p_longest_road is None:
                self.p_longest_road = player
                flag = True
            elif self.p_longest_road.longest_road_len < player.longest_road_len:
                self.p_longest_road = player
                flag = True
        
        if flag:
            self.check_victory()
    
    def check_largest_army(self):
        flag = False
        for player in self.players:
            if player.num_knights_played < 5:
                continue
            
            if self.p_largest_army is None:
                self.p_largest_army = player
                flag = True
            elif self.p_largest_army.num_knights_played < player.num_knights_played:
                self.p_largest_army = player
                flag = True
        
        if flag:
            self.check_victory()
            

    def check_victory(self):
        for player in self.players:
            player.calculate_victory_points()
            if player.victory_points >= 10:
                self.log_info(f'{player.name} was won')
                self.winner = player
                return True
        return False
    
    def advance_player(self):
        self.has_rolled = False
        self.has_played_dev = False
        self.played_knight = False
        for dev_type in DevType:
            self.cur_turn_player.dev_cards_cur_turn[dev_type] = 0

        idx = self.cur_turn_player.index
        idx += 1
        idx %= len(self.players)
        self.cur_turn_player = self.players[idx]

    def get_roll_n(self):
        return self.random.choice([i for i in range(2, 13)], p=Game.roll_p)
    
    '''
    json obj format:
    {
        cur_player: string //which player's turn it is
        expected_action: string | null, //the next action expected or null for no specific action
        board: Board, //(see board.py)

        //TODO: implement this
        players: {
            [player_name]: {
                
            }
        }
    }
    '''
    def to_json_obj(self):
        obj = dict()
        obj['player_names'] = self.player_names
        obj['cur_player'] = self.cur_player.name
        obj['expected_action'] = self.action_queue[0][1].value if len(self.action_queue) > 0 else None
        obj['board'] = self.board.to_json_obj()
        obj['players'] = {player.name: player.to_json_obj() for player in self.players}
        obj['info'] = self.info

        return obj
    
    def get_obs(self, player_idx: int):
        obs = self.board.get_obs(player_idx, len(self.players))
        obs['player'] = self.players[player_idx].get_obs(player_idx)
        opponent_obs = []
        for i in range(player_idx + 1, player_idx + len(self.players)):
            opponent_obs.append(self.players[i % len(self.players)].get_obs(player_idx))
        obs['opponents'] = tuple(opponent_obs)
        return obs
    
    def get_cur_player(self):
        if len(self.action_queue) > 0:
            return self.action_queue[0][0]
        return self.cur_turn_player

    #get the action mask for the current player
    #the other players obviously cant do anything
    def get_action_mask(self):
        cur_player = self.get_cur_player()

        action_type_mask = np.zeros(len(ACTION_TYPES), dtype=np.int8)
        if len(self.action_queue) == 0:
            action_type_mask[0] = self.can_end_turn()
            action_type_mask[1] = self.can_place_settlement(starting=self.starting)
            action_type_mask[2] = self.can_place_city()
            action_type_mask[3] = self.can_place_road(starting=self.starting)
            action_type_mask[4] = self.can_play_dev()
            action_type_mask[5] = self.can_buy_dev()
            action_type_mask[6] = self.can_roll()
            action_type_mask[7] = self.can_bank_trade()
            action_type_mask[8] = self.can_player_trade()
            #9 - 13 are all false, they can only be forced by the action queue
        else:
            action_type_mask[ACTION_TYPES.index(self.action_queue[0][1])] = True

        move_robber_mask = np.ones(19, dtype=np.int8)
        move_robber_mask[self.board.robber_tile.index] = False

        road_mask = cur_player.available_roads.copy()
        settlement_mask = cur_player.available_settlements.copy()
        if self.starting:
            for i, node in enumerate(self.board.nodes):
                settlement_mask[i] = node.available
        city_mask = cur_player.available_cities.copy()

        dev_card_mask = np.zeros(4, dtype=np.int8)
        for i, dev_type in enumerate(DevType):
            if dev_type == DevType.victory_point:
                break
            dev_card_mask[i] = (cur_player.dev_cards[dev_type] - cur_player.dev_cards_cur_turn[dev_type]) > 0

        steal_mask = np.zeros(len(self.players), dtype=np.int8)
        for player in self.get_steal_candidates():
            steal_mask[player.index] = True

        monopoly_mask = np.zeros(5, dtype=np.int8)
        for i, res in enumerate(Resource):
            monopoly_mask[i] = self.resources[res] + cur_player.resources[res] < 19

        #due to the complicated check for trading a good mask (in mask guarantees legality) cant be generated
        #instead only disallow stupid turbo illegal moves

        #no trade_for mask, you can technically be very greedy and player trade nothing for 19 of everything
        trade_for_masks = [np.ones(20, dtype=np.int8)] * 5

        trade_in_masks = []
        for res in Resource:
            mask = np.zeros(20, dtype=np.int8)
            #cant only trade in what you have
            mask[:cur_player.resources[res] + 1] = True
            trade_in_masks.append(mask)

        return tuple([
            action_type_mask,
            move_robber_mask,
            road_mask,
            settlement_mask,
            city_mask,
            dev_card_mask,
            steal_mask,
            monopoly_mask
        ] + trade_for_masks + trade_in_masks)