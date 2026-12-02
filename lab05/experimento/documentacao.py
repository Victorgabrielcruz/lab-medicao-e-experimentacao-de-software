"""Trechos canônicos do documento final, compartilhados com o dashboard (#313)."""

import re
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"


def secao(arquivo: str, titulo: str) -> str:
    """Extrai uma seção H2 até a próxima H1/H2, preservando suas subseções."""
    texto = (DOCS / arquivo).read_text(encoding="utf-8")
    marcador = f"## {titulo}"
    linhas = texto.splitlines()
    try:
        inicio = linhas.index(marcador) + 1
    except ValueError as exc:
        raise ValueError(f"Seção ausente: {arquivo}: {titulo}") from exc
    fim = next((i for i in range(inicio, len(linhas)) if re.match(r"^#{1,2} ", linhas[i])), len(linhas))
    return "\n".join(linhas[inicio:fim]).strip()


def tabela(arquivo: str, titulo: str) -> list[dict[str, str]]:
    """Lê a primeira tabela Markdown simples da seção, sem duplicar seu conteúdo."""
    linhas = [l.strip() for l in secao(arquivo, titulo).splitlines()]
    inicio = next(i for i, l in enumerate(linhas) if l.startswith("|"))
    bloco = []
    for linha in linhas[inicio:]:
        if not linha.startswith("|"):
            break
        bloco.append([c.strip().replace("**", "") for c in linha.strip("|").split("|")])
    cabecalho = bloco[0]
    if len(bloco) < 3 or any(len(l) != len(cabecalho) for l in bloco):
        raise ValueError(f"Tabela inválida: {arquivo}: {titulo}")
    return [dict(zip(cabecalho, linha)) for linha in bloco[2:]]
