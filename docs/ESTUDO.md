# Faz sentido tentar? Estudo inicial da Mega-Sena

Base: 3.099 concursos, de 11/03/1996 a 15/12/2026. Análise de 30/12/2026.

## Resposta curta

| Pergunta | Resposta |
|---|---|
| Dá para prever as dezenas de forma útil? | Não. Nenhuma estratégia superou o acaso. |
| A Mega da Virada é mais fácil de acertar? | Não. A chance por aposta é a mesma. |
| Existe algo previsível? | Sim: o comportamento dos apostadores. |
| Isso torna a aposta um bom negócio? | Não há evidência suficiente, e a chance de ganhar não muda. |

## 1. A matemática

| Acertos | Chance por aposta simples |
|---|---|
| 6 | 1 em 50.063.860 |
| 5 | 1 em 154.518 |
| 4 | 1 em 2.332 |

Com uma aposta em cada um de 156 concursos por ano, seriam cerca de 222 mil anos até ter 50% de
chance acumulada de acertar a sena. Logo, "teríamos ganhado?" quase sempre dará "não", e esse "não"
nada informa sobre a qualidade da estratégia. A medida útil é a **média de acertos**, que no acaso é 0,600.

## 2. Backtest

1.799 concursos previstos, sempre só com os anteriores, uma aposta por concurso.

| Estratégia | Média | p | p corrigido (Holm) | Quadras |
|---|---|---|---|---|
| aleatória | 0,597 | 0,856 | 1,000 | 0 |
| quentes | 0,609 | 0,601 | 1,000 | 2 |
| frias | 0,588 | 0,453 | 1,000 | 0 |
| atrasadas | 0,575 | 0,136 | 0,682 | 1 |
| ml | 0,634 | 0,042 | 0,253 | 2 |
| impopulares | 0,608 | 0,624 | 1,000 | 1 |

Isolado, o `ml` pareceria um sucesso (p = 0,042). Corrigido por termos testado seis estratégias, não
é. Para comparar: o melhor de 1.000 apostadores totalmente aleatórios faria média de 0,654.

Limite: com esse volume, vantagens abaixo de uns 8% na média de acertos passariam despercebidas.

## 3. Uma anomalia que não esperávamos

- A uniformidade das 60 dezenas falha: p = 0,003 no histórico inteiro.
- O desvio se concentra nos concursos 1550 a 3099. A 10 saiu muito mais que o esperado; a 12 e a 26, bem menos.
- Dois blocos recentes de 775 concursos concordam sobre as dezenas favorecidas (correlação 0,52).
  Em 2.000 históricos simulados, nenhum chegou a isso, mesmo contando todos os cortes examinados.

Explicações possíveis: vício físico pequeno, erro no espelho de dados ou coincidência. **Não sabemos qual.**
A Caixa recusou o acesso deste servidor, então as dezenas ainda não foram auditadas na fonte. Só os
concursos 2955 e 3099 foram comparados com a imprensa, e conferem.

O corte foi escolhido depois de ver os dados, o que infla a evidência. Por isso a hipótese foi
congelada em `src/alealottery/anomaly.py` e será julgada só pelos concursos 3100 a 3499, em uma única
leitura. Se o desvio for todo real, o teste tem cerca de 80% de chance de confirmá-lo; se só metade
for real, cerca de 40%.

Mesmo no cenário otimista, escolher as seis dezenas favorecidas levaria a chance da sena de 1 em 50
milhões para cerca de 1 em 30 milhões. Interessante como ciência, inútil como aposta.

## 4. O que é previsível: as pessoas

O prêmio é dividido. Quando saem dezenas populares, há mais ganhadores do que a arrecadação explica.
Um modelo treinado no passado previu os 609 concursos seguintes:

- Correlação entre popularidade prevista e lotação real da quadra: **0,82**.
- No terço de concursos com dezenas mais populares houve 60% mais quadras por aposta que no menos popular.
- Vale na Virada: correlação de 0,89 em 17 edições, com o modelo treinado sem elas.

Menos apostadas: 40, 50, 41, 30, 52, 31, 60, 59, 51, 39. Mais apostadas: 13, 05, 07, 03, 17, 10, 12, 09, 19, 02.

O caso extremo é a Virada de 2018 (05 10 12 18 25 33): 52 ganhadores dividiram a sena, contra
cerca de 5 esperados.

## 5. Mega da Virada: quanto vale uma aposta

Prêmio de R$ 1 bilhão e arrecadação igual à da edição anterior (R$ 3,05 bilhões), aposta de R$ 6:

| Combinação | Valor médio devolvido (só a sena) |
|---|---|
| popularidade média | R$ 1,97 |
| seis menos populares, efeito fraco | R$ 2,75 |
| seis menos populares, efeito central | R$ 5,40 |
| seis menos populares, efeito forte | R$ 9,31 |

A faixa é larga porque há poucos ganhadores de sena para calibrar (142 no período de teste). O modelo
também soma dezenas isoladas e ignora desenhos: 30, 31, 40, 41, 50 e 52 ficam juntas no volante e podem
ser mais jogadas do que ele supõe. A linha acima de R$ 6 **não** é recomendação: a média vem de um evento
de 1 em 50 milhões, e o resultado típico é perder o valor inteiro.

## 6. O que faz sentido no projeto

**Forte:** apostas pré-registradas, modelo de popularidade, teste da anomalia, comparação com jogadores
aleatórios. **Fraco:** redes neurais sobre as dezenas. Seis números por sorteio, com sinal nulo ou
minúsculo, só dão ao modelo mais espaço para decorar ruído. **Irrelevante:** estudar só a Virada: são
17 edições, com o mesmo tipo de sorteio.

## Referências

Localizadas por busca e lidas em resumo, não na íntegra:

- Joe (1993), [Tests of uniformity for sets of lotto numbers](https://ideas.repec.org/a/eee/stapro/v16y1993i3p181-188.html): a correção usada no qui-quadrado.
- Genest, Lockhart e Stephens (2002), [uniformidade na Lotto 6/49 do Canadá](https://www.sfu.ca/~lockhart/Research/Papers/GenestLockhartStephensJRSSD02.pdf).
- Baker e McHale (2009), [estudo da loteria britânica](https://ideas.repec.org/a/bla/jorssa/v172y2009i4p813-834.html): números impopulares elevam o valor esperado.
- [CNN Brasil](https://www.cnnbrasil.com.br/economia/seu-bolso/loterias/mega-da-virada-2026-sera-sorteada-em-1o-de-janeiro-de-2027-entenda/): concurso 3100 em 01/01/2027, às 11h.
