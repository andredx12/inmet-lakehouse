from datetime import datetime

import pytest

from conftest import COLUNAS, medicoes, montar_csv
from formato import ler_arquivo

MOMENTO = datetime(2018, 1, 1, 7)


@pytest.mark.parametrize("novo", [False, True])
def test_os_dois_formatos_dao_o_mesmo_resultado(novo):
    estacao, df, _ = ler_arquivo(montar_csv([(MOMENTO, medicoes())], novo))
    linha = df.row(0, named=True)
    assert estacao["codigo"] == "A701" and estacao["latitude"] == -23.5
    assert linha["data_hora_utc"] == MOMENTO
    assert linha["temperatura"] == 25.5
    assert linha["vento"] == pytest.approx(0.8)  # no arquivo vem como ,8


@pytest.mark.parametrize("vazio", ["-9999", ""])
def test_dado_faltando_vira_nulo_sem_contar_como_defeito(vazio):
    _, df, descartados = ler_arquivo(montar_csv([(MOMENTO, medicoes(temperatura=vazio))], False))
    assert df["temperatura"][0] is None
    assert descartados["temperatura"] == 0


def test_valor_impossivel_e_descartado_e_contado():
    _, df, descartados = ler_arquivo(montar_csv([(MOMENTO, medicoes(temperatura="99,9"))], True))
    assert df["temperatura"][0] is None
    assert descartados["temperatura"] == 1


@pytest.mark.parametrize("uf, hora", [("SP", 4), ("AM", 3), ("AC", 2)])
def test_hora_local_muda_com_o_estado(uf, hora):
    _, df, _ = ler_arquivo(montar_csv([(MOMENTO, medicoes())], True, uf=uf))
    assert df["data_hora_local"][0].hour == hora


def test_para_se_a_ordem_das_colunas_mudar():
    partes = COLUNAS.split(";")
    partes[0], partes[5] = partes[5], partes[0]
    with pytest.raises(ValueError, match="colunas mudaram"):
        ler_arquivo(montar_csv([(MOMENTO, medicoes())], True, colunas=";".join(partes)))
