import duckdb

from conftest import horas, montar_csv
from fonte import anos_pendentes
from pipeline import montar_banco, processar_ano


def test_so_processa_o_ano_que_mudou():
    manifesto = {"2024": "a", "2025": "b"}
    assert anos_pendentes(manifesto, {2024: "a", 2025: "c", 2026: "d", 2027: None}) == [2025, 2026]


def test_grava_particionado_por_ano_e_uf(tmp_path, criar_zip):
    zip_ = criar_zip(2020, [montar_csv(horas(2020, 2), True),
                            montar_csv(horas(2020, 2), True, uf="AM", codigo="A101")])
    resumo = processar_ano(2020, zip_, tmp_path / "silver", tmp_path / "gold")
    pastas = sorted(p.parent.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("dados.parquet"))
    assert pastas == ["silver/ano=2020/uf=AM", "silver/ano=2020/uf=SP"]
    assert resumo["linhas"] == 96


def test_reprocessar_nao_duplica(tmp_path, criar_zip):
    zip_ = criar_zip(2020, [montar_csv(horas(2020, 3), True)])
    for _ in range(2):
        processar_ano(2020, zip_, tmp_path / "silver", tmp_path / "gold")
    totais = montar_banco(tmp_path / "gold", tmp_path / "gold" / "teste.duckdb")
    assert totais["diario"] == 3


def test_dia_incompleto_fica_sem_temperatura(tmp_path, criar_zip):
    # dia 1 no horário de Brasília começa às 3h do UTC e só tem 21 horas no arquivo
    linhas = horas(2020, 1) + [(m.replace(day=2), v) for m, v in horas(2020, 1, chuva="2")[:10]]
    processar_ano(2020, criar_zip(2020, [montar_csv(linhas, True)]), tmp_path / "silver", tmp_path / "gold")
    dias = duckdb.connect().execute(
        f"SELECT day(data), horas_temperatura, temperatura_max, chuva_mm "
        f"FROM '{tmp_path}/gold/diario_2020.parquet' ORDER BY 1"
    ).fetchall()
    assert dias == [(1, 24, 26.0, 6.0), (2, 7, None, None)]


def test_comparacao_acha_o_aquecimento(tmp_path, criar_zip):
    import calendar
    for ano, temperatura in [(a, "20") for a in range(2009, 2014)] + [(a, "36") for a in range(2021, 2026)]:
        dias = 366 if calendar.isleap(ano) else 365
        zip_ = criar_zip(ano, [montar_csv(horas(ano, dias, temperatura=temperatura), ano >= 2019)])
        processar_ano(ano, zip_, tmp_path / "silver", tmp_path / "gold")
    banco = tmp_path / "gold" / "teste.duckdb"
    assert montar_banco(tmp_path / "gold", banco)["comparacao"] == 1
    with duckdb.connect(str(banco)) as con:
        antes, depois, d1, d2 = con.execute(
            "SELECT max_antes, max_depois, dias35_antes, round(dias35_depois) FROM comparacao"
        ).fetchall()[0]
    assert (antes, depois, d1, d2) == (26, 36, 0, 365)


def test_tira_a_estacao_da_antartida_e_o_sensor_travado(tmp_path, criar_zip):
    zip_ = criar_zip(2020, [
        montar_csv(horas(2020, 3, temperatura="45"), True),
        montar_csv(horas(2020, 3, temperatura="-10"), True, codigo="C891", latitude="-84"),
    ])
    processar_ano(2020, zip_, tmp_path / "silver", tmp_path / "gold")
    banco = tmp_path / "gold" / "teste.duckdb"
    montar_banco(tmp_path / "gold", banco)
    with duckdb.connect(str(banco)) as con:
        assert con.execute("SELECT codigo FROM dim_estacao").fetchall() == [("A701",)]
        assert con.execute("SELECT DISTINCT codigo, temperatura_max FROM diario").fetchall() == [("A701", None)]
