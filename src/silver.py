"""Gravo os dados por hora em Parquet, particionados por ano e UF."""
import shutil
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import polars as pl

from formato import ler_arquivo


def processar_zip(caminho_zip, ano, pasta_silver):
    """Leio um ano por vez, para a memória não estourar, e troco a partição inteira."""
    por_uf, estacoes, descartados = defaultdict(list), [], Counter()
    with zipfile.ZipFile(caminho_zip) as z:
        nomes = [n for n in z.namelist() if n.upper().endswith(".CSV")]
        for nome in nomes:
            estacao, df, fora = ler_arquivo(z.read(nome))
            por_uf[estacao["uf"]].append(df)
            estacoes.append({**estacao, "ano": ano})
            descartados.update(fora)

    particao = Path(pasta_silver) / f"ano={ano}"
    shutil.rmtree(particao, ignore_errors=True)
    linhas = 0
    for uf, tabelas in por_uf.items():
        destino = particao / f"uf={uf}"
        destino.mkdir(parents=True)
        # se a mesma hora vier duas vezes, fico com a primeira
        tabela = pl.concat(tabelas).unique(["codigo", "data_hora_utc"], keep="first", maintain_order=True)
        linhas += len(tabela)
        tabela.sort("codigo", "data_hora_utc").write_parquet(destino / "dados.parquet")
    return {"arquivos": len(nomes), "linhas": linhas, "descartados": sum(descartados.values()),
            "estacoes": pl.DataFrame(estacoes, infer_schema_length=None)}
