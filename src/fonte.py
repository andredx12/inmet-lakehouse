"""Descubro o que mudou no INMET e baixo só isso."""
import json
import time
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


def baixar(ano, destino, tentativas=8):
    """A conexão com o INMET cai em arquivo grande, então continuo de onde parei."""
    destino = Path(destino)
    destino.unlink(missing_ok=True)
    total = int(requests.head(URL.format(ano=ano), timeout=60).headers["Content-Length"])
    for tentativa in range(tentativas):
        baixado = destino.stat().st_size if destino.exists() else 0
        if baixado == total:
            return destino
        if tentativa:
            print(f"{ano}: conexão caiu em {baixado / 1e6:.0f} de {total / 1e6:.0f} MB, continuo daí")
            time.sleep(min(5 * tentativa, 30))
        try:
            with requests.get(
                URL.format(ano=ano), headers={"Range": f"bytes={baixado}-"}, stream=True, timeout=120
            ) as resposta:
                resposta.raise_for_status()
                # 206 é a continuação. Se vier 200, o servidor mandou tudo de novo
                with open(destino, "ab" if resposta.status_code == 206 else "wb") as arquivo:
                    # pedaços pequenos, para perder pouco quando a conexão cair
                    for pedaco in resposta.iter_content(1 << 16):
                        arquivo.write(pedaco)
        except (requests.ConnectionError, requests.Timeout, requests.exceptions.ChunkedEncodingError):
            continue
    if destino.exists() and destino.stat().st_size == total:
        return destino
    raise ConnectionError(f"Não consegui baixar {ano} depois de {tentativas} tentativas")
