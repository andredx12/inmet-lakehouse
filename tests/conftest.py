import sys
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

COLUNAS = (
    "PRECIPITAÇÃO TOTAL, HORÁRIO (mm);PRESSAO ATMOSFERICA AO NIVEL DA ESTACAO, HORARIA (mB);"
    "PRESSÃO ATMOSFERICA MAX.NA HORA ANT. (AUT) (mB);PRESSÃO ATMOSFERICA MIN. NA HORA ANT. (AUT) (mB);"
    "RADIACAO GLOBAL (KJ/m²);TEMPERATURA DO AR - BULBO SECO, HORARIA (°C);TEMPERATURA DO PONTO DE ORVALHO (°C);"
    "TEMPERATURA MÁXIMA NA HORA ANT. (AUT) (°C);TEMPERATURA MÍNIMA NA HORA ANT. (AUT) (°C);"
    "TEMPERATURA ORVALHO MAX. NA HORA ANT. (AUT) (°C);TEMPERATURA ORVALHO MIN. NA HORA ANT. (AUT) (°C);"
    "UMIDADE REL. MAX. NA HORA ANT. (AUT) (%);UMIDADE REL. MIN. NA HORA ANT. (AUT) (%);"
    "UMIDADE RELATIVA DO AR, HORARIA (%);VENTO, DIREÇÃO HORARIA (gr) (° (gr));"
    "VENTO, RAJADA MAXIMA (m/s);VENTO, VELOCIDADE HORARIA (m/s);"
)


def medicoes(temperatura="25,5", chuva="0"):
    return f"{chuva};923,8;923,9;923,3;100;{temperatura};18,5;26;25;19;18,3;83;79;79;155;7,5;,8;"


def montar_csv(linhas, novo, uf="SP", codigo="A701", colunas=COLUNAS, latitude="-23,5"):
    """Monto um CSV igual ao do INMET, no formato antigo ou no de 2019 em diante."""
    cabecalho = ["REGIAO:;SE" if novo else "REGIÃO:;SE", f"UF:;{uf}", "ESTACAO:;TESTE",
                 f"CODIGO (WMO):;{codigo}", f"LATITUDE:;{latitude}", "LONGITUDE:;-46,6", "ALTITUDE:;785,64",
                 "DATA DE FUNDACAO:;25/07/06"]
    datas = "Data;Hora UTC;" if novo else "DATA (YYYY-MM-DD);HORA (UTC);"
    corpo = []
    for momento, valores in linhas:
        inicio = momento.strftime("%Y/%m/%d;%H%M UTC;" if novo else "%Y-%m-%d;%H:%M;")
        corpo.append(inicio + valores)
    return "\r\n".join([*cabecalho, datas + colunas, *corpo, ""]).encode("latin-1")


def horas(ano, dias, **valores):
    inicio = datetime(ano, 1, 1)
    return [(inicio + timedelta(hours=h), medicoes(**valores)) for h in range(24 * dias)]


@pytest.fixture
def criar_zip(tmp_path):
    def criar(ano, arquivos):
        caminho = tmp_path / f"{ano}.zip"
        with zipfile.ZipFile(caminho, "w") as z:
            for i, conteudo in enumerate(arquivos):
                z.writestr(f"{ano}/INMET_{i}.CSV", conteudo)
        return caminho
    return criar
