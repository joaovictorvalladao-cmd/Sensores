from datetime import datetime, timezone
import os
from pathlib import Path
import pandas as pd
import requests
import urllib3

# =====================================================
# DESABILITA AVISO SSL
# =====================================================
urllib3.disable_warnings(
    urllib3.exceptions.InsecureRequestWarning
)

# =====================================================
# CONFIGURAÇÕES
# =====================================================
API_KEY = os.getenv(
    "DYNAMOX_API_KEY",
    "dyp_k7t2wrorbFvFRrC_ji4oLKS7yUIYL_evclxaCC-OKDxumWhHsQtUmPDAI43tr-N2",
)

WORKSPACE_ID = "6055e28079c6ebc64c8ca51b"

BASE_URL = (
    f"https://api.dynamox.solutions/v1/workspaces/"
    f"{WORKSPACE_ID}/spots-connectivity"
)

HEADERS = {
    "x-api-key": API_KEY,
    "Accept": "application/json",
}

PASTA_SAIDA = Path(r"C:\Users\joaov\OneDrive")
ARQUIVO_SAIDA = PASTA_SAIDA / "Pontos_Coletados.xlsx"

# =====================================================
# RSSI
# =====================================================
def classificar_rssi(rssi):
    if pd.isna(rssi):
        return "Sem Comunicação"
    if rssi >= -65:
        return "Excelente"
    if rssi >= -75:
        return "Bom"
    if rssi >= -85:
        return "Regular"
    return "Crítico"

# =====================================================
# STATUS
# =====================================================
def status_comunicacao(dias, rssi):
    if pd.isna(rssi):
        return "Sem Comunicação"
    if pd.notna(dias) and dias > 30:
        return "Sem Comunicação"
    if rssi < -90:
        return "Comunicação Crítica"
    if rssi < -85:
        return "Comunicação Ruim"
    return "Operando"

# =====================================================
# CRITICIDADE
# =====================================================
def criticidade(rssi, dias):
    if pd.isna(rssi):
        return "P1"
    if pd.notna(dias) and dias > 30:
        return "P1"
    if rssi < -90:
        return "P1"
    if rssi < -85:
        return "P2"
    if rssi < -80:
        return "P3"
    return "Normal"

# =====================================================
# EXTRAÇÃO
# =====================================================
dados = []
url = BASE_URL

while url:
    print(f"\nConsultando: {url}")

    response = requests.get(
        url,
        headers=HEADERS,
        timeout=60,
        verify=False,
    )

    print(f"Status HTTP: {response.status_code}")

    if response.status_code != 200:
        print(response.text)
        break

    payload = response.json()

    for item in payload.get("data", []) or []:
        breadcrumb = " > ".join(
            [
                recurso.get("resourceName", "")
                for recurso in (item.get("breadcrumb") or [])
                if isinstance(recurso, dict)
            ]
        )

        last_info = item.get("lastCollectionInfo")
        if not isinstance(last_info, dict):
            last_info = {}

        ultima_coleta = last_info.get("collectedAt")
        agente = last_info.get("collectionAgent")

        dados.append({
            "Spot ID": item.get("id"),
            "Spot": item.get("name"),
            "Gateway": item.get("gatewayAssociated"),
            "Última Coleta": ultima_coleta,
            "Agente de Coleta": agente,
            "RSSI": item.get("rssi"),
            "Breadcrumb": breadcrumb,
        })

    page_token = (
        payload.get("next_page_token")
        or payload.get("nextPageToken")
        or payload.get("pageToken")
    )

    if page_token:
        if str(page_token).startswith("http"):
            url = page_token
        else:
            url = (
                f"https://api.dynamox.solutions/v1/workspaces/"
                f"{WORKSPACE_ID}/spots-connectivity"
                f"?pageToken={page_token}"
            )
    else:
        print("Fim da paginação")
        url = None

# =====================================================
# DATAFRAME
# =====================================================
df = pd.DataFrame(dados)

if df.empty:
    print("Nenhum registro retornado.")
    raise SystemExit(0)

# =====================================================
# RSSI
# =====================================================
df["RSSI"] = pd.to_numeric(df["RSSI"], errors="coerce")

# =====================================================
# DATAS
# =====================================================
df["Última Coleta"] = pd.to_datetime(
    df["Última Coleta"],
    utc=True,
    errors="coerce",
)

# =====================================================
# MOSTRAR DATAS RETORNADAS
# =====================================================
print("\n==============================")
print("SPOTS, STATUS E COLETAS")
print("==============================")

print(
    df[["Spot ID", "Spot", "Última Coleta"]]
    .sort_values(by="Última Coleta", ascending=False)
    .to_string(index=False)
)

print("==============================")

# =====================================================
# DIAS SEM COLETA
# =====================================================
agora = datetime.now(timezone.utc)
df["Dias Sem Coleta"] = (agora - df["Última Coleta"]).dt.days

# =====================================================
# STATUS RSSI
# =====================================================
df["Status RSSI"] = df["RSSI"].apply(classificar_rssi)

# =====================================================
# STATUS COMUNICAÇÃO
# =====================================================
df["Status Comunicação"] = df.apply(
    lambda x: status_comunicacao(x["Dias Sem Coleta"], x["RSSI"]),
    axis=1,
)

# =====================================================
# ONLINE / OFFLINE
# =====================================================
df["Status Spot"] = df["Status Comunicação"].apply(
    lambda x: "Offline" if x == "Sem Comunicação" else "Online"
)

# =====================================================
# CRITICIDADE
# =====================================================
df["Criticidade"] = df.apply(
    lambda x: criticidade(x["RSSI"], x["Dias Sem Coleta"]),
    axis=1,
)

# =====================================================
# RESUMO ONLINE/OFFLINE
# =====================================================
print("\n==============================")
print("RESUMO ONLINE/OFFLINE")
print("==============================")
print(df["Status Spot"].value_counts())
print("==============================")

# =====================================================
# RELATÓRIO COMPLETO
# =====================================================
print("\n==============================")
print("RELATÓRIO COMPLETO")
print("==============================")

print(
    df[
        [
            "Spot ID",
            "Spot",
            "Gateway",
            "RSSI",
            "Status RSSI",
            "Status Comunicação",
            "Status Spot",
            "Dias Sem Coleta",
            "Última Coleta",
        ]
    ]
    .sort_values(by="Última Coleta", ascending=False)
    .to_string(index=False)
)

print("==============================")

# =====================================================
# REMOVER TIMEZONE PARA EXCEL
# =====================================================
df["Última Coleta"] = (
    df["Última Coleta"]
    .dt.tz_convert("America/Sao_Paulo")
    .dt.tz_localize(None)
)

# =====================================================
# DATA EXTRAÇÃO
# =====================================================
df["Data Extração"] = datetime.now()

# =====================================================
# EXPORTAÇÃO
# =====================================================
PASTA_SAIDA.mkdir(parents=True, exist_ok=True)

df.to_excel(
    ARQUIVO_SAIDA,
    index=False,
    engine="openpyxl",
)

print()
print(f"Arquivo gerado: {ARQUIVO_SAIDA}")
print(f"Registros: {len(df)}")