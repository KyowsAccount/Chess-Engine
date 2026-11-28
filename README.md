# Chess-Engine

Analise partidas de xadrez clássico no navegador. O Stockfish 19 Lite compara o lance jogado com as alternativas legais e mostra a avaliação em peões ou a distância até um mate encontrado.

## Abrir no navegador

A versão web contém o motor, a interface e a leitura de tabuleiros em um único arquivo. [Abrir a versão web](https://kyowsaccount.github.io/Chess-Engine/). Também é possível [baixar o HTML](https://github.com/KyowsAccount/Chess-Engine/raw/refs/heads/main/docs/index.html) e abri-lo no Edge ou Chrome. Clique em **Usar exemplo** para testar. PGN e imagens são analisados no próprio navegador. A importação por link depende das permissões de acesso do site da partida.

## Executar a versão Python

Use Python 3.10 ou posterior com suporte a venv, Node.js 20 ou posterior para executar o motor e a biblioteca de sistema Cairo (no Debian/Ubuntu, libcairo2).

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Abra o endereço local na porta 8000. O endereço padrão é 127.0.0.1. Em um ambiente de desenvolvimento remoto, use `--host 0.0.0.0` e o encaminhamento de porta do ambiente.

## Analisar

- **Partida** — cole o link público de uma partida concluída do Lichess ou Chess.com. Para usar um PGN, deixe o campo de link vazio e cole a notação em “Colar uma partida em PGN”. O botão **Usar exemplo** abre um sacrifício de dama seguido de mate. Clique em um lance da tabela ou em um ponto do gráfico para rever a posição. Use ▶ para reproduzir a partida e **Ver melhor lance** para mostrar a seta do motor na posição anterior.
- **Duas imagens** — envie o tabuleiro antes e depois de um único lance. Para capturas que incluem a página inteira, arraste sobre o quadrado do tabuleiro em cada prévia. Indique a orientação das peças. Após a leitura, confira as duas posições, escolha uma peça e clique numa casa para corrigir. Informe quem joga e, quando pertinentes, os direitos de roque e a casa-alvo en passant. O programa procura uma transição legal entre as duas posições confirmadas.

O reconhecimento usa modelos de peças bidimensionais e funciona melhor com diagramas de cima e as peças do site ou do estilo Cburnett. Outros temas podem exigir correção. Fotografias em perspectiva e peças físicas não foram validadas. No GitHub Pages, a leitura acontece no navegador. Na versão Python, o servidor local processa as imagens em memória.

### Como o motor avalia um lance

O Stockfish 19 Lite compara duas variantes em WebAssembly. Nas profundidades 16 e 20, a revisão verifica se o melhor lance continua o mesmo e se a jogada está entre as duas primeiras. Em posições com índice entre 35% e 65%, ela pode terminar em 20 quando a perda é de até 1,2 ponto percentual e a diferença entre as duas opções fica abaixo de 10 pontos nas duas buscas. Sacrifícios detectados, linhas de mate e posições que falham nesses critérios seguem até 24. Quando o lance fica fora das duas variantes finais, o motor coloca o favorito e o lance jogado na mesma busca para compará-los diretamente.

Ao reabrir uma partida na mesma aba, o site reutiliza até 512 avaliações concluídas com o mesmo histórico de lances.

A barra e o gráfico usam o índice do Lichess para converter a avaliação do Stockfish em uma escala de 0 a 100. Uma avaliação de zero vale 50%. A curva leva em conta que perder um peão em uma posição equilibrada costuma importar mais do que perder um peão com uma dama de vantagem. O índice estima a vantagem prática da posição. A classificação mede a diferença entre os índices do melhor lance e da jogada, do ponto de vista do jogador.

Quando restam até sete peças, o site pode consultar a posição em FEN no serviço Syzygy do Lichess. Para posições elegíveis, a base confirma vitória, empate ou derrota com jogo perfeito e compara o resultado das alternativas. Se o serviço estiver indisponível, o Stockfish conclui a revisão localmente. A posição consultada não inclui o PGN nem os nomes dos jogadores. [Base de finais](https://github.com/lichess-org/lila-tablebase)

| Rótulo | Critério do site |
| --- | --- |
| Brilhante | Primeira escolha do motor com oferta de material por uma peça de menor valor. O lance mantém pelo menos 48% no índice, existe outra jogada legal e a segunda linha fica abaixo de 90%. |
| Ótimo | Primeira escolha em uma posição crítica. A segunda opção perde pelo menos 18 pontos percentuais e muda o prognóstico de derrota ou de vitória. |
| Melhor | Demais primeiras escolhas do Stockfish. |
| Excelente | Perda de até 2 pontos percentuais. |
| Bom | Perda acima de 2 e até 5 pontos, ou continuação que preserva um mate forçado em mais lances. |
| Imprecisão | Perda acima de 5 e até 10 pontos. |
| Erro | Perda acima de 10 e até 15 pontos. |
| Capivarada | Perda acima de 15 pontos. |

A revisão identifica mates adiados, sequências de mate perdidas e mates permitidos ao adversário. O gráfico mostra a distância calculada a partir da posição exibida.

O Lichess mede a queda na chance de vitória e distingue imprecisões, erros e capivaradas. O Chess.com descreve uma classificação por pontos esperados e dá tratamento próprio a sacrifícios e lances críticos. Os limites acima são os usados por este projeto. Os sites podem discordar, inclusive na mesma posição. [Metodologia do Lichess](https://lichess.org/page/accuracy) · [Classificação no código do Lichess](https://github.com/lichess-org/lila/blob/d1b21d37a68ac425b376ebcf176e65170b3504d7/modules/tree/src/main/Advice.scala) · [Explicação do Chess.com](https://support.chess.com/en/articles/8572705-how-are-moves-classified-what-is-a-blunder-or-brilliant-etc)

Material, domínio central, ataque e defesa descrevem a posição após o lance, da perspectiva de quem jogou. O Stockfish fornece as variantes e a avaliação em peões. O domínio conta uma vez cada casa ocupada que o adversário não ataca, com peso de 0,07 peão por casa e 0,14 em d4, e4, d5 e e5.

A identificação de livro usa posições e reconhece transposições. O site exibe o código ECO e o último nome de abertura identificado. As indicações de livro e de lance único podem acompanhar qualquer nota. A base de aberturas é distribuída em CC0. [Dados do Lichess](https://github.com/lichess-org/chess-openings/tree/48a8c0e733facfdc9a3723fe882e51ec28014074)

O motor incluído é a distribuição Stockfish.js 19.0.1, GPLv3. [Código-fonte correspondente](https://github.com/nmrugg/stockfish.js/tree/v19.0.1) · [Licença](vendor/stockfish/Copying.txt)

A importação precisa de acesso HTTPS a lichess.org, www.chess.com e api.chess.com. O Chess.com usa um endpoint de metadados sujeito a mudanças e, quando necessário, o arquivo mensal da API pública. O PGN colado, as imagens e o motor funcionam sem esses serviços.

### Ler o painel Compartilhar do Chess.com

O site tenta importar o PGN diretamente. Quando o Chess.com restringe o acesso entre sites, o Chrome ou Edge pode usar a extensão opcional do projeto. Ela abre a partida indicada numa aba temporária, procura **Compartilhar → PGN** e envia apenas a notação ao analisador. Isso depende da página e de um painel de compartilhamento acessível.

Para ativar uma vez, [baixe a extensão](https://kyowsaccount.github.io/Chess-Engine/importar-chess.zip), extraia a pasta, abra `edge://extensions` ou `chrome://extensions`, ative **Modo de desenvolvedor** e selecione **Carregar sem compactação** na pasta que contém manifest.json. Recarregue o analisador e cole o link da partida. A integração da extensão funciona no endereço oficial do GitHub Pages.

As peças angulares foram desenhadas para este projeto. O leitor de imagens também reconhece modelos de Colin M. L. Burnett (Cburnett), distribuídos com python-chess sob a licença CC BY-SA 3.0. [Licença dos modelos](https://creativecommons.org/licenses/by-sa/3.0/)

Os tempos medidos por lance e as divergências encontradas estão no [comparativo com partidas reais](REVIEW-BENCHMARK.md).

## Testes

```sh
.venv/bin/python -m unittest discover -v
```
