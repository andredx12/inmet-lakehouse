-- resumo as medições por hora em uma linha por estação e dia
COPY (
    SELECT
        codigo,
        uf,
        CAST(data_hora_local AS DATE)                    AS data,
        count(temperatura)                               AS horas_temperatura,
        count(chuva)                                     AS horas_chuva,
        -- só calculo o dia com pelo menos 20 horas medidas, senão posso perder a hora mais quente
        CASE WHEN count(temperatura) >= 20 THEN round(avg(temperatura), 2) END     AS temperatura_media,
        CASE WHEN count(temperatura) >= 20
             THEN round(greatest(max(temperatura_max), max(temperatura)), 1) END   AS temperatura_max,
        CASE WHEN count(temperatura) >= 20
             THEN round(least(min(temperatura_min), min(temperatura)), 1) END      AS temperatura_min,
        CASE WHEN count(chuva) >= 20 THEN round(sum(chuva), 1) END                 AS chuva_mm,
        CASE WHEN count(umidade) >= 20 THEN round(min(umidade), 0) END             AS umidade_min,
        round(max(rajada), 1)                            AS rajada_max
    FROM read_parquet('{silver}/ano={ano}/*/*.parquet', hive_partitioning = true)
    -- pelo fuso, as primeiras horas do arquivo pertencem a 31 de dezembro do ano anterior
    WHERE year(data_hora_local) = {ano}
    GROUP BY codigo, uf, data
    ORDER BY codigo, data
) TO '{destino}' (FORMAT parquet, COMPRESSION zstd);
