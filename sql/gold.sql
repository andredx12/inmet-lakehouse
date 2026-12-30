-- deixo uma linha por estação, com o cadastro mais recente
CREATE OR REPLACE TABLE dim_estacao AS
SELECT
    codigo,
    arg_max(estacao, ano)   AS estacao,
    arg_max(uf, ano)        AS uf,
    arg_max(regiao, ano)    AS regiao,
    arg_max(latitude, ano)  AS latitude,
    arg_max(longitude, ano) AS longitude,
    arg_max(altitude, ano)  AS altitude,
    min(ano)                AS primeiro_ano,
    max(ano)                AS ultimo_ano
FROM read_parquet('{gold}/estacoes_*.parquet')
GROUP BY codigo
-- tiro a Criosfera, que fica na Antártida mas está cadastrada como SP
HAVING arg_max(latitude, ano) > -40;

-- nestas estações o sensor às vezes trava em 45,0 °C, então descarto a máxima desses dias
CREATE OR REPLACE TABLE diario AS
SELECT d.* REPLACE (
    round(CAST(d.temperatura_media AS DOUBLE), 2) AS temperatura_media,
    CASE WHEN d.temperatura_max < 44.95 THEN round(CAST(d.temperatura_max AS DOUBLE), 1) END AS temperatura_max,
    round(CAST(d.temperatura_min AS DOUBLE), 1)   AS temperatura_min,
    round(CAST(d.rajada_max AS DOUBLE), 1)        AS rajada_max
)
FROM read_parquet('{gold}/diario_*.parquet') d
JOIN dim_estacao USING (codigo);

-- calculo a média por estação e mês, só com pelo menos 20 dias válidos
CREATE OR REPLACE TABLE mensal AS
SELECT
    codigo,
    year(data)                          AS ano,
    month(data)                         AS mes,
    count(temperatura_max)              AS dias_validos,
    avg(temperatura_max)                AS temperatura_max,
    avg(temperatura_min)                AS temperatura_min,
    avg(CAST(temperatura_max >= 35 AS INTEGER)) AS parcela_dias_35
FROM diario
GROUP BY ALL
HAVING count(temperatura_max) >= 20;

-- comparo as mesmas estações e os mesmos meses em dois períodos. Exijo cada mês com
-- pelo menos 3 dos 5 anos, para um verão ou inverno faltando não puxar a média
CREATE OR REPLACE TABLE comparacao AS
WITH clima AS (
    SELECT
        codigo, mes,
        CASE WHEN ano BETWEEN 2009 AND 2013 THEN 'antes' ELSE 'depois' END AS periodo,
        avg(temperatura_max)  AS temperatura_max,
        avg(temperatura_min)  AS temperatura_min,
        avg(parcela_dias_35)  AS parcela_dias_35
    FROM mensal
    WHERE ano BETWEEN 2009 AND 2013 OR ano BETWEEN 2021 AND 2025
    GROUP BY ALL
    HAVING count(*) >= 3
),

anual AS (
    SELECT
        codigo, periodo,
        avg(temperatura_max)            AS temperatura_max,
        avg(temperatura_min)            AS temperatura_min,
        avg(parcela_dias_35) * 365.25   AS dias_35
    FROM clima
    GROUP BY codigo, periodo
    HAVING count(*) = 12
)

SELECT
    e.codigo, e.estacao, e.uf, e.regiao,
    a.temperatura_max AS max_antes,  d.temperatura_max AS max_depois,
    a.temperatura_min AS min_antes,  d.temperatura_min AS min_depois,
    a.dias_35         AS dias35_antes, d.dias_35       AS dias35_depois
FROM anual a
JOIN anual d ON d.codigo = a.codigo AND d.periodo = 'depois'
JOIN dim_estacao e ON e.codigo = a.codigo
WHERE a.periodo = 'antes';
