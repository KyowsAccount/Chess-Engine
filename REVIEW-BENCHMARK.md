# Revisão de partidas reais

Comparamos a versão anterior (`80277fa`) e a versão com busca iterativa contínua em oito lances de quatro partidas. Os exemplos cobrem abertura, final, resposta única, mate preservado e mate concedido. Os PGNs do Lichess contêm `[%eval]` por posição. Os do Chess.com fornecem a partida completa e, quando disponível, a precisão agregada de cada lado. Para esses jogos, a referência lance a lance vem de uma execução separada do Stockfish 19 nativo. [Lichess q7ZvsdUF](https://lichess.org/q7ZvsdUF) · [Lichess zR1sX6T9](https://lichess.org/zR1sX6T9) · [Chess.com 105809489117](https://www.chess.com/game/live/105809489117) · [Chess.com 105748760553](https://www.chess.com/game/live/105748760553)

A coluna Lichess mostra a avaliação publicada da perspectiva de quem jogou, antes e depois do lance. A coluna Stockfish 19 mostra a recomendação e as avaliações da melhor variante e do lance jogado, também da perspectiva de quem jogou. Os números são em peões. Os tempos da tabela correspondem à primeira rodada. `M+3` indica mate a favor em três lances, e `M-3` indica mate do adversário. Os valores de mate do motor se referem à posição inicial da busca.

| Partida | Lance | Nota anterior → atual | Profundidade anterior → atual | Segundos anterior → atual | Lichess PGN | Stockfish 19 nativo |
| --- | --- | --- | --- | --- | --- | --- |
| q7ZvsdUF | `15.Nd3` | Melhor → Melhor | 20 → 21 | 3,19 → 2,49 | 0,61 → 0,59 | `Nd3` (0,31 → 0,31) |
| q7ZvsdUF | `54.Nd2` | Capivarada → Capivarada | 24 → 24 | 7,79 → 8,82 | 2,13 → 0,08 | `b4` (5,18 → 0,40) |
| zR1sX6T9 | `1...c5` | Bom → Bom | 24 → 24 | 13,14 → 12,59 | -0,22 → -0,50 | `d5` (-0,23 → -0,68) |
| zR1sX6T9 | `26.gxh4` | Capivarada → Capivarada | 24 → 24 | 9,90 → 10,64 | 1,58 → M-3 | `Qg4` (0,55 → M-3) |
| 105809489117 | `39.Kxh1` | Melhor → Melhor | 24 → 24 | 2,43 → 2,18 | — | `Kxh1` (M+5 → M+5) |
| 105809489117 | `40.Nf6+` | Bom → Bom | 24 → 24 | 0,50 → 0,56 | — | `Nf6+` (M+4 → M+4) |
| 105748760553 | `53...Kd7` | Melhor → Melhor | 24 → 24 | 5,45 → 8,20 | — | `Kd7` (-4,61 → -4,61) |
| 105748760553 | `57.Ra2` | Melhor → Melhor | 24 → 24 | 1,32 → 1,09 | — | `Ra2` (M+11 → M+11) |

- Oito lances mantiveram o mesmo rótulo. A referência nativa confirmou a perda de vantagem em `54.Nd2` e o mate contra `26.gxh4`. Em `40.Nf6+`, o Stockfish 19 nativo recomenda o lance jogado com mate em 4. O Lite encontrou uma sequência mais longa e marcou **Bom**.
- Quatro lances ficaram mais rápidos. `15.Nd3` teve a maior redução absoluta nesta execução, de 3,19 s para 2,49 s, com **Melhor** nos dois casos. A mediana passou de 4,32 s para 5,35 s. O total passou de 43,72 s para 46,59 s. O final `53...Kd7` teve o maior aumento, de 5,45 s para 8,20 s. Na segunda rodada, executamos a versão atual primeiro. Cinco lances ficaram mais rápidos. O total foi de 42,73 s na versão anterior e 45,33 s na atual. A amostra e as duas rodadas neste ambiente compartilhado indicam ganhos em lances específicos.
- A API pública do Chess.com forneceu 79 meios-lances para a partida 105809489117 e 115 para 105748760553. O importador do projeto abriu a primeira por URL com `?user=hikaru&month=2024-04`. A importação da partida Lichess q7ZvsdUF abriu 125 meios-lances. A análise dos jogos do Chess.com usa uma referência independente. A API pública retornou precisão agregada para esses jogos, e os rótulos individuais do Game Review ficaram sem verificação. [API pública do Chess.com](https://www.chess.com/news/view/published-data-api)

## Lote de buscas no navegador

No Chromium deste ambiente, analisei `15.Nd3` e `54.Nd2` da partida q7ZvsdUF, `26.gxh4` da partida zR1sX6T9 e `39.Kxh1` da partida 105809489117. Cada posição foi enviada com o histórico de lances do PGN, em uma nova aba para cada rodada. A primeira rodada, com um worker, levou 27,47 s. A segunda, com dois workers, levou 17,93 s. As duas retornaram as mesmas notas e profundidades. Esse teste mede um lote de quatro posições. Os tempos da tabela acima medem buscas individuais no Python.

## Fontes técnicas e visuais

- As notas do Stockfish 19 descrevem a rede de avaliação SFNNv16, o suporte a WebAssembly e a validação mais estrita de posições e comandos UCI. A documentação que acompanha a distribuição explica `MultiPV`, `stop`, os limites de busca e o modelo WDL de disputas entre motores. [Release oficial](https://github.com/official-stockfish/Stockfish/releases/tag/sf_19) · [Documentação UCI](https://github.com/official-stockfish/Stockfish/wiki/UCI-Protocol-and-Stockfish-Commands)
- A documentação do Lichess distingue a curva usada na precisão de uma avaliação direta da posição em peões. O tabuleiro de análise mostra a interação entre posição e avaliação por lance. A videoteca oferece análises anotadas de torneios e finais como referência para apresentação das variantes. [Curva de precisão](https://lichess.org/page/accuracy) · [Tabuleiro de análise](https://lichess.org/analysis) · [Videoteca](https://lichess.org/video)

## Reproduzir

Usamos Python 3.12.14, Node 24.22.3 e Linux x86-64. As duas versões do projeto rodaram o mesmo Stockfish 19 Lite em WebAssembly com uma thread e sem rede para Syzygy nesta medição. A referência nativa usou uma thread, hash de 64 MB e orçamento de 3 milhões de nós por busca. Em uma posição com alternativas, executamos duas variantes e, quando necessário, uma busca adicional restrita ao favorito e ao lance da partida.

A partir da raiz do projeto, salve o código da revisão anterior, os PGNs e os arquivos públicos do Chess.com em uma pasta temporária.

```sh
mkdir -p /tmp/chess-review
git show 80277fa:engine.py > /tmp/chess-review/baseline.py
curl -fsSL 'https://lichess.org/game/export/q7ZvsdUF?evals=true&clocks=false' -o /tmp/chess-review/q7ZvsdUF.pgn
curl -fsSL 'https://lichess.org/game/export/zR1sX6T9?evals=true&clocks=false' -o /tmp/chess-review/zR1sX6T9.pgn
curl -fsSL 'https://api.chess.com/pub/player/hikaru/games/2024/04' -o /tmp/chess-review/hikaru.json
curl -fsSL 'https://api.chess.com/pub/player/magnuscarlsen/games/2024/04' -o /tmp/chess-review/carlsen.json
curl -fsSL 'https://github.com/official-stockfish/Stockfish/releases/download/sf_19/stockfish-linux-x86-64-universal.tar.gz' -o /tmp/chess-review/stockfish.tar.gz
tar -xzf /tmp/chess-review/stockfish.tar.gz -C /tmp/chess-review stockfish/stockfish-linux-x86-64-universal
```

```python
import io
import json
import time
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

import chess.engine
import chess.pgn
import engine as current

tmp = Path("/tmp/chess-review")
baseline = ModuleType("baseline")
baseline.__file__ = current.__file__
exec(compile((tmp / "baseline.py").read_text(), baseline.__file__, "exec"), baseline.__dict__)

samples = {
    "q7ZvsdUF": {"15.Nd3", "54.Nd2"},
    "zR1sX6T9": {"1...c5", "26.gxh4"},
    "105809489117": {"39.Kxh1", "40.Nf6+"},
    "105748760553": {"53...Kd7", "57.Ra2"},
}
archives = {"105809489117": "hikaru", "105748760553": "carlsen"}
with (
    chess.engine.SimpleEngine.popen_uci(str(tmp / "stockfish/stockfish-linux-x86-64-universal")) as native,
    patch("tablebase._fetch", return_value=None),
):
    native.configure({"Threads": 1, "Hash": 64})
    for game_id, selected in samples.items():
        if game_id in archives:
            archive = json.loads((tmp / f"{archives[game_id]}.json").read_text())
            pgn = next(game["pgn"] for game in archive["games"] if game["url"].endswith("/" + game_id))
        else:
            pgn = (tmp / f"{game_id}.pgn").read_text()
        game = chess.pgn.read_game(io.StringIO(pgn))
        assert game and not game.errors
        for node in game.mainline():
            board = node.parent.board()
            turn = "." if board.turn else "..."
            label = f"{board.fullmove_number}{turn}{board.san(node.move)}"
            if label not in selected:
                continue
            for version in (baseline, current):
                start = time.perf_counter()
                result = version.review(board, node.move)
                print(game_id, label, version.__name__, result["label"],
                      result["depth"], round(time.perf_counter() - start, 2))
            limit = chess.engine.Limit(nodes=3_000_000)
            lines = native.analyse(board, limit, multipv=min(2, board.legal_moves.count()), game=object())
            best = lines[0]
            played = next((line for line in lines if line["pv"][0] == node.move), None)
            if played is None:
                best, second = native.analyse(board, limit, multipv=2, root_moves=[best["pv"][0], node.move])
                played = best if best["pv"][0] == node.move else second
            print("Stockfish 19:", board.san(best["pv"][0]),
                  best["score"].pov(board.turn), played["score"].pov(board.turn))
```
