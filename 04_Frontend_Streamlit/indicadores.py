"""
Nomes amigáveis dos indicadores contábeis.

O modelo e o backend trabalham com os códigos técnicos (Attr1 ... Attr10), mas o
usuário final nunca deve vê-los. Este módulo traduz esses códigos para nomes
legíveis e agrupa os indicadores em temas para organizar o formulário.

Os códigos continuam sendo usados internamente (chaves de widgets, payload da API).
"""
from __future__ import annotations

import re
from typing import Dict, Iterable, List, Tuple

# código técnico -> (nome amigável, explicação curta em linguagem simples)
INDICADORES: Dict[str, Tuple[str, str]] = {
    "Attr1": ("Rentabilidade do ativo", "Quanto de lucro líquido a empresa gera para cada real investido em ativos."),
    "Attr2": ("Endividamento geral", "Parcela do ativo financiada por dívidas. Quanto maior, mais pressão sobre o caixa."),
    "Attr3": ("Capital de giro", "Folga financeira do dia a dia, em relação ao tamanho do ativo."),
    "Attr4": ("Liquidez corrente", "Quantas vezes os bens e direitos de curto prazo cobrem as dívidas de curto prazo."),
    "Attr5": ("Autonomia de caixa (dias)", "Por quantos dias o caixa e os recebíveis sustentam as despesas operacionais."),
    "Attr6": ("Lucros retidos", "Lucros acumulados e reinvestidos, em relação ao ativo. Negativo indica prejuízo acumulado."),
    "Attr7": ("Resultado operacional (EBIT)", "Lucro da operação, antes de juros e impostos, em relação ao ativo."),
    "Attr8": ("Capital próprio sobre dívidas", "Quanto de patrimônio líquido existe para cada real de dívida total."),
    "Attr9": ("Giro do ativo", "Quanto a empresa vende para cada real investido em ativos."),
    "Attr10": ("Capital próprio sobre o ativo", "Parcela do ativo que pertence aos sócios, e não a credores."),
}

# temas usados para organizar o formulário
GRUPOS: List[Tuple[str, str, List[str]]] = [
    ("Rentabilidade", "Quanto a empresa ganha", ["Attr1", "Attr7", "Attr6"]),
    ("Endividamento e estrutura", "Quanto depende de terceiros", ["Attr2", "Attr8", "Attr10"]),
    ("Liquidez e caixa", "Capacidade de pagar as contas", ["Attr4", "Attr3", "Attr5"]),
    ("Eficiência", "Como os ativos geram vendas", ["Attr9"]),
]

_PADRAO = re.compile(r"\bAttr(\d+)\b", re.IGNORECASE)


def nome(codigo: str) -> str:
    """'Attr1' -> 'Rentabilidade do ativo'. Códigos desconhecidos voltam como vieram."""
    item = INDICADORES.get(_normalizar(codigo))
    return item[0] if item else codigo


def explicacao(codigo: str, fallback: str = "") -> str:
    item = INDICADORES.get(_normalizar(codigo))
    return item[1] if item else fallback


def humanizar(texto: str) -> str:
    """
    Troca qualquer menção a 'AttrN' dentro de um texto livre (alertas do backend,
    pontos de atenção, respostas do assistente) pelo nome amigável.

    Remove os parênteses que ficariam redundantes, ex.:
    'Prejuízo líquido (Attr1 negativo).' -> 'Prejuízo líquido.'
    """
    if not texto:
        return texto

    # '(Attr1)' ou '(Attr1 negativo)' no fim de uma frase: o nome já está no contexto
    texto = re.sub(r"\s*\(\s*Attr\d+(?:\s+[a-zA-ZÀ-ÿ]+)?\s*\)", "", texto, flags=re.IGNORECASE)

    def _sub(m: re.Match) -> str:
        return nome(f"Attr{m.group(1)}")

    return _PADRAO.sub(_sub, texto)


def agrupar(codigos: Iterable[str]) -> List[Tuple[str, str, List[str]]]:
    """
    Distribui os códigos vindos do backend nos temas acima, preservando só os que
    existem. Códigos que não pertencem a nenhum tema vão para 'Outros indicadores'.
    """
    disponiveis = list(codigos)
    usados: set = set()
    saida: List[Tuple[str, str, List[str]]] = []
    for titulo, subtitulo, lista in GRUPOS:
        presentes = [c for c in lista if c in disponiveis]
        if presentes:
            saida.append((titulo, subtitulo, presentes))
            usados.update(presentes)
    restantes = [c for c in disponiveis if c not in usados]
    if restantes:
        saida.append(("Outros indicadores", "Demais variáveis do modelo", restantes))
    return saida


def formatar_numero(valor, casas: int = 4) -> str:
    """Formata no padrão brasileiro (vírgula decimal): 0.0497 -> '0,0497'."""
    if valor is None:
        return "—"
    try:
        return f"{float(valor):.{casas}f}".rstrip("0").rstrip(".").replace(".", ",") or "0"
    except (TypeError, ValueError):
        return str(valor)


def _normalizar(codigo: str) -> str:
    m = _PADRAO.fullmatch((codigo or "").strip())
    return f"Attr{m.group(1)}" if m else codigo
