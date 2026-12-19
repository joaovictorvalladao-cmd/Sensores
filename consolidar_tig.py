!/usr/bin/env python3
"""Consolida spots e gateways da Dynamox em um JSON único para o painel TIG."""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

FUSO = ZoneInfo("America/Sao_Paulo")
WORKSPACE = "6055e28079c6ebc64c8ca51b"
BASE = f"https://api.dynamox.solutions/v1/workspaces/{WORKSPACE}"

VERDE_DIAS, VERMELHO_DIAS = 1, 7

# Caminho relativo: funciona no Windows e no Linux do Actions.
# No PC, rode a partir da raiz do repositório clonado.
SAIDA = Path(os.getenv("TIG_SAIDA", "dados/tig_dados.json"))


def chave() -> str:
    k = os.getenv("DYNAMOX_API_KEY")
    if not k:
        raise RuntimeError("Defina a variavel de ambiente DYNAMOX_API_KEY.")
    return k


def paginar(endpoint: str) -> list[dict]:
    """Percorre TODAS as páginas do endpoint."""
    itens: list[dict] = []
    url = f"{BASE}/{endpoint}"
    while url:
        r = requests.get(
            url,
            headers={"x-api-key": chave(), "Accept": "application/json"},
            timeout=60,
        )
        r.raise_for_status()
        corpo = r.json()
        itens.extend(corpo.get("data") or [])
        token = (
            corpo.get("next_page_token")
            or corpo.get("nextPageToken")
            or corpo.get("pageToken")
        )
        if not token:
            break
        url = (
            token
            if str(token).startswith("http")
            else f"{BASE}/{endpoint}?pageToken={token}"
        )
    return itens


def trilha(item: dict) -> list[str]:
    """Devolve os nomes do breadcrumb, do mais alto ao mais baixo."""
    return [
        str(r.get("resourceName", "")).strip()
        for r in (item.get("breadcrumb") or [])
        if isinstance(r, dict) and r.get("resourceName")
    ]


def dias_desde(valor) -> float | None:
    if not valor:
        return None
    dt = datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=FUSO)
    return round((datetime.now(FUSO) - dt.astimezone(FUSO)).total_seconds() / 86400, 2)


def classificar(dias: float | None) -> str:
    if dias is None:
        return "critico"
    if dias <= VERDE_DIAS:
        return "ok"
    if dias <= VERMELHO_DIAS:
        return "alerta"
    return "critico"


def normalizar_spots(itens: list[dict]) -> list[dict]:
    saida = []
    for i in itens:
        info = i.get("lastCollectionInfo") or {}
        dias = dias_desde(info.get("collectedAt"))
        partes = trilha(i)
        saida.append({
            "spot_id": i.get("id"),
            "spot": i.get("name"),
            "gateway": i.get("gatewayAssociated"),
            "ultima_coleta": info.get("collectedAt"),
            "agente": info.get("collectionAgent"),
            "rssi": i.get("rssi"),
            "breadcrumb": " > ".join(partes),
            "maquina": partes[-3] if len(partes) >= 3 else (partes[0] if partes else None),
            "equipamento": partes[-2] if len(partes) >= 2 else None,
            "componente": partes[-1] if partes else None,
            "dias": dias,
            "status": classificar(dias),
        })
    return saida


def normalizar_gateways(itens: list[dict]) -> list[dict]:
    saida = []
    for i in itens:
        dias = dias_desde(i.get("lastCollection"))
        saida.append({
            "gateway_id": i.get("id"),
            "gateway": i.get("name"),
            "qtd_spots": i.get("spotsAssociatedQuantity"),
            "ultimo_online": i.get("lastOnlineStatus"),
            "ultima_coleta": i.get("lastCollection"),
            "breadcrumb": " > ".join(trilha(i)),
            "dias": dias,
            "status": classificar(dias),
        })
    return saida


def pior_status(itens: list[dict]) -> str:
    ordem = {"ok": 0, "alerta": 1, "critico": 2}
    return max((i["status"] for i in itens), key=lambda s: ordem[s], default="ok")


def gravar(dados: dict, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=destino.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
        os.replace(tmp, destino)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    spots = normalizar_spots(paginar("spots-connectivity"))
    gateways = normalizar_gateways(paginar("gateways-connectivity"))

    nao_ok_spots = [s for s in spots if s["status"] != "ok"]
    nao_ok_gw = [g for g in gateways if g["status"] != "ok"]
    geral = pior_status(nao_ok_spots + nao_ok_gw) if (nao_ok_spots or nao_ok_gw) else "ok"

    total = len(spots)
    coletados = total - len(nao_ok_spots)

    gravar({
        "meta": {
            "gerado_em": datetime.now(FUSO).isoformat(timespec="seconds"),
            "fonte": "Dynamox API",
            "workspace": WORKSPACE,
            "total_pontos": total,
            "nao_coletados": len(nao_ok_spots),
            "gateways_sem_sinal": len(nao_ok_gw),
            "coletados_pct": round(coletados / total * 100, 2) if total else 0.0,
            "meta_coletados_pct": 92.5,
            "status_geral": geral,
            "janelas": {"verde_dias": VERDE_DIAS, "vermelho_dias": VERMELHO_DIAS},
        },
        "gateways": gateways,
        "spots": spots,
    }, SAIDA)

    print(f"OK - {len(spots)} spots, {len(gateways)} gateways")
    print(f"     {len(nao_ok_spots)} spots sem coleta | status geral: {geral}")
    print(f"     arquivo: {SAIDA}")
