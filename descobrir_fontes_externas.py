#!/usr/bin/env python3
"""Descobre novas fontes de IPTV sem importá-las automaticamente.

Consulta playlists públicas do IPTV-ORG e Free-TV, compara com canais/catalogo.txt
e produz um relatório de revisão. Nenhum stream externo é adicionado ao catálogo.
"""
from __future__ import annotations

import json
import re
import unicodedata
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
CATALOGO = ROOT / "canais" / "catalogo.txt"
RELATORIO = ROOT / "relatorio_fontes_externas.json"
PLAYLIST_CANDIDATAS = ROOT / "fontes_candidatas.m3u"

SOURCES = (
    {
        "label": "IPTV-ORG Brasil",
        "url": "https://raw.githubusercontent.com/iptv-org/iptv/master/streams/br.m3u",
    },
    {
        "label": "Free-TV Brasil",
        "url": "https://raw.githubusercontent.com/Free-TV/IPTV/master/playlists/playlist_brazil.m3u8",
    },
)

USER_AGENT = "PrismaTV-SourceDiscovery/1.0 (+https://github.com/vmclash78-create/IPTV)"
TIMEOUT = 30
MAX_PLAYLIST_BYTES = 8 * 1024 * 1024


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", value)


def fetch_playlist(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        data = response.read(MAX_PLAYLIST_BYTES + 1)
    if len(data) > MAX_PLAYLIST_BYTES:
        raise ValueError("playlist excede o limite de 8 MiB")
    return data.decode("utf-8-sig", errors="replace")


def parse_attributes(line: str) -> dict[str, str]:
    return {
        key.casefold(): value
        for key, value in re.findall(r'([\w-]+)="([^"]*)"', line)
    }


def parse_m3u(content: str, source: str) -> list[dict[str, str]]:
    lines = content.splitlines()
    entries: list[dict[str, str]] = []
    pending: dict[str, str] | None = None

    for raw in lines:
        line = raw.strip()
        if line.startswith("#EXTINF:"):
            title = line.rsplit(",", 1)[-1].strip() if "," in line else ""
            attrs = parse_attributes(line)
            title = re.sub(r"\s*\[(?:Not 24/7|Geo-blocked[^]]*)\]\s*$", "", title, flags=re.I)
            title = re.sub(r"\s*\(\d{3,4}p\)\s*$", "", title, flags=re.I)
            pending = {
                "name": title or attrs.get("tvg-name", ""),
                "category": attrs.get("group-title", "Geral"),
                "logo": attrs.get("tvg-logo", ""),
                "url": "",
                "source": source,
            }
        elif line and not line.startswith("#") and pending:
            parsed = urlparse(line)
            if parsed.scheme in ("http", "https") and parsed.netloc:
                pending["url"] = line
                if pending["name"]:
                    entries.append(pending)
            pending = None

    return entries


def read_catalog() -> tuple[set[str], set[str]]:
    if not CATALOGO.exists():
        raise FileNotFoundError(f"Catálogo não encontrado: {CATALOGO}")
    names: set[str] = set()
    urls: set[str] = set()
    current = ""
    for raw in CATALOGO.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if line.startswith("canal:"):
            current = line[6:].strip()
            if current:
                names.add(normalize(current))
        elif line.startswith("fonte:"):
            value = line[6:].strip()
            parsed = urlparse(value)
            if parsed.scheme in ("http", "https") and parsed.netloc:
                urls.add(value)
    return names, urls


def main() -> int:
    names, urls = read_catalog()
    collected: list[dict[str, str]] = []
    source_results: list[dict[str, object]] = []

    for source in SOURCES:
        try:
            parsed = parse_m3u(fetch_playlist(source["url"]), source["label"])
            source_results.append({
                "source": source["label"],
                "playlist_url": source["url"],
                "entries_read": len(parsed),
                "fetch_status": "ok",
            })
            collected.extend(parsed)
            print(f"{source['label']}: {len(parsed)} entradas lidas")
        except Exception as exc:
            source_results.append({
                "source": source["label"],
                "playlist_url": source["url"],
                "entries_read": 0,
                "fetch_status": "error",
                "error": str(exc)[:500],
            })
            print(f"AVISO {source['label']}: {exc}")

    seen_urls: set[str] = set()
    candidates: list[dict[str, str]] = []
    counts: Counter[str] = Counter()

    for item in collected:
        url = item["url"]
        if not url or url in seen_urls:
            counts["duplicatas_entre_fontes"] += 1
            continue
        seen_urls.add(url)

        if url in urls:
            counts["url_ja_existente"] += 1
            continue

        name_key = normalize(item["name"])
        if name_key in names:
            classification = "fonte_alternativa_para_canal_existente"
        else:
            classification = "canal_novo_para_revisao"

        item["classification"] = classification
        item["review_required"] = "true"
        item["stream_test"] = "nao_executado"
        item["redistribution_rights"] = "nao_verificados"
        candidates.append(item)
        counts[classification] += 1

    candidates.sort(key=lambda item: (item["source"], normalize(item["name"]), item["url"]))

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "catalog_file": "canais/catalogo.txt",
        "policy": {
            "automatic_import": False,
            "reason": (
                "Uma URL pública não comprova autorização de redistribuição. "
                "Candidatos exigem revisão de origem e direitos antes da importação."
            ),
            "stream_testing": (
                "Não executado nesta etapa: os links permanecem isolados até revisão. "
                "Após aprovação, testar com testar_canais.py."
            ),
        },
        "sources": source_results,
        "summary": {
            "catalog_channel_names": len(names),
            "catalog_urls": len(urls),
            "unique_external_urls_seen": len(seen_urls),
            "candidates_for_review": len(candidates),
            **dict(counts),
        },
        "candidates": candidates,
    }

    RELATORIO.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    m3u = ["#EXTM3U"]
    for item in candidates:
        name = item["name"].replace('"', "'")
        category = item["category"].replace('"', "'")
        logo = item["logo"].replace('"', "'")
        m3u.append(
            f'#EXTINF:-1 tvg-name="{name}" tvg-logo="{logo}" group-title="{category}",{name}'
        )
        m3u.append(item["url"])
    PLAYLIST_CANDIDATAS.write_text("\n".join(m3u) + "\n", encoding="utf-8")

    print(f"Candidatos únicos para revisão: {len(candidates)}")
    print("Nenhum canal foi adicionado a canais/catalogo.txt.")
    return 0 if any(x["fetch_status"] == "ok" for x in source_results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
