from datetime import datetime
import os
from pathlib import Path
import pandas as pd
import requests
import urllib3

urllib3.disable_warnings(
    urllib3.exceptions.InsecureRequestWarning
)

# ============================================================
# CONFIGURAÇÕES
# ============================================================

API_KEY = os.getenv(
    "DYNAMOX_API_KEY",
    "dyp_k7t2wrorbFvFRrC_ji4oLKS7yUIYL_evclxaCC-OKDxumWhHsQtUmPDAI43tr-N2",
)

WORKSPACE_ID = "6055e28079c6ebc64c8ca51b"

URL = (
    f"https://api.dynamox.solutions/v1/workspaces/"
    f"{WORKSPACE_ID}/spots-connectivity"
)

HEADERS = {
    "x-api-key": API_KEY,
    "Accept": "application/json",
}

PASTA_SAIDA = Path(r"C:\Users\joaov\OneDrive")
ARQUIVO_SAIDA = PASTA_SAIDA / "Spots_Connectivity.xlsx"

# ============================================================
# CONSULTA À API
# ============================================================

try:
    print("=" * 60)
    print("CONSULTANDO API DYNAMOX")
    print("=" * 60)

    response = requests.get(
        URL,
        headers=HEADERS,
        timeout=30,
        verify=False,
    )

    print(f"\nSTATUS: {response.status_code}")

    if response.status_code != 200:
        print("\nERRO RETORNADO PELA API:")
        print(response.text)
        raise Exception(
            f"Falha na autenticação ou permissão. HTTP {response.status_code}"
        )

    dados = response.json()
    items = dados.get("data") if isinstance(dados, dict) else []

    registros = []

    for item in items or []:
        if not isinstance(item, dict):
            continue

        ultima_coleta = item.get("lastCollectionInfo")
        if not isinstance(ultima_coleta, dict):
            ultima_coleta = {}

        registros.append({
            "Spot ID": item.get("id"),
            "Spot": item.get("name"),
            "Gateway": item.get("gatewayAssociated"),
            "Data Coleta": ultima_coleta.get("collectedAt"),
            "Agente Coleta": ultima_coleta.get("collectionAgent"),
            "RSSI": item.get("rssi"),
            "Data Extração": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        })

    df = pd.DataFrame(registros)

    PASTA_SAIDA.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(
        ARQUIVO_SAIDA,
        engine="openpyxl",
    ) as writer:
        df.to_excel(
            writer,
            sheet_name="Spots",
            index=False,
        )

    print("\nSUCESSO!")
    print(f"Registros encontrados: {len(df)}")
    print(f"Arquivo gerado: {ARQUIVO_SAIDA}")

except Exception as e:
    print(f"\nERRO: {e}")