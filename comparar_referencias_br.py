#!/usr/bin/env python3
"""Relatório de diferenças para catálogos brasileiros.

Não publica automaticamente streams de terceiros. Use para descobrir entradas
ausentes e submetê-las à revisão da política em docs/POLITICA_CANAIS_BR.md.
"""
from __future__ import annotations

import re
import urllib.request
from pathlib import Path

CATALOGO = Path("canais/manuais.txt")
REFERENCIAS = {
    "IPTV-BR": "https://raw.githubusercontent.com/josemtocco/IPTV-BR/main/playlist.m3u",
}

def nomes_manuais() -> set[str]:
    nomes = set()
    for linha in CATALOGO.read_text(encoding="utf-8").splitlines():
        if "|" in linha and not linha.lstrip().startswith("#"):
            nomes.add(linha.split("|", 1)[0].strip().casefold())
    return nomes

def nomes_m3u(texto: str) -> set[str]:
    return {
        linha.rsplit(",", 1)[-1].strip().casefold()
        for linha in texto.splitlines()
        if linha.startswith("#EXTINF:") and "," in linha
    }

def main() -> None:
    locais = nomes_manuais()
    for nome, url in REFERENCIAS.items():
        req = urllib.request.Request(url, headers={"User-Agent": "PrismaTV-auditor/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resposta:
            externos = nomes_m3u(resposta.read().decode("utf-8", errors="replace"))
        ausentes = sorted(externos - locais)
        print(f"{nome}: {len(externos)} canais; {len(ausentes)} ausentes no catálogo manual")
        print("\n".join(f"- {canal}" for canal in ausentes[:100]))

if __name__ == "__main__":
    main()
