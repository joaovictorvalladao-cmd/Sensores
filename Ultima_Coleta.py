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
    f"{WORKSPACE_ID}/gateways-connectivity"
)

HEADERS = {
    "x-api-key": API_KEY,
    "Accept": "application/json",
}

PASTA_SAIDA = Path(r"C:\Users\joaov\OneDrive")
ARQUIVO_SAIDA = PASTA_SAIDA / "Ultima_Coleta.xlsx"

# =====================================================
# EXTRAÇÃO
# =====================================================
url = BASE_URL
dados = []

while url:
    print()
    print(f"Consultando: {url}")

    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=60,
            verify=False,
        )

        print(f"Status HTTP: {response.status_code}")

        if response.status_code != 200:
            print("\nResposta da API:")
            try:
                print(response.json())
            except Exception:
                print(response.text)
            break

        payload = response.json()
        items = payload.get("data") if isinstance(payload, dict) else []

        for item in items or []:
            if not isinstance(item, dict):
                continue

            breadcrumb = " > ".join(
                [
                    recurso.get("resourceName", "")
                    for recurso in (item.get("breadcrumb") or [])
                    if isinstance(recurso, dict)
                ]
            )

            dados.append({
                "Gateway ID": item.get("id"),
                "Gateway": item.get("name"),
                "Qtd Spots": item.get("spotsAssociatedQuantity"),
                "Último Status Online": item.get("lastOnlineStatus"),
                "Última Coleta": item.get("lastCollection"),
                "Breadcrumb": breadcrumb,
            })

        # =================================================
        # PAGINAÇÃO
        # =================================================
        page_token = (
            payload.get("next_page_token")
            or payload.get("nextPageToken")
            or payload.get("pageToken")
        )

        if page_token:
            print("Próxima página encontrada")
            if str(page_token).startswith("http"):
                url = page_token
            else:
                url = (
                    f"https://api.dynamox.solutions/v1/workspaces/"
                    f"{WORKSPACE_ID}/gateways-connectivity"
                    f"?pageToken={page_token}"
                )
        else:
            print("Fim da paginação")
            url = None

    except Exception as erro:
        print()
        print("Erro:")
        print(str(erro))
        break

# =====================================================
# DATAFRAME
# =====================================================
df = pd.DataFrame(dados)

if df.empty:
    print()
    print("Nenhum gateway encontrado.")
    raise SystemExit(0)

# =====================================================
# CONVERSÃO DE DATAS
# =====================================================
df["Última Coleta"] = pd.to_datetime(
    df["Última Coleta"],
    utc=True,
    errors="coerce",
)

df["Último Status Online"] = pd.to_datetime(
    df["Último Status Online"],
    utc=True,
    errors="coerce",
)

# =====================================================
# ORDENA DA COLETA MAIS RECENTE PARA MAIS ANTIGA
# =====================================================
df.sort_values(
    by="Última Coleta",
    ascending=False,
    inplace=True,
)

# =====================================================
# MOSTRA A ÚLTIMA COLETA DO WORKSPACE
# =====================================================
if not df["Última Coleta"].isna().all():
    gateway_mais_recente = df.iloc[0]

    print()
    print("===================================")
    print("ÚLTIMA COLETA DO WORKSPACE")
    print("===================================")
    print(f"Gateway: {gateway_mais_recente['Gateway']}")
    print(f"Data Coleta UTC: {gateway_mais_recente['Última Coleta']}")
    print("===================================")

# =====================================================
# CONVERSÃO PARA HORÁRIO DE BRASÍLIA
# =====================================================
df["Última Coleta"] = (
    df["Última Coleta"]
    .dt.tz_convert("America/Sao_Paulo")
    .dt.tz_localize(None)
    .dt.strftime("%d/%m/%Y %H:%M:%S")
)

df["Último Status Online"] = (
    df["Último Status Online"]
    .dt.tz_convert("America/Sao_Paulo")
    .dt.tz_localize(None)
    .dt.strftime("%d/%m/%Y %H:%M:%S")
)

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
print("=" * 50)
print("ARQUIVO GERADO COM SUCESSO")
print("=" * 50)
print(f"Local: {ARQUIVO_SAIDA}")
print(f"Quantidade de gateways: {len(df)}")
print("=" * 50)
