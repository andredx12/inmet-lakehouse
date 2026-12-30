"""Descubro o que mudou no INMET e baixo só isso."""
import json
from pathlib import Path

import requests

URL = "https://portal.inmet.gov.br/uploads/dadoshistoricos/{ano}.zip"


def versao_publicada(ano):
    """Uso a data e o tamanho do arquivo para saber se ele mudou, sem precisar baixar."""
    resposta = requests.head(URL.format(ano=ano), timeout=60)
    if resposta.status_code == 404:
        return None
    resposta.raise_for_status()
    return f"{resposta.headers.get('Last-Modified')}|{resposta.headers.get('Content-Length')}"


def ler_manifesto(caminho):
    caminho = Path(caminho)
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else {}


def anos_pendentes(manifesto, publicados):
    return [ano for ano, versao in publicados.items() if versao and manifesto.get(str(ano)) != versao]


def baixar(ano, destino):
    with requests.get(URL.format(ano=ano), stream=True, timeout=300) as resposta:
        resposta.raise_for_status()
        with open(destino, "wb") as arquivo:
            for pedaco in resposta.iter_content(1 << 20):
                arquivo.write(pedaco)
    return destino
