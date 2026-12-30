# Caça a vieses em loterias do mundo

Análise de 30/12/2026: 52 séries, 258.715 sorteios, 208 testes. A Mega-Sena é tratada à parte, em
[ESTUDO.md](ESTUDO.md), porque sua anomalia já era conhecida.

## Resposta curta

- EUA e Reino Unido: nada fora do acaso.
- Brasil: a Lotofácil foi a única a passar pela correção rigorosa. O desvio é real nos dados, mas minúsculo.
- O caso mais famoso do mundo, a bola 38 britânica, desapareceu nos sorteios seguintes.
- Nenhum viés encontrado tornaria uma aposta vantajosa.

## O que já existia

| Caso | O que houve | Lição |
|---|---|---|
| [Reino Unido, 2002](https://www.lotterypost.com/news/102721) (Haigh e Goldie) | A 38 saiu 107 vezes em 637 sorteios | Suspeita estatística sem causa física provada |
| [Canadá 6/49, 2002](https://www.sfu.ca/~lockhart/Research/Papers/GenestLockhartStephensJRSSD02.pdf) | Quase 20 anos testados com método correto | Referência para o qui-quadrado sem reposição |
| [Romênia 6/49, 2025](https://ideas.repec.org/a/blg/reveco/v77y2025i1p13-24.html) | p = 0,077 | Sem desvio significativo |
| [Pensilvânia, 1980](https://en.wikipedia.org/wiki/1980_Pennsylvania_Lottery_scandal) | Bolas adulteradas para dar 666 | Viés por fraude, descoberto pelas apostas |
| [Hot Lotto, EUA](https://en.wikipedia.org/wiki/Hot_Lotto_fraud_scandal) | Funcionário adulterou o gerador de números | Agia em poucas datas; frequência não revelaria |

Os vieses comprovados e lucrativos foram **fraudes internas**, não padrões que alguém achou no histórico.
Sobre a Mega-Sena, a busca trouxe um projeto no GitHub que também rejeitou a uniformidade (p = 0,004).
Ele pode usar os mesmos dados, então não conta como confirmação independente.

Fontes lidas em resumo de busca, não na íntegra.

## Método

Os quatro testes e a correção foram fixados antes de ver os resultados (`src/alealottery/scan.py`):

1. **Uniformidade:** alguma dezena sai demais?
2. **Persistência:** as favorecidas da primeira metade seguem favorecidas na segunda?
3. **Memória:** um sorteio influencia o seguinte?
4. **Temporário:** houve um trecho viciado?

Cada mudança de volante abre uma série nova. Com 208 testes, cerca de 10 dariam p < 0,05 por puro acaso.
Saíram 11. Por isso só conta o que passa pela correção de Benjamini-Hochberg (q < 0,05).

## Resultado

| Série | Teste | p | q |
|---|---|---|---|
| Lotofácil | temporário | 0,00020 | 0,030 |
| Lotofácil | uniformidade | 0,00028 | 0,030 |
| Lotofácil | persistência | 0,00049 | 0,034 |
| Dia de Sorte | persistência | 0,00637 | 0,331 |
| demais | | | acima de 0,69 |

Somando todas as séries de cada país, a uniformidade dá p = 0,045 no Brasil, 0,85 nos EUA e 0,72 no
Reino Unido. Essa comparação foi feita depois da varredura e a do Brasil é puxada pela Lotofácil.

### Lotofácil

- Saem mais: 20 (+3,9%), 10 e 25 (+3,4%). Saem menos: 16 (-4,5%), 08 (-3,2%).
- Não há sorteios duplicados nos dados, e os trechos do histórico concordam entre si.
- Apostar sempre nas 15 mais frequentes até então daria 9,025 acertos por concurso, contra 9,000 do acaso (p = 0,23).
- Se o desvio for todo real, a chance dos 15 acertos iria de 1 em 3,27 milhões para cerca de 1 em 2,5 milhões.

A Lotofácil é também onde é mais fácil enxergar algo: saem 15 de 25 bolas, e o teste detecta desvios
típicos de 1,1%. Na Powerball só detectaria a partir de 6,2%. "Nada encontrado" nos EUA não prova ausência de viés pequeno.

### A bola 38, reproduzida

| Período | Vezes | Esperado |
|---|---|---|
| 637 primeiros sorteios (até 30/01/2002) | 107 | 78,0 |
| 1.428 seguintes (até 2015) | 168 | 174,9 |

Quem apostasse no viés depois de ele ser descoberto não teria ganho nada.

### As anomalias brasileiras têm causa comum?

Não parece. As dezenas favorecidas da Mega-Sena não coincidem com as da Quina no mesmo período
(correlação -0,03).

## Mega-Sena: mais e menos sorteadas

Em 3.099 concursos, o esperado é 309,9 por dezena.

| Mais | Vezes | Menos | Vezes |
|---|---|---|---|
| 10 | 365 | 26 | 250 |
| 53 | 352 | 21 | 262 |
| 05 | 337 | 55 | 265 |
| 37 | 336 | 15 | 276 |
| 27 | 334 | 22 | 281 |
| 33 | 333 | 03 | 285 |
| 30 | 332 | 12 | 286 |
| 17 | 331 | 31 | 287 |
| 38 | 331 | 07 | 289 |
| 43 | 329 | 48 | 290 |

Num sorteio perfeito, a dezena mais sorteada costuma ficar entre 338 e 362, e a menos sorteada entre
257 e 281. Só a 10 e a 26 saem dessas faixas, e a 26 é a mais estranha (chance de 1,1%).

As seis favorecidas dos concursos 1550 a 3099 (10, 11, 35, 37, 38, 46) eram comuns antes disso: entre
o 1 e o 1549 ocupavam da 17ª à 52ª posição. Isso enfraquece a ideia de um vício permanente.

## O que vem agora

Duas hipóteses congeladas, cada uma com uma única leitura no fim (`alea anomalia`):

| Loteria | Concursos de prova | Chance de confirmar, se o desvio for todo real |
|---|---|---|
| Mega-Sena | 3100 a 3499 | 80% |
| Lotofácil | 3867 a 5366 | 85% |

Limites: os dados brasileiros vêm de um espelho comunitário ainda não auditado contra a Caixa
(`alea auditar`), e não sabemos qual globo ou jogo de bolas foi usado em cada sorteio. Esse registro
seria a informação mais valiosa para achar uma causa física.
