# Chess-Engine

Analise partidas de xadrez clássico no navegador. O Stockfish 19 Lite compara duas variantes em uma busca contínua em WebAssembly. Nas iterações 16 e 20, a revisão verifica se o melhor lance continua o mesmo e se a jogada está entre as duas primeiras. Em posições equilibradas, pode encerrar a partir de 20 quando a perda é de até 1,2 ponto no índice e a diferença entre as duas opções fica abaixo de 10 pontos nas duas iterações. A interface informa a profundidade da última rodada válida. Sacrifícios detectados, linhas de mate e posições que falham nesses critérios seguem até 24. Quando o lance fica fora das duas variantes finais, o motor coloca o favorito e o lance jogado na mesma busca para compará-los diretamente.

Em dispositivos compatíveis, o navegador analisa até dois lances simultaneamente e mostra os resultados na ordem da partida. Ao reabrir uma partida na mesma aba, o site reutiliza até 512 avaliações concluídas com o mesmo histórico de lances.

A barra e o gráfico mostram a avaliação do Stockfish do ponto de vista das brancas, em peões. Por exemplo, +1 indica vantagem para as brancas e −1 indica vantagem para as pretas. A cor de cada lado ocupa mais espaço conforme sua vantagem aumenta. A barra indica com `M` um mate encontrado, com `#` um xeque-mate já executado e com `V` uma vitória confirmada pela base Syzygy. Para classificar cada lance, a revisão converte a avaliação em um índice inspirado na curva do Lichess e mede a queda em relação ao melhor lance.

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

O [mapa do código](CODE-MAP.md) mostra o caminho da interface até a avaliação e contém os arquivos gerados pelo Graphify.

## Testes

```sh
.venv/bin/python -m unittest discover -v
```
