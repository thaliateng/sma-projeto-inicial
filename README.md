# sma-projeto-inicial

Sistema multiagente em [MASPY](https://pypi.org/project/maspy-ml/) em que vários *walkers* competem para capturar alvos de valores diferentes num mapa com paredes.

O projeto parte de um exemplo do MASPY:

| Pasta | Conteúdo |
|---|---|
| [`original/`](original/) | Exemplo original, sem alterações (referência). |
| [`projeto/`](projeto/) | Cópia do exemplo com as mudanças da competição. |
| [`NOTAS.md`](NOTAS.md) | Anotações sobre a estrutura do exemplo original. |

## Como instalar

É preciso ter o **Python 3.12**. Em versões mais novas, como a 3.14, o `pygame` não tem pacote pronto e a instalação falha.

Na raiz do repositório:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

## Como rodar

```powershell
cd projeto
python Walker_Main.py
```

Se o venv não estiver ativado, use `..\.venv\Scripts\python.exe Walker_Main.py`.

1. Abre o menu **Simulation Setup**, com estes campos:
   - tamanho do mapa;
   - % de paredes;
   - número de walkers;
   - episódios de treino do Q-learning;
   - **Max Steps**, o limite de passos de cada walker.

   Para um teste rápido, use poucos episódios (por exemplo, 50).
2. Clique em **Start Simulation**. A janela mostra os alvos (X vermelho com o valor), as paredes e os walkers.
3. Quando a simulação termina, o **resumo com o vencedor aparece no terminal**. A janela continua aberta até ser fechada.

Para rodar o exemplo original, troque `projeto` por `original` no comando acima.

## O que mudou em relação ao exemplo original

Os trechos alterados estão marcados no código com `# [NOVO]` (código que não existia) e `# [ALTERADO]` (código modificado).

### `Map_Env.py` (ambiente)
- **Vários alvos com valor.** Antes havia um único alvo. Agora são sorteados alvos em posições diferentes, definidos por `target_values` (padrão: `(10, 5)`), e cada um vira a percepção `target((x, y), valor)`.
- **Alvos longe das paredes.** Nenhum alvo tem parede em cima nem nas 4 células vizinhas, e todas as células livres continuam alcançáveis.
- **Walkers longe dos alvos.** A posição inicial fica longe de todos os alvos. Se o mapa for pequeno demais para a distância exigida, ela é reduzida, para não travar.
- **Recompensa do Q-learning.** Chegar a um alvo vale o valor dele (antes era sempre 10).
- **Visão limitada.** Cada walker só percebe os alvos dentro de `vision_radius` células (padrão: 2), pela percepção `seen_target`, que pertence só a ele.
- **Captura.** Quando um walker chega a um alvo, o Map registra `captured((x, y), valor, walker, passo)` e remove o alvo do mapa. A remoção pode ser desligada com `remove_captured=False`.
- **Fim e resumo.** O Map conta os passos de cada walker, encerra a simulação quando todos os alvos são capturados e imprime o resumo (`print_summary`).

### `Walker_Ag.py` (agente)
- **Plano "conhece um alvo"** (`best_move`). Antes, o walker seguia o alvo que outro walker tinha enviado. Agora ele escolhe, entre os alvos que ele mesmo descobriu, o de maior **valor − distância** e vai até ele com A*. A escolha é refeita a cada passo, então, se o alvo some, o walker troca de alvo.
- **Plano "não conhece alvo"** (`explore`, antes `make_move`). Antes, o passo era aleatório ou aprendido. Agora o walker explora preferindo células ainda não visitadas e para quando sabe que todos os alvos já foram capturados.
- **Comunicação.**
  - Continua enviando o grafo de caminhos (`Sent_Graph`) e as paredes (`Sent_Walls`).
  - Não envia mais a localização do alvo.
  - Ao capturar, envia um anúncio `Target_Captured((x, y), valor)`.
- **Correção.** Ao receber paredes, o walker antes guardava só a primeira da lista e agora guarda todas.
- **Limite de passos.** O walker para ao atingir `max_steps`.

### `Walker_Main.py` e `Pygame_Screens.py`
- **Menu:** ganhou o campo **Max Steps**.
- **Resumo:** é impresso quando o sistema termina.
- **Tela:** desenha todos os alvos com seus valores, e os alvos capturados somem da tela.

## Regras da competição

1. **Alvos.** O mapa tem 2 alvos, de valores **10** e **5**. Os walkers não sabem onde eles estão.
2. **Descoberta.** Cada walker só enxerga um alvo quando está a até **2 células** dele (distância de Manhattan).
3. **Escolha do alvo.** Entre os alvos que conhece, o walker persegue o de maior **valor − distância**. Se não conhece nenhum, explora o mapa.
4. **Cooperação parcial.**
   - Os walkers **compartilham** os caminhos percorridos e as paredes encontradas.
   - Os walkers **não compartilham** a localização nem o valor dos alvos que descobrem.
5. **Captura.** Quem chega primeiro a um alvo o captura. O alvo sai do mapa, e o walker anuncia a captura a todos (posição e valor). Quem recebe o anúncio para de perseguir aquele alvo. O walker que capturou encerra a sua participação.
6. **Fim da simulação.** A simulação termina quando os 2 alvos forem capturados ou quando todos os walkers atingirem o limite de passos (**Max Steps**, padrão 300).
7. **Vencedor.** Vence o walker com o **maior valor total capturado**. Em caso de empate, vence quem deu **menos passos**. Se ninguém capturou nada, não há vencedor.

Exemplo de resumo:

```
==================================================
RESUMO DA SIMULAÇÃO
==================================================
Fim: todos os alvos foram capturados

Capturas:
  wk_2 capturou o alvo de valor 5 em (4, 4) no passo 6
  wk_1 capturou o alvo de valor 10 em (7, 2) no passo 13

Walkers:
  wk_1: 13 passos, valor total 10
  wk_2: 6 passos, valor total 5
  wk_3: 11 passos, valor total 0
  wk_4: 10 passos, valor total 0

Vencedor: wk_1 (valor 10, 13 passos)
==================================================
```
