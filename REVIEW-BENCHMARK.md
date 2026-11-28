# Comparação em partidas reais

Comparamos a revisão anterior do projeto (commit `e766dee`, profundidade fixa 24) à revisão adaptativa. Os dois PGNs públicos trazem a avaliação por posição na anotação `[%eval]`. Para comparar com o Lichess, calculamos a variação do índice de vitória da perspectiva de quem jogou e aplicamos os limites públicos. Na escala de 0 a 100, as quedas de 5, 10 e 15 pontos correspondem a imprecisão, erro e capivarada. Tratamos as sequências de mate separadamente. Os PGNs fornecem as avaliações que sustentam essa referência. [Lance5500 × TryingHard87](https://lichess.org/q7ZvsdUF) · [Segunda partida](https://lichess.org/zR1sX6T9) · [Curva de vantagem](https://lichess.org/page/accuracy) · [Critérios de anotação do Lichess](https://github.com/lichess-org/lila/blob/d1b21d37a68ac425b376ebcf176e65170b3504d7/modules/tree/src/main/Advice.scala)

| Partida | Lance | Referência inferida do PGN | Antes | Agora | Profundidade final | Tempo antes → agora (s) |
| --- | --- | --- | --- | --- | ---: | ---: |
| q7ZvsdUF | 15.Nd3 | Sem marca negativa | Melhor | Melhor | 20 | 5,98 → 2,94 |
| q7ZvsdUF | 33.Nd3 | Sem marca negativa | Excelente | Excelente | 24 | 9,35 → 7,63 |
| q7ZvsdUF | 37...h6 | Sem marca negativa | Excelente | Bom | 24 | 11,66 → 13,03 |
| q7ZvsdUF | 47...g5 | Erro | Excelente | Melhor | 24 | 28,98 → 10,91 |
| q7ZvsdUF | 54.Nd2 | Capivarada | Capivarada | Capivarada | 24 | 7,02 → 7,18 |
| q7ZvsdUF | 54...Kd6 | Sem marca negativa | Ótimo | Melhor | 20 | 6,22 → 2,35 |
| q7ZvsdUF | 59.Ke3 | Imprecisão | Excelente | Excelente | 24 | 4,54 → 5,73 |
| zR1sX6T9 | 1...c5 | Sem marca negativa | Erro | Bom | 24 | 9,44 → 12,54 |
| zR1sX6T9 | 11...Be6 | Sem marca negativa | Bom | Bom | 24 | 20,17 → 24,63 |
| zR1sX6T9 | 15.Nf7+ | Sem marca negativa | Melhor | Melhor | 24 | 13,82 → 12,51 |
| zR1sX6T9 | 26.gxh4 | Capivarada (mate permitido) | Capivarada | Capivarada | 24 | 7,24 → 9,81 |
| zR1sX6T9 | 26...Qxh4+ | Mate mantido | Melhor | Melhor | 24 | 13,26 → 13,95 |

O teste selecionou finais, mates, posições tranquilas e lances em que pequenas variações em peões tendiam a produzir grandes variações no modelo anterior. Cada tempo registra uma execução local da função Python `engine.review`, usando Node e o mesmo Stockfish 19 Lite em WebAssembly com uma thread. O tempo depende do aparelho e da carga da máquina. O cache de revisões do navegador estava fora dessas medições.

Em `1...c5`, uma triagem adicional procurou o primeiro lance da segunda partida com perda inferior a 4,5 pontos na referência e uma nota negativa na busca antiga de profundidade 12. Depois medimos as duas versões de produção. A nota passou de Erro para Bom, e o índice de vantagem das brancas após o lance passou de 61% para 56%.

Em `47...g5`, manter a profundidade 24 em posições com vantagem pronunciada mudou a avaliação da posição. A jogada continuou em primeiro lugar para a busca atual. O PGN aponta uma queda entre duas posições consecutivas. Uma variante diferente, a versão do motor e o orçamento de busca podem afetar essa comparação. Em `59.Ke3`, a queda na referência ficou a cerca de 0,04 ponto percentual do limite de imprecisão.

As partidas foram escolhidas para investigar casos específicos. A amostra e os PGNs permitem conferir divergências com o Lichess. Medir a concordância com “Excelente” no Chess.com exige também exemplos com o rótulo emitido pelo próprio Chess.com.

## Reprodução

Na raiz de cada versão, baixe os PGNs com as avaliações e execute o mesmo trecho usando o ambiente Python do projeto.

```sh
curl -fsSL 'https://lichess.org/game/export/q7ZvsdUF?evals=true&clocks=false' -o /tmp/q7ZvsdUF.pgn
curl -fsSL 'https://lichess.org/game/export/zR1sX6T9?evals=true&clocks=false' -o /tmp/zR1sX6T9.pgn
.venv/bin/python - <<'PYTHON'
import time
import chess.pgn
from engine import review

samples = {
    "q7ZvsdUF": {"15.Nd3", "33.Nd3", "37...h6", "47...g5", "54.Nd2", "54...Kd6", "59.Ke3"},
    "zR1sX6T9": {"1...c5", "11...Be6", "15.Nf7+", "26.gxh4", "26...Qxh4+"},
}
for game_id, selected in samples.items():
    with open(f"/tmp/{game_id}.pgn", encoding="utf-8") as source:
        game = chess.pgn.read_game(source)
    for node in game.mainline():
        board = node.parent.board()
        turn = "." if board.turn else "..."
        label = f"{board.fullmove_number}{turn}{board.san(node.move)}"
        if label in selected:
            start = time.monotonic()
            result = review(board, node.move)
            print(label, result["label"], result.get("depth", 24), round(time.monotonic()-start, 2))
PYTHON
```
