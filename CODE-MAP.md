# Mapa do código

Baixe o [grafo interativo](graphify-out/graph.html) e abra no navegador. A visualização carrega a biblioteca vis-network de um CDN. O [relatório](graphify-out/GRAPH_REPORT.md) e os [dados JSON](graphify-out/graph.json) também podem ser consultados diretamente.

```mermaid
flowchart LR
    UI["index.html · analyzeTurns / positionEvaluation"]
    Bridge["web/browser.js · api"]
    Worker["web/analysis.js · handle / reviewMove"]
    UCI["web/stockfish-uci.js · analyseUci"]
    Engine["Stockfish 19 Lite · WebAssembly"]
    Tablebase["web/tablebase.js · probeTablebase"]
    HTTP["app.py · analyze"]
    Python["engine.py · review / _analyse"]
    UI --> Bridge
    Bridge -->|mensagem ao worker| Worker
    Worker --> UCI --> Engine
    Worker --> Tablebase
    UI -->|HTTP na versão Python| HTTP --> Python --> Engine
```

- [index.html](index.html) renderiza tabela, gráfico e barra com `whiteCp` e `priorWhiteCp`, ou com os campos de mate e Syzygy. No grafo, `index.inline.js` contém o script dessa página nas mesmas linhas.
- [web/analysis.js](web/analysis.js) valida lances, decide quando encerrar a busca e classifica cada jogada. [web/stockfish-uci.js](web/stockfish-uci.js) coleta as variantes e envia comandos ao Stockfish.
- [app.py](app.py) recebe a revisão na versão Python, que usa [engine.py](engine.py). [web/build.py](web/build.py) embute os scripts, a biblioteca de regras e o motor dentro da página publicada.

Graphify 0.9.126 gerou o grafo com extração local `--code-only` e agrupamento `--no-label`. A entrada continha os arquivos Python e JavaScript rastreados e o script da página. O diretório `vendor`, a página compilada e dados de partidas ficaram fora. Algumas conexões que passam por mensagens, HTTP ou pela montagem da página aparecem no recorte acima porque dependem de ler o código de integração.
