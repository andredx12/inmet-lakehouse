import argparse
import json
import tempfile
import time
from datetime import date
from pathlib import Path

import duckdb

from fonte import anos_pendentes, baixar, ler_manifesto, versao_publicada
from silver import processar_zip

RAIZ = Path(__file__).parents[1]
SILVER = RAIZ / "data" / "silver"
GOLD = RAIZ / "data" / "gold"
BANCO = GOLD / "inmet.duckdb"
ANO_INICIAL = 2000


def rodar_sql(con, nome, **valores):
    sql = (RAIZ / "sql" / nome).read_text(encoding="utf-8")
    for chave, valor in valores.items():
        sql = sql.replace("{" + chave + "}", valor.as_posix() if isinstance(valor, Path) else str(valor))
    con.execute(sql)


def processar_ano(ano, caminho_zip, silver=SILVER, gold=GOLD):
    resumo = processar_zip(caminho_zip, ano, silver)
    gold.mkdir(parents=True, exist_ok=True)
    resumo.pop("estacoes").write_parquet(gold / f"estacoes_{ano}.parquet")
    with duckdb.connect() as con:
        rodar_sql(con, "diario.sql", silver=silver, ano=ano, destino=gold / f"diario_{ano}.parquet")
    return resumo


def montar_banco(gold=GOLD, banco=BANCO):
    with duckdb.connect(str(banco)) as con:
        rodar_sql(con, "gold.sql", gold=gold)
        repetidos = con.execute(
            "SELECT count(*) FROM (SELECT 1 FROM diario GROUP BY codigo, data HAVING count(*) > 1)"
        ).fetchall()[0][0]
        if repetidos:
            raise ValueError(f"{repetidos} dias repetidos para a mesma estação")
        return {
            tabela: con.execute(f"SELECT count(*) FROM {tabela}").fetchall()[0][0]
            for tabela in ("diario", "dim_estacao", "mensal", "comparacao")
        }


def main():
    opcoes = argparse.ArgumentParser()
    opcoes.add_argument("--desde", type=int, default=ANO_INICIAL)
    desde = opcoes.parse_args().desde

    manifesto = ler_manifesto(GOLD / "manifesto.json")
    publicados = {ano: versao_publicada(ano) for ano in range(desde, date.today().year + 1)}
    pendentes = anos_pendentes(manifesto, publicados)
    print(f"{sum(map(bool, publicados.values()))} anos no INMET, {len(pendentes)} para processar")

    for ano in pendentes:
        inicio = time.perf_counter()
        with tempfile.TemporaryDirectory() as pasta:
            resumo = processar_ano(ano, baixar(ano, Path(pasta) / f"{ano}.zip"))
        # anoto ano por ano, assim não recomeço do zero se cair no meio
        manifesto[str(ano)] = publicados[ano]
        (GOLD / "manifesto.json").write_text(json.dumps(manifesto, indent=2), encoding="utf-8")
        print(f"{ano}: {resumo['arquivos']} estações, {resumo['linhas']:,} horas, "
              f"{resumo['descartados']:,} valores fora da faixa, {time.perf_counter() - inicio:.0f}s")

    for tabela, linhas in montar_banco().items():
        print(f"{tabela}: {linhas:,} linhas")


if __name__ == "__main__":
    main()
