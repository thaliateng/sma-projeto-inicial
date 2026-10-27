from maspy import *
from maspy.learning import *
from collections import deque
import random

# [ALTERADO] Recebe uma lista de alvos (antes era um único alvo)
def generate_map_with_walls(width, height, targets, wall_prob=0.1, max_attempts=2000):
    def neighbors(x, y):
        for dx, dy in [(-1,0), (1,0), (0,-1), (0,1)]:
            nx, ny = x+dx, y+dy
            if 0 <= nx < width and 0 <= ny < height:
                yield nx, ny

    # [NOVO] Alvos e seus vizinhos nunca recebem parede (alvos longe das paredes)
    no_walls = set(targets)
    for t in targets:
        no_walls.update(neighbors(*t))

    for _ in range(max_attempts):
        walls = {(x, y) for x in range(width) for y in range(height)
                 if random.random() < wall_prob and (x, y) not in no_walls}

        # [ALTERADO] A BFS parte do primeiro alvo; como exige que toda célula livre seja alcançável, todos os alvos ficam conectados
        start = targets[0]
        queue = deque([start])
        reachable = {start}
        while queue:
            cx, cy = queue.popleft()
            for nx, ny in neighbors(cx, cy):
                if (nx, ny) not in walls and (nx, ny) not in reachable:
                    reachable.add((nx, ny))
                    queue.append((nx, ny))

        total_open = width * height - len(walls)
        if len(reachable) == total_open:
            available = sorted(reachable)
            return walls, available

    raise RuntimeError("Failed to generate a valid map.")

class Map(Environment):
    # [ALTERADO] Novos parâmetros: valores dos alvos, remoção na captura, raio de visão e limite de passos
    def __init__(self, map_size=(10, 10), walls_prob=0.1, target_values=(10, 5), remove_captured=True, vision_radius=2, max_steps=300):
        super().__init__()
        # [NOVO] Configurações da competição
        self.remove_captured = remove_captured # Se True, o alvo some do mapa ao ser capturado
        self.vision_radius = vision_radius # Distância (Manhattan) em que um walker enxerga um alvo
        self.num_targets = len(target_values)
        self.max_steps = max_steps # Limite de passos de cada walker
        self.steps = {} # Passos dados por cada walker
        self.moves = {
            "up": (0, -1),"down": (0, 1),
            "right": (1, 0), "left": (-1, 0),
        }
        self.map_size = map_size
        # [ALTERADO] Sorteia um alvo por valor, em posições diferentes; cada um vira target((x, y), valor)
        all_cells = [(x, y) for x in range(map_size[0]) for y in range(map_size[1])]
        target_positions = random.sample(all_cells, len(target_values))
        positions = generate_map_with_walls(map_size[0], map_size[1], target_positions, walls_prob, 2000)

        for target, value in zip(target_positions, target_values):
            self.print(f"Target {value} is at {target}")
            self.create(Percept("target", (target, value)))
        for wall in positions[0]:
            self.create(Percept("wall", wall))
        self.create(Percept("position", positions[1], listed))
        self.possible_starts = "off-policy"
    
    def reset_positions(self, og_pos):
        found_pos = self.get(Percept("arrived_target", (Any, Any)), all=True)
        assert isinstance(found_pos, list)
        self.delete(found_pos)
        new_pos_prcpts = self.get(Percept("agt_position", (Any, Any)), all=True)
        assert isinstance(new_pos_prcpts, list)
        for pos_prcpt in new_pos_prcpts:
            pos_prcpt.change(values=og_pos[pos_prcpt.group])

    def get_targets(self):
        # [NOVO] Retorna {posição: valor} de todos os alvos ainda no mapa
        if not self.has(Percept("target", (Any, Any))):
            return {}
        targets = self.get(Percept("target", (Any, Any)), all=True) or []
        return {t.values[0]: t.values[1] for t in targets}

    def get_captures(self):
        # [NOVO] Lista de capturas: (posição, valor, walker, passos até a captura)
        if not self.has(Percept("captured", (Any, Any, Any, Any))):
            return []
        return [c.values for c in self.get(Percept("captured", (Any, Any, Any, Any)), all=True) or []]

    def all_captured(self):
        # [NOVO] True quando todos os alvos (sem repetir) já foram capturados
        return len({(pos, value) for pos, value, _, _ in self.get_captures()}) >= self.num_targets

    def capture_target(self, agt, position, value):
        # [NOVO] Registra quem capturou o alvo e, se configurado, remove o alvo do mapa.
        # Na última captura, encerra a simulação.
        self.create(Percept("captured", (position, value, agt, self.steps.get(agt, 0))))
        self.print(f"Target {value} at {position} captured by {agt}")
        if self.remove_captured:
            target = self.get(Percept("target", (position, value)))
            self.delete([target])
            # Quem estava vendo o alvo deixa de ver
            seen = self.get(Percept("seen_target", (position, value)), all=True) if self.has(Percept("seen_target", (position, value))) else None
            if seen:
                self.delete(seen)
            self.print(f"Target {value} at {position} removed from the map")
        if self.all_captured():
            self.print("All targets captured - ending simulation")
            Admin().stop_system()

    def print_summary(self):
        # [NOVO] Resumo do fim da simulação: capturas, passos de cada walker e vencedor
        captures = self.get_captures()
        agents = sorted(p.group for p in self.get(Percept("agt_position", (Any, Any)), all=True) or [])
        reason = "todos os alvos foram capturados" if self.all_captured() else "limite de passos atingido / walkers pararam"

        lines = ["", "=" * 50, "RESUMO DA SIMULAÇÃO", "=" * 50, f"Fim: {reason}", "", "Capturas:"]
        for pos, value, agt, steps in sorted(captures, key=lambda c: c[3]):
            lines.append(f"  {agt} capturou o alvo de valor {value} em {pos} no passo {steps}")
        captured_set = {(pos, value) for pos, value, _, _ in captures}
        for pos, value in self.get_targets().items():
            if (pos, value) not in captured_set:
                lines.append(f"  alvo de valor {value} em {pos} não foi capturado")

        lines += ["", "Walkers:"]
        totals = {agt: 0 for agt in agents}
        for _, value, agt, _ in captures:
            totals[agt] = totals.get(agt, 0) + value
        for agt in agents:
            lines.append(f"  {agt}: {self.steps.get(agt, 0)} passos, valor total {totals[agt]}")

        # Critério: maior valor total capturado; empate -> menos passos
        winners = [agt for agt in agents if totals[agt] > 0]
        if winners:
            winner = max(winners, key=lambda a: (totals[a], -self.steps.get(a, 0)))
            lines.append(f"\nVencedor: {winner} (valor {totals[winner]}, {self.steps.get(winner, 0)} passos)")
        else:
            lines.append("\nSem vencedor: nenhum alvo foi capturado")
        lines.append("=" * 50)
        print("\n".join(lines))

    def update_vision(self, agt, position):
        # [NOVO] Cada walker só percebe os alvos dentro do seu raio de visão (percept do grupo do agente)
        visible = {(t, v) for t, v in self.get_targets().items()
                   if abs(t[0] - position[0]) + abs(t[1] - position[1]) <= self.vision_radius}
        seen_pattern = Percept("seen_target", (Any, Any), agt)
        seen = (self.get(seen_pattern, all=True, ck_group=True) if self.has(seen_pattern, ck_group=True) else None) or []
        for prcpt in seen:
            if prcpt.values not in visible:
                self.delete([prcpt])
        seen_values = {prcpt.values for prcpt in seen}
        for target_value in visible - seen_values:
            self.create(Percept("seen_target", target_value, agt))

    # [ALTERADO] Posição inicial longe de TODOS os alvos (antes era de um só) e sem risco de loop infinito
    def on_connect(self, agt):
        targets = self.get_targets()
        free = [(x, y) for x in range(self.map_size[0]) for y in range(self.map_size[1])
                if not self.has(Percept("wall", (x, y))) and (x, y) not in targets]

        def min_dist(pos):
            return min(abs(pos[0] - t[0]) + abs(pos[1] - t[1]) for t in targets)

        # Começa exigindo distância > metade do mapa de todos os alvos e relaxa se não houver célula possível
        min_required = self.map_size[0] / 2
        while True:
            candidates = [p for p in free if min_dist(p) > min_required]
            if candidates:
                break
            min_required -= 1
        start_pos = random.choice(candidates)
        self.create(Percept("agt_position", start_pos, agt))
        self.update_vision(agt, start_pos) # [NOVO] Visão inicial do walker
        #print(f"MAP> Agent {agt} starts at {start_pos}")
    
    def moviment(self, position, direction):
        dx, dy = self.moves[direction]
        new_x = max(0, min(position[0] + dx, self.map_size[0] - 1))
        new_y = max(0, min(position[1] + dy, self.map_size[1] - 1)) 
        return new_x, new_y
    
    def move_transition(self, position, direction):
        reward = -1
        terminated = False
        
        new_position = self.moviment(position, direction)
        # [ALTERADO] A recompensa ao chegar num alvo é o valor dele (antes era sempre 10)
        targets = self.get_targets()
        if new_position in targets:
            reward = targets[new_position]
            terminated = True
        elif self.has(Percept("wall", new_position)) or position == new_position:
            reward = -10
        return new_position, reward, terminated
    
    @action(listed, ["up", "down", "left", "right"], move_transition)
    def move(self, agt, direction):
        position = self.get(Percept("agt_position", (Any, Any), agt), ck_group=True)
        assert isinstance(position, Percept)
        
        wall_flag = False
        pos = position.values
        self.steps[agt] = self.steps.get(agt, 0) + 1 # [NOVO] Contagem de passos para o resumo
        if direction == "stay":
            new_pos = pos
        else:
            new_pos = self.moviment(pos, direction)
            if self.has(Percept("wall", new_pos)):
                wall_flag = True
                new_pos = pos
            else:
                position.change(values=new_pos)
        
        n_pos = self.get(Percept("agt_position", (Any, Any), agt), ck_group=True).values
        # [ALTERADO] Verifica todos os alvos; arrived_target passa a levar o valor e a chegada vira captura
        targets = self.get_targets()
        if n_pos in targets:
            self.print(f"{agt} in {pos} moves {direction} and arrived at {n_pos} (value {targets[n_pos]})")
            self.create(Percept("arrived_target", (n_pos, targets[n_pos]), agt))
            self.capture_target(agt, n_pos, targets[n_pos])
        elif wall_flag:
            self.print(f"{agt} in {pos} moves {direction} but hits a wall")
        else:
            self.print(f"{agt} in {pos} moves {direction} to {n_pos}")
        self.update_vision(agt, n_pos) # [NOVO] Atualiza o que o walker enxerga após o passo