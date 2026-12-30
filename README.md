# AleaLottery

**Explorando os limites do acaso.**

Laboratório de análise estatística, simulação e inteligência artificial aplicada a loterias.

> An experimental lottery research platform for statistical analysis, machine learning, historical backtesting and virtual betting simulations.

Nenhuma aposta real é feita. O projeto registra apostas virtuais **antes** do sorteio e confere depois.
Ele não promete prever sorteios: mede, com controle, se alguma estratégia supera o acaso.
Os achados estão em [docs/ESTUDO.md](docs/ESTUDO.md).

## Uso

```bash
pip install -e ".[dev]"

alea odds           # probabilidades exatas
alea atualizar      # baixa concursos novos
alea testar         # os sorteios são compatíveis com o acaso?
alea backtest       # estratégias contra o histórico, sem ver o futuro
alea popularidade   # quais dezenas o público mais aposta
alea valor --premio 1e9 --arrecadacao 3.05e9
alea anomalia       # acompanha o teste congelado em 30/12/2026
alea auditar        # compara o histórico com a Caixa (exige acesso ao site dela)
```

Rotina a cada concurso:

```bash
alea atualizar && alea conferir && alea apostar
git add data ledger && git commit -m "Concurso novo" && git push
```

O `push` antes do sorteio é o que prova a data da aposta. O diário (`ledger/`) é encadeado por
hash, recusa concurso já sorteado e não deixa trocar uma aposta registrada.

## Estratégias

| Nome | Ideia | Papel |
|---|---|---|
| `aleatoria` | sorteio puro | controle |
| `quentes` / `frias` | mais / menos sorteadas em 100 concursos | crença popular |
| `atrasadas` | há mais tempo sem sair | falácia do apostador |
| `ml` | regressão sobre frequências e atraso | aprendizado de máquina |
| `impopulares` | dezenas que o público evita | dividir menos, não acertar mais |

## Outras loterias

Uma modalidade é uma entrada em `src/alealottery/games.py`. Quina, Lotofácil e Lotomania já têm as
regras e as probabilidades (`alea --jogo quina odds`), mas só a Mega-Sena teve os dados auditados.
A Dupla Sena tem dois sorteios por concurso e ainda exige mudança no modelo de dados.

## Dados

Fonte: [loteriascaixa-api](https://loteriascaixa-api.herokuapp.com), espelho comunitário dos
resultados da Caixa. A arrecadação está disponível de forma contínua a partir do concurso 1077.

Projeto educacional. Loteria tem retorno esperado negativo e pode causar dependência.
