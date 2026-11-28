# Chess-Engine

Analise partidas de xadrez clássico no navegador. O motor próprio compara o lance jogado com as alternativas legais e mostra a avaliação em peões ou a distância até um mate encontrado.

## Abrir no navegador

A versão web contém o motor, a interface e a leitura de tabuleiros em um único arquivo. [Abrir a versão web](https://kyowsaccount.github.io/Chess-Engine/). Também é possível [baixar o HTML](https://github.com/KyowsAccount/Chess-Engine/raw/refs/heads/main/docs/index.html) e abri-lo no Edge ou Chrome. Clique em **Usar exemplo** para testar. PGN e imagens são analisados no próprio navegador. A importação por link depende das permissões de acesso do site da partida.

## Executar a versão Python

Use Python 3.10 ou posterior com suporte a venv e a biblioteca de sistema Cairo (no Debian/Ubuntu, libcairo2).

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Abra o endereço local na porta 8000. O endereço padrão é 127.0.0.1. Em um ambiente de desenvolvimento remoto, use `--host 0.0.0.0` e o encaminhamento de porta do ambiente.

## Analisar

- **Partida** — cole o link público de uma partida concluída do Lichess ou Chess.com. Para usar um PGN, deixe o campo de link vazio e cole a notação em “Colar uma partida em PGN”. O botão “Usar exemplo” demonstra um mate em quatro meios-lances. Selecione um lance para comparar a jogada com a recomendação.
- **Duas imagens** — envie o tabuleiro antes e depois de um único lance. Para capturas que incluem a página inteira, arraste sobre o quadrado do tabuleiro em cada prévia. Indique a orientação das peças. Após a leitura, confira as duas posições, escolha uma peça e clique numa casa para corrigir. Informe quem joga e, quando pertinentes, os direitos de roque e a casa-alvo en passant. O programa procura uma transição legal entre as duas posições confirmadas.

O reconhecimento usa modelos de peças bidimensionais e funciona melhor com diagramas de cima e peças do estilo Cburnett. Outros temas podem exigir correção. Fotografias em perspectiva e peças físicas não foram validadas. As imagens são processadas pelo servidor da aplicação em memória.

O motor usa busca alfa-beta de três meios-lances e até quatro meios-lances adicionais de busca tática, incluindo xeques na entrada dessa busca. Uma possível Capivarada passa por uma comparação de quatro meios-lances antes das extensões táticas, salvo mate imediato do adversário. O painel mostra os componentes estáticos em peões para quem jogou. A soma orienta a busca, que também simula as respostas adversárias. Considera material, domínio central, pressão de captura, defesa de peças atacadas, posição das peças, fase da partida, par de bispos e peões dobrados ou isolados. O repertório em openings.json identifica lances de Livro. O motor assinala respostas forçadas, sacrifícios com compensação (Brilhante), lances únicos com margem de 1,5 peão (Ótimo) e oportunidades perdidas (Falta). Empates de avaliação recebem “Melhor”. Para avaliações comuns, a perda máxima em peões é 0,25 para “Excelente”, 0,60 para “Bom”, 1,20 para “Imprecisão” e 2,50 para “Erro”. Perdas maiores recebem “Capivarada”. Mates têm tratamento separado. A busca curta pode deixar passar táticas e planos profundos.

A importação precisa de acesso HTTPS a lichess.org, www.chess.com e api.chess.com. O Chess.com usa um endpoint de metadados sujeito a mudanças e, quando necessário, o arquivo mensal da API pública. O PGN colado, as imagens e o motor funcionam sem esses serviços.

As peças exibidas usam os desenhos de Colin M. L. Burnett (Cburnett), distribuídos com python-chess, sob a licença CC BY-SA 3.0. [Licença das peças](https://creativecommons.org/licenses/by-sa/3.0/)

## Testes

```sh
.venv/bin/python -m unittest discover -v
```
