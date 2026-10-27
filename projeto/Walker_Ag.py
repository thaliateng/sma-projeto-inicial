from maspy import *
from maspy.learning import *
from collections import deque
import heapq
from random import choice

def draw_ascii_map(graph, walls=None, target=None):
    if not graph:
        print("(empty graph)")
        return
    ys = [x for x, _ in graph.keys()]
    xs = [y for _, y in graph.keys()]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    print("  ", end="")
    for x in range(min_y, max_y + 1):
        print(f"{x} ", end="")
    print()
    for y in range(min_x, max_x + 1):
        row = f"{y} "
        for x in range(min_y, max_y + 1):
            pos = (x, y)

            if pos == target:
                row += "X "
            elif pos in walls:
                row += "# "
            elif pos in graph:
                row += "o "   
            else:
                row += ". "      
        print(row)

def reconstruct_path(came_from, current):
    path = []
    while current is not None:
        path.append(current)
        current = came_from[current]
    return path[::-1]

def reconstruct_path_known(start, target, known):
    q = deque([start])
    prev = {start: None}

    while q:
        cur = q.popleft()
        if cur == target:
            return reconstruct_path(prev, cur)
        if cur not in known:
            continue
        for nxt in known[cur]:
            if nxt not in prev:
                prev[nxt] = cur
                q.append(nxt)
    return None

def astar_explore(start, goal, known, walls):
    walls = set(walls)       
    start = tuple(start)
    goal = tuple(goal)

    open_set = []
    heapq.heappush(open_set, (0, start))

    came_from = {}
    g = {start: 0}

    def h(p):
        return abs(goal[0] - p[0]) + abs(goal[1] - p[1])

    def neighbors(node):
        x, y = node
        all_nbrs = [
            (x+1, y),
            (x-1, y),
            (x, y+1),
            (x, y-1),
        ]

        valid = []
        for nxt in all_nbrs:
            if nxt in walls:
                continue
            valid.append(nxt)
        return valid

    while open_set:
        _, current = heapq.heappop(open_set)

        if current == goal:
            path = []
            while current in came_from:
                path.append(current)
                current = came_from[current]
            path.append(start)
            path.reverse()
            return path

        known_neighbors = known.get(current, set())
        unknown_neighbors = [n for n in neighbors(current) if n not in known_neighbors]
        
        for nxt in known_neighbors:
            new_cost = g[current] + 1
            if nxt not in g or new_cost < g[nxt]:
                g[nxt] = new_cost
                came_from[nxt] = current
                heapq.heappush(open_set, (new_cost + h(nxt), nxt))

        for nxt in unknown_neighbors:
            new_cost = g[current] + 1.25
            if nxt not in g or new_cost < g[nxt]:
                g[nxt] = new_cost
                came_from[nxt] = current
                heapq.heappush(open_set, (new_cost + h(nxt), nxt))

    return None 

def astar_direction(ag, position, target):
    map_graph = ag.get(Belief("Path_Graph", Any))
    wall_set = ag.get(Belief("Wall_Set", Any))
    path = astar_explore(position, target, map_graph.values, wall_set.values)
    if path is None:
        path = []
    if len(path) > 1:
        target = path[1]
        
    dx, dy = target[0] - position[0], target[1] - position[1]
    if dx == 0 and dy == 0:
        direction = "stay"
    elif abs(dy) >= abs(dx):
        direction = "down" if dy > 0 else "up"
    else:
        direction = "right" if dx > 0 else "left"
    return direction

def choose_target(position, targets):
    # [NOVO] Escolhe o alvo com maior (valor - distância de Manhattan)
    def score(item):
        (tx, ty), value = item
        return value - (abs(tx - position[0]) + abs(ty - position[1]))
    return max(targets.items(), key=score)

def explore_direction(ag, position):
    # [NOVO] Prefere vizinhos ainda não visitados (fora do Path_Graph) e evita paredes conhecidas
    map_graph = ag.get(Belief("Path_Graph", Any)).values
    walls = ag.get(Belief("Wall_Set", Any)).values
    moves = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
    options = [(d, (position[0]+dx, position[1]+dy)) for d, (dx, dy) in moves.items()
               if (position[0]+dx, position[1]+dy) not in walls]
    unvisited = [d for d, nxt in options if nxt not in map_graph]
    return choice(unvisited or [d for d, _ in options] or list(moves))

class Walker(Agent):
    def __init__(self, name, map: Environment, episodes: int):
        super().__init__(name, max_intentions=1)
        self.filter_perceptions(add, focus, self.my_name)
        # [NOVO] Configurações lidas do Map e estado da competição
        self.vision_radius = map.vision_radius # Para saber quando um alvo que deveria estar visível sumiu
        self.num_targets = map.num_targets # Só a quantidade de alvos, não onde estão
        self.max_steps = map.max_steps
        self.steps_taken = 0
        self.chosen_target = None # Alvo perseguido no momento
        #self.show_slct = True
        #self.show_cycle = True
        model = EnvModel(map, self, True)
        self.add_policy(model)
        state = model.env.get(Percept("agt_position", (Any, Any), self.my_name), ck_group=True)
        assert isinstance(state, Percept)
        model.initial_states = {"position": [state.values]}
        #print(f"Agent {self.my_name} starts at {state.values}")
        model.learn(qlearning, num_episodes=episodes)
        self.reset_knowledge()

    def reset_knowledge(self):
        self.rm(Belief("Path_Graph", Any))
        self.add(Belief("Path_Graph", dict()))
        self.rm(Belief("Wall_Set", Any))
        self.add(Belief("Wall_Set", []))
        self.add(Goal("move"))

    def update_map(self, position, direction):
        map_graph = self.get(Belief("Path_Graph", Any))
        wall_list = self.get(Belief("Wall_Set", Any))
        new_pos = self.get(Belief("agt_position", (Any,Any), "Map"))
        assert (map_graph and wall_list and new_pos), f"{map_graph} | {wall_list} | {new_pos}"
        if new_pos.values not in map_graph.values:
            old_graph = map_graph.values
            old_graph.setdefault(position, set()).add(new_pos.values)
            old_graph.setdefault(new_pos.values, set()).add(position)
            map_graph.change(values=old_graph)
            self.send(broadcast, tell, Belief("Sent_Graph", old_graph))
        if new_pos.values == position and direction != "stay":
            match direction:
                case "up": wall_pos = (position[0],position[1]-1)
                case "down": wall_pos = (position[0],position[1]+1)
                case "left": wall_pos = (position[0]-1,position[1])
                case "right": wall_pos = (position[0]+1,position[1])
            walls = wall_list.values
            if wall_pos not in walls:
                walls.append(wall_pos)
                self.print(f"Driver {self.my_name} found a wall at {wall_pos} added to {walls}")
                self.send(broadcast, tell, Belief("Sent_Walls", walls))

    def known_targets(self):
        # [NOVO] Alvos que este walker descobriu sozinho: {posição: valor}
        # (has() não aceita Any em crenças próprias, por isso o get)
        targets = self.get(Belief("Target", (Any,Any)), all=True) or []
        return {b.values[0]: b.values[1] for b in targets}

    def update_targets(self, position):
        # [NOVO] Guarda os alvos que estão no raio de visão (alvos descobertos NÃO são enviados aos outros)
        seen = {b.values for b in self.get(Belief("seen_target", (Any,Any), "Map"), all=True) or []}
        for target_value in seen:
            if not self.has(Belief("Target", target_value)) and not self.has(Belief("Captured_Target", target_value)):
                self.add(Belief("Target", target_value))
                self.print(f"Discovered target at {target_value[0]} (value {target_value[1]})")
        # Alvo conhecido que deveria estar visível mas não está mais: sumiu do mapa
        for target, value in self.known_targets().items():
            in_range = abs(target[0] - position[0]) + abs(target[1] - position[1]) <= self.vision_radius
            if in_range and (target, value) not in seen:
                self.rm(Belief("Target", (target, value)))
                self.print(f"Target at {target} (value {value}) is no longer there")

    def step(self, position, direction):
        # [NOVO] Passo comum aos dois planos (antes o código estava repetido em cada plano).
        # Executa o movimento e atualiza o conhecimento; retorna True se o walker parou (captura ou limite de passos)
        if direction != "stay": self.move(direction)
        self.steps_taken += 1
        self.perceive("Map") # Manual Perception of Map
        self.update_map(position, direction) # Update of Map/Wall Beliefs
        if not self.has(Belief("arrived_target", (Any,Any), "Map")):
            if self.steps_taken >= self.max_steps:
                self.print(f"Driver {self.my_name} reached the step limit ({self.max_steps}), stopping")
                self.stop_cycle()
                return True
            new_pos = self.get(Belief("agt_position", (Any,Any), "Map")).values
            self.update_targets(new_pos)
            return False
        # [ALTERADO] Ao capturar, anuncia só a captura (posição e valor) em vez de enviar o alvo para os outros perseguirem
        captured = self.get(Belief("arrived_target", (Any,Any), "Map")).values
        self.print(f"Driver {self.my_name} captured target at {captured[0]} (value {captured[1]}), announcing capture")
        if self.has(Belief("Target", captured)):
            self.rm(Belief("Target", captured))
        self.add(Belief("Captured_Target", captured))
        self.send(broadcast, tell, Belief("Target_Captured", captured))
        self.stop_cycle()
        return True

    # [ALTERADO] Plano "conhece o alvo": o contexto usa a crença Target (alvos descobertos pelo próprio walker)
    # em vez do alvo recebido por broadcast, e escolhe entre vários alvos.
    @pl(gain, Goal("move"), Belief("Target", (Any,Any)) & Belief("agt_position", (Any,Any), "Map"))
    def best_move(self, src, _target, position):
        # Reavalia a escolha a cada passo entre os alvos conhecidos: valor - distância
        self.update_targets(position)
        targets = self.known_targets()
        if not targets:
            return False # Retries current event (vai cair no plano de exploração)
        target, value = choose_target(position, targets)
        if target != self.chosen_target:
            if self.chosen_target is not None and self.chosen_target not in targets:
                self.print(f"Target at {self.chosen_target} is gone, switching to {target} (value {value})")
            else:
                self.print(f"Chose target {target} (value {value})")
            self.chosen_target = target

        direction = astar_direction(self, position, target)
        self.print(f'Chasing target {target} (value {value}) from {position} - moving {direction}')
        if not self.step(position, direction):
            return False # Retries current event

    # [ALTERADO] Plano "não conhece o alvo" (era make_move): explora priorizando células não visitadas
    # em vez de passo aleatório/aprendido, e para quando todos os alvos já foram capturados.
    @pl(gain, Goal("move"), Belief("agt_position", (Any,Any), "Map"))
    def explore(self, src, position):
        # Não conhece nenhum alvo: explora até descobrir um
        self.update_targets(position)
        if self.known_targets():
            return False # Retries current event (vai cair no plano de perseguição)
        captured = self.get(Belief("Captured_Target", (Any,Any)), all=True) or []
        if len(captured) >= self.num_targets:
            self.print(f"All targets were captured, stopping at {position}")
            self.stop_cycle()
            return
        direction = explore_direction(self, position)
        self.print(f"From {position} exploring ({direction})")
        if not self.step(position, direction):
            return False # Retries current event

    @pl(gain, Belief("Target_Captured", (Any,Any)), plan_type=atomic)
    def on_target_captured(self, src, captured):
        # [NOVO] Anúncio de captura de outro walker: para de perseguir aquele alvo
        self.print(f"{src} announced capture of target at {captured[0]} (value {captured[1]})")
        if self.has(Belief("Target", captured)):
            self.rm(Belief("Target", captured))
        if not self.has(Belief("Captured_Target", captured)):
            self.add(Belief("Captured_Target", captured))

    @pl(gain, Belief("Sent_Graph", Any), plan_type=atomic)
    def update_graph(self, src, sent_graph):
        map_graph = self.get(Belief("Path_Graph", Any))
        old_graph = map_graph.values
        for node, neighbors in sent_graph.items():
            if node not in old_graph:
                old_graph[node] = set(neighbors)
            else:
                old_graph[node] |= neighbors
        map_graph.change(values=old_graph)

    @pl(gain, Belief("Sent_Walls", Any), plan_type=atomic)
    def update_walls(self, src, sent_walls):
        # [ALTERADO] Junta todas as paredes recebidas (antes só a primeira da lista era aproveitada)
        wall_set = self.get(Belief("Wall_Set", Any))
        old_set = wall_set.values
        new_walls = [w for w in sent_walls if w not in old_set]
        if new_walls:
            old_set.extend(new_walls)
            wall_set.change(values=old_set)
