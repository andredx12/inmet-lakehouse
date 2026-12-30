# INMET Lakehouse

[![Pipeline](https://github.com/andredx12/inmet-lakehouse/actions/workflows/pipeline.yml/badge.svg)](https://github.com/andredx12/inmet-lakehouse/actions/workflows/pipeline.yml)

Neste projeto eu organizei 27 anos de medições das estações automáticas do INMET, de 2000 a 2026. Li **90 milhões de horas** de dados de **703 estações**, tratei os dois formatos de arquivo que o INMET já usou e gravei tudo em Parquet particionado por ano e UF.

**A pergunta que eu quis responder:** os dias estão mais quentes no Brasil?

![Dias com 35 °C ou mais por região](figuras/dias_35_regiao.png)

## O que eu encontrei

Comparei 2009 a 2013 com 2021 a 2025, usando as mesmas 218 estações:

- **Vi que as tardes ficaram mais quentes em 206 das 218 estações**, com aumento médio de 0,66 °C.
- **Descobri que os dias com 35 °C ou mais passaram de 25,6 para 36,9 por ano.**
- **Notei o maior aumento no Centro-Oeste**, de 32 para 56 dias.

![Mudança por estação](figuras/mudanca_estacoes.png)

### Testei se o resultado se sustenta

| Comparação | Estações | Aumento da máxima | Dias com 35 °C ou mais |
|---|---:|---:|---:|
| 2009-2013 x 2021-2025 (principal) | 218 | 0,66 °C | 25,6 para 36,9 |
| 2008-2012 x 2020-2024 | 226 | 0,68 °C | 24,2 para 35,6 |
| 2010-2014 x 2018-2022 | 254 | 0,34 °C | 26,6 para 30,2 |
| Principal sem 2023 e 2024 | 167 | 0,34 °C | 23,2 para 28,5 |

A direção é a mesma em todos os testes, mas o tamanho depende dos anos que eu escolho. Parte do aumento vem de 2023 e 2024, que foram muito quentes.

Também não posso dizer a causa só com esses dados. Mudança do clima, crescimento das cidades em volta das estações e troca de equipamento podem pesar juntos.

## Como eu montei

```mermaid
flowchart LR
    A[Zips do INMET<br/>um por ano] -->|baixo só o que mudou| B[Leitura dos<br/>dois formatos]
    B --> C[silver<br/>Parquet por hora<br/>ano e UF]
    C --> D[gold<br/>resumo por dia]
    D --> E[DuckDB]
```

| Arquivo | O que faço nele |
|---|---|
| `src/fonte.py` | Verifico quais anos mudaram e baixo só esses |
| `src/formato.py` | Leio os dois formatos de CSV e deixo tudo no mesmo padrão |
| `src/silver.py` | Gravo os dados por hora, particionados por ano e UF |
| `sql/diario.sql` | Resumo as horas em uma linha por estação e dia |
| `sql/gold.sql` | Monto as tabelas finais e a comparação entre períodos |

Agendei o GitHub Actions para verificar toda semana e publicar o resultado na [Release "Dados atualizados"](https://github.com/andredx12/inmet-lakehouse/releases/tag/dados).

## Os problemas que eu tive que resolver

**Li dois formatos diferentes.** O INMET mudou os arquivos em 2019:

| | Até 2018 | De 2019 em diante |
|---|---|---|
| Data | `2018-01-01` | `2019/01/01` |
| Hora | `07:00` | `0700 UTC` |
| Dado faltando | `-9999` | campo vazio |

Nos dois, 0,8 pode vir escrito como `,8`.

**Converti o horário.** Os dados vêm em UTC. Se eu não convertesse, a noite de hoje cairia na data de amanhã. Uso o fuso de cada estado.

**Continuei os downloads que caíram.** A conexão com o INMET cai no meio de arquivos grandes. Na primeira execução isso parou o pipeline. Agora eu continuo de onde parei, em vez de baixar tudo de novo.

**Tirei uma estação da Antártida.** A Criosfera fica na latitude -84, mas está cadastrada como SP. Descobri porque "São Paulo" apareceu com -15 °C.

**Descartei sensores com defeito.** Tirei valores impossíveis e as máximas de exatos 45,0 °C, que apareceram por três dias seguidos em Salvador.

**Exigi dias completos.** Só calculo a máxima de um dia com pelo menos 20 horas medidas, senão eu poderia perder justamente a hora mais quente.

## Quanto eu economizo com a carga incremental

| Execução | Anos processados | Tempo |
|---|---:|---:|
| Primeira | 27 | 21 min 37 s |
| Seguinte, sem dado novo | 0 | 1 min 18 s |

Comparo a data e o tamanho de cada arquivo com o que anotei na última vez. Se nada mudou, não baixo.

## Como eu testei

Escrevi 17 testes com `pytest`. Neles eu monto arquivos nos dois formatos do INMET e confiro se o resultado é o mesmo. Para o download, criei um servidor que corta a conexão no meio, e foi esse teste que me mostrou um erro antes de eu usar os dados reais.

## Limitações do meu projeto

- Não use as máximas para falar de recorde. Ainda pode haver sensor com defeito abaixo de 45 °C.
- Várias estações pararam em 2020 e 2021, então nem todas entram na comparação.
- Uso um fuso por estado e não considero o horário de verão antigo.
- As estações não estão espalhadas por igual. O Norte tem só 17 na comparação.

## Como rodar o meu projeto

```bash
git clone https://github.com/andredx12/inmet-lakehouse.git
cd inmet-lakehouse
pip install -r requirements.txt
pytest
python src/pipeline.py --desde 2024
```

Com `--desde 2024` baixo cerca de 280 MB. Sem essa opção, processo os 27 anos, que somam mais de 1 GB.

Deixei a análise com os gráficos em [`notebooks/analise.ipynb`](notebooks/analise.ipynb). Nela eu uso o banco pronto, sem baixar nada do INMET.

**No Kaggle:** deixei o [notebook público](https://www.kaggle.com/code/andeklekkdk/os-dias-estao-mais-quentes-no-brasil), já com os gráficos prontos para ver.

## Tecnologias que usei

Python, Polars, DuckDB, SQL, Parquet, pytest, Matplotlib e GitHub Actions.

## De onde tirei os dados

Usei os [dados históricos anuais do INMET](https://portal.inmet.gov.br/dadoshistoricos), das estações automáticas.

## Sobre mim

Sou o **André Quintino**, estudante de Engenharia de Software na UMC.

[LinkedIn](https://www.linkedin.com/in/andre-quintino-dev) · [GitHub](https://github.com/andredx12) · [Kaggle](https://www.kaggle.com/andeklekkdk)
