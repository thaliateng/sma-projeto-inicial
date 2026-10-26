# Notas: estrutura do código original

Levantamento dos pontos principais do exemplo em [original/](original/), feito antes de modificar o código.

## Map ([Map_Env.py](original/Map_Env.py))

| Ponto | Onde | O que acontece |
|---|---|---|
| Alvo criado | [Map_Env.py:42](original/Map_Env.py#L42) | `target` é sorteado com `randint` dentro do tamanho do mapa. |
| Alvo vira percepção | [Map_Env.py:46](original/Map_Env.py#L46) | `self.create(Percept("target", target))` |
| `generate_map_with_walls()` | [Map_Env.py:7-32](original/Map_Env.py#L7-L32) | Sorteia paredes com probabilidade `wall_prob` (nunca em cima do alvo). Depois faz uma busca em largura (BFS) a partir do alvo para garantir que toda célula livre alcança o alvo. Tenta até `max_attempts` vezes. Retorna `(walls, available)`. |
| Uso do retorno | [Map_Env.py:44-49](original/Map_Env.py#L44-L49) | Cada parede vira `Percept("wall", ...)` e as células livres viram `Percept("position", ..., listed)`, que formam o espaço de estados do Q-learning. |
| Posição inicial do walker | [Map_Env.py:61-67](original/Map_Env.py#L61-L67), em `on_connect` | Sorteia uma célula sem parede com distância de Manhattan até o alvo maior que `map_size[0]/2`. Cria `Percept("agt_position", start_pos, agt)`, com o grupo igual ao nome do agente. |

## Walker ([Walker_Ag.py](original/Walker_Ag.py))

No código, as crenças se chamam `Path_Graph` e `Wall_Set`.

| Ponto | Onde | O que acontece |
|---|---|---|
| Crenças `Path_Graph` e `Wall_Set` | [Walker_Ag.py:151-155](original/Walker_Ag.py#L151-L155), em `reset_knowledge` | `Path_Graph` começa como `dict()` (grafo de adjacência das células visitadas). `Wall_Set` começa como `[]`: apesar do nome, é uma lista. |
| Atualização das crenças | [Walker_Ag.py:158-179](original/Walker_Ag.py#L158-L179), em `update_map` | Liga a posição anterior à nova no grafo. Se o walker não saiu do lugar, deduz uma parede. Nos dois casos envia o resultado por broadcast (`Sent_Graph` / `Sent_Walls`). |
| Mesclagem do que vem de outros walkers | [Walker_Ag.py:218-235](original/Walker_Ag.py#L218-L235) | Planos atômicos `update_graph` e `update_walls`. |
| Objetivo `move` | [Walker_Ag.py:156](original/Walker_Ag.py#L156) | `self.add(Goal("move"))` no fim de `reset_knowledge`. |
| Plano: conhece o alvo | [Walker_Ag.py:181-194](original/Walker_Ag.py#L181-L194), `best_move` | Contexto: `Belief("target")` e `agt_position`. Usa A* (`astar_direction`) sobre `Path_Graph` e `Wall_Set`. Células desconhecidas custam 1.25. |
| Plano: não conhece o alvo | [Walker_Ag.py:196-216](original/Walker_Ag.py#L196-L216), `make_move` | Contexto: só `agt_position`. Usa a ação aprendida se tiver a crença `use_learn`; senão, uma direção aleatória. Quem chega primeiro envia `Belief("target", ...)` para todos por broadcast. |
| `filter_perceptions()` | [Walker_Ag.py:139](original/Walker_Ag.py#L139) | `self.filter_perceptions(add, focus, self.my_name)`: o agente passa a perceber só as percepções do grupo com o seu nome (`agt_position`, `arrived_target`). |

## Observações para antes de mexer

- **Os dois planos competem.** Os dois respondem ao mesmo `Goal("move")`. Quando o walker já conhece o alvo, os dois são aplicáveis, e `best_move` vem declarado primeiro.
- **Inferência, ainda não confirmada rodando o código:** pelo filtro de percepções, o walker não recebe o percept global `target`, que é criado sem grupo. Ele só conheceria o alvo pelo broadcast de [Walker_Ag.py:214](original/Walker_Ag.py#L214).
- **Os dois planos ficam em loop sozinhos.** Eles retornam `False` enquanto o walker não chega ao alvo, e isso faz o mesmo evento ser tentado de novo. Quando chega, chamam `stop_cycle()`.
- **Possível bug em `update_walls`** ([Walker_Ag.py:233](original/Walker_Ag.py#L233)): só aproveita `sent_graph[0]`, a primeira parede da lista recebida. As outras paredes enviadas são ignoradas.
- **Possível lacuna em `update_map`** ([Walker_Ag.py:163](original/Walker_Ag.py#L163)): só adiciona arestas quando a célula nova ainda não está no grafo. Uma ligação nova entre duas células já conhecidas nunca é registrada.
