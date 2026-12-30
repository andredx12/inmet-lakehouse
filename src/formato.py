"""Leio os CSVs do INMET, que mudaram de formato em 2019, e devolvo tudo no mesmo padrão."""
import io
import unicodedata

import polars as pl

LINHAS_CABECALHO = 8
# as 19 colunas vêm sempre nesta ordem. Guardo só as que têm nome aqui
COLUNAS = [
    ("data", "DATA"),
    ("hora", "HORA"),
    ("chuva", "PRECIPITACAO TOTAL"),
    ("pressao", "PRESSAO ATMOSFERICA AO NIVEL"),
    (None, "PRESSAO ATMOSFERICA MAX"),
    (None, "PRESSAO ATMOSFERICA MIN"),
    ("radiacao", "RADIACAO GLOBAL"),
    ("temperatura", "TEMPERATURA DO AR"),
    (None, "TEMPERATURA DO PONTO DE ORVALHO"),
    ("temperatura_max", "TEMPERATURA MAXIMA"),
    ("temperatura_min", "TEMPERATURA MINIMA"),
    (None, "TEMPERATURA ORVALHO MAX"),
    (None, "TEMPERATURA ORVALHO MIN"),
    (None, "UMIDADE REL. MAX"),
    (None, "UMIDADE REL. MIN"),
    ("umidade", "UMIDADE RELATIVA"),
    (None, "VENTO, DIRECAO"),
    ("rajada", "VENTO, RAJADA"),
    ("vento", "VENTO, VELOCIDADE"),
]
MEDIDAS = [nome for nome, _ in COLUNAS if nome not in (None, "data", "hora")]

# fora destas faixas eu trato como defeito do sensor
FAIXAS = {
    "chuva": (0, 150),
    "pressao": (650, 1100),
    "radiacao": (0, 6000),
    "temperatura": (-15, 48),
    "temperatura_max": (-15, 48),
    "temperatura_min": (-15, 48),
    "umidade": (5, 100),
    "rajada": (0, 80),
    "vento": (0, 50),
}

# diferença para o UTC em cada estado, sem horário de verão
FUSO = {"AC": -5, "AM": -4, "RR": -4, "RO": -4, "MT": -4, "MS": -4}


def sem_acento(texto):
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().upper()


def numero(texto):
    try:
        valor = float(texto.strip().replace(",", "."))
    except ValueError:
        return None
    return None if valor == -9999 else valor


def ler_cabecalho(linhas):
    # leio pela posição, porque o texto dos rótulos muda e em 2019 veio com acento quebrado
    valores = [linha.split(";", 1)[1].strip(" ;\r") for linha in linhas]
    return {
        "regiao": valores[0], "uf": valores[1], "estacao": valores[2], "codigo": valores[3],
        "latitude": numero(valores[4]), "longitude": numero(valores[5]), "altitude": numero(valores[6]),
    }


def conferir_colunas(linha):
    """Paro se o INMET mudar a ordem das colunas, senão eu leria chuva como temperatura."""
    recebidas = [sem_acento(c) for c in linha.strip().strip(";").split(";")]
    esperadas = [prefixo for _, prefixo in COLUNAS]
    if len(recebidas) != len(esperadas) or not all(
        r.startswith(e) for r, e in zip(recebidas, esperadas)
    ):
        raise ValueError(f"As colunas mudaram: {recebidas}")


def ler_arquivo(conteudo):
    """Transformo um CSV do INMET nos dados da estação e em uma tabela por hora."""
    texto = conteudo.decode("latin-1")
    partes = texto.split("\n", LINHAS_CABECALHO + 1)
    estacao = ler_cabecalho(partes[:LINHAS_CABECALHO])
    conferir_colunas(partes[LINHAS_CABECALHO])

    nomes = [nome or f"ignorar_{i}" for i, (nome, _) in enumerate(COLUNAS)]
    bruto = pl.read_csv(
        io.StringIO(partes[LINHAS_CABECALHO + 1]), separator=";", has_header=False,
        infer_schema=False, truncate_ragged_lines=True,
        # as linhas terminam em ;, então sobra uma coluna vazia no fim
        new_columns=[*nomes, "sobra"],
    )

    medidas = [
        # às vezes 0,8 vem como ,8, então coloco o zero antes de converter
        pl.col(m).str.strip_chars().str.replace(",", ".", literal=True)
        .str.replace(r"^(-?)\.", "${1}0.").cast(pl.Float32, strict=False)
        for m in MEDIDAS
    ]
    df = bruto.select(
        pl.lit(estacao["codigo"]).alias("codigo"),
        # 2018-01-01 até 2018 e 2019/01/01 depois. Hora 00:00 até 2018 e 0000 UTC depois
        (pl.col("data").str.replace_all("/", "-") + " "
         + pl.col("hora").str.replace(":", "").str.slice(0, 4))
        .str.to_datetime("%Y-%m-%d %H%M", strict=False).alias("data_hora_utc"),
        *medidas,
    ).filter(pl.col("data_hora_utc").is_not_null())

    # até 2018 o INMET usava -9999 quando faltava o dado
    df = df.with_columns(pl.when(pl.col(m) != -9999).then(pl.col(m)).alias(m) for m in MEDIDAS)
    descartados = {
        m: df.select((~pl.col(m).is_between(*FAIXAS[m])).sum()).item() for m in MEDIDAS
    }
    df = df.with_columns(
        pl.when(pl.col(m).is_between(*FAIXAS[m])).then(pl.col(m)).alias(m) for m in MEDIDAS
    ).with_columns(
        # o dia tem que ser o do lugar, senão a noite de hoje cai na data de amanhã
        pl.col("data_hora_utc").dt.offset_by(f"{FUSO.get(estacao['uf'], -3)}h").alias("data_hora_local")
    )
    return estacao, df, descartados
