"""
Interface Web (Streamlit) — Integrante 4
Formulário de Indicadores Contábeis + Diagnóstico Preditivo + Chat Textual com IA (Groq)

Execução: streamlit run app.py
"""

from __future__ import annotations

import math
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

import api_client as api
import indicadores as ind
import llm_adapter as llm

# ------------------------------------------------------------------ Configuração da página
st.set_page_config(
    page_title="FinGuard • Diagnóstico de Risco Financeiro",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="auto",
)

# O tema (cores, gradientes, vidro, sombras) fica em styles.css
_CSS = (Path(__file__).parent / "styles.css").read_text(encoding="utf-8")
st.markdown(f"<style>{_CSS}</style>", unsafe_allow_html=True)

AVISO = (
    "⚠️ **Este sistema é uma ferramenta de apoio e não substitui uma consultoria contábil ou financeira profissional.** "
    "O resultado é uma estimativa estatística baseada em indicadores informados."
)

AVISO_HTML = (
    "⚠️ <strong>Este sistema é uma ferramenta de apoio e não substitui uma consultoria contábil ou financeira profissional.</strong> "
    "O resultado é uma estimativa estatística baseada em indicadores informados."
)

EXEMPLOS = {
    "saudavel": {
        "Attr1": "0,12", "Attr2": "0,35", "Attr3": "0,30", "Attr4": "2,1",
        "Attr6": "0,20", "Attr7": "0,14", "Attr8": "1,8", "Attr9": "1,3", "Attr10": "0,65",
    },
    "risco": {
        "Attr1": "-0,08", "Attr2": "0,78", "Attr3": "-0,05", "Attr4": "0,85",
        "Attr6": "-0,10", "Attr7": "-0,04", "Attr8": "0,20", "Attr9": "0,70", "Attr10": "0,15",
    },
}

SUGESTOES = [
    "Por onde devo começar a reduzir o risco?",
    "Explique o diagnóstico em linguagem simples",
    "Quais indicadores pesam mais contra a empresa?",
    "Monte um plano de ação para 90 dias",
]

ORIGENS = {
    "local": "Resposta gerada por regras locais especializadas.",
    "local_erro": "O assistente em nuvem está indisponível; exibindo resposta analítica local por regras contábeis.",
    "groq": "Resposta gerada via Groq Cloud (Llama 3).",
}

# ------------------------------------------------------------------ Estado da sessão
ss = st.session_state
ss.setdefault("backend_url", api.BACKEND_BASE_URL)
ss.setdefault("metadata", None)
ss.setdefault("erro_metadata", None)
ss.setdefault("diagnostico", None)
ss.setdefault("consulta_chat", None)
ss.setdefault("mensagens", [])
ss.setdefault("sugestao_selecionada", None)


# ------------------------------------------------------------------ Utilidades
def html(bloco: str) -> None:
    """Renderiza HTML. Os blocos não podem ter linhas em branco nem recuo de 4 espaços (viram código no Markdown)."""
    st.markdown(bloco, unsafe_allow_html=True)


def pct(x: float, casas: int = 1) -> str:
    return f"{x * 100:.{casas}f}".replace(".", ",")


def milhar(n: float) -> str:
    return f"{int(n):,}".replace(",", ".")


def parse_decimal(texto: str) -> Tuple[Optional[float], Optional[str]]:
    """
    Converte '0,25' / '0.25' / '1.234,5' / '1,234.5' em float. Vazio -> (None, None).
    Quando há vírgula e ponto, o ÚLTIMO separador é o decimal.
    """
    t = (texto or "").strip().replace(" ", "").replace("\u2212", "-")
    if not t:
        return None, None
    if "," in t and "." in t:
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")
    elif "," in t:
        t = t.replace(",", ".")
    try:
        v = float(t)
    except ValueError:
        return None, "não é um número válido"
    if math.isnan(v) or math.isinf(v):
        return None, "valor inválido (NaN/infinito)"
    return v, None


def carregar_metadata(forcar: bool = False) -> Optional[dict]:
    if ss.metadata is None or forcar:
        try:
            ss.metadata = api.obter_atributos_modelo(ss.backend_url)
            ss.erro_metadata = None
        except api.BackendError as e:
            ss.metadata = None
            ss.erro_metadata = str(e)
    return ss.metadata


def aplicar_exemplo(chave: str) -> None:
    for k in list(ss.keys()):
        if k.startswith("ind_"):
            ss[k] = ""
    for attr, valor in EXEMPLOS[chave].items():
        ss[f"ind_{attr}"] = valor


def reconectar() -> None:
    ss.metadata = None
    ss.erro_metadata = None


def trocar_backend() -> None:
    """Chamado quando a URL muda: descarta os metadados do backend anterior."""
    ss.backend_url = (ss.get("url_input") or "").strip().rstrip("/") or api.BACKEND_BASE_URL
    reconectar()


def limpar_chat() -> None:
    ss.mensagens = ss.mensagens[:1]


def escolher_sugestao(texto: str) -> None:
    ss.sugestao_selecionada = texto


def executar_analise(nome: str, horizonte: int, contexto: str, indicadores: Dict[str, Optional[float]]) -> bool:
    empresa_id = f"emp-{uuid.uuid4().hex[:8]}"
    with st.status("Analisando indicadores financeiros...", expanded=True) as status:
        try:
            st.write("Enviando indicadores ao modelo preditivo...")
            diag = api.analisar_empresa(ss.backend_url, empresa_id, nome, horizonte, contexto, indicadores)

            st.write("Consolidando contexto analítico e pontos de atenção...")
            consulta = api.consultar_diagnostico_chat(ss.backend_url, diag["empresaId"])

            ss.diagnostico, ss.consulta_chat, ss.mensagens = diag, consulta, []

            st.write("Gerando síntese executiva com o assistente inteligente...")
            texto, origem = llm.gerar_resposta(
                "Explique o diagnóstico em linguagem simples, cite as possíveis causas do risco e dê sugestões preventivas.",
                consulta,
                [],
            )
            ss.mensagens.append({"role": "assistant", "content": texto, "origem": origem})

            status.update(label="Diagnóstico concluído com sucesso!", state="complete", expanded=False)
            return True
        except api.BackendOffline as e:
            status.update(label="Falha de conexão com o backend", state="error")
            st.error(f"🔌 {e} Verifique se o backend está em execução na porta correta.")
            return False
        except api.BackendError as e:
            status.update(label="Erro no processamento dos dados", state="error")
            st.error(f"❌ O backend recusou a requisição: {ind.humanizar(str(e))}")
            return False


# ------------------------------------------------------------------ Componentes visuais (HTML)
def marca_svg(tamanho: int = 46) -> str:
    return (
        f'<svg class="brand-mark" width="{tamanho}" height="{tamanho}" viewBox="0 0 48 48" fill="none" aria-hidden="true">'
        '<defs><linearGradient id="bm" x1="6" y1="4" x2="42" y2="44" gradientUnits="userSpaceOnUse">'
        '<stop stop-color="#38d9f5"/><stop offset=".5" stop-color="#7c83ff"/><stop offset="1" stop-color="#e467d9"/>'
        '</linearGradient></defs>'
        '<path d="M24 3 6 10v13c0 11 7.6 18.4 18 22 10.4-3.6 18-11 18-22V10L24 3Z" fill="url(#bm)"/>'
        '<path d="M24 3 6 10v13c0 11 7.6 18.4 18 22V3Z" fill="#fff" fill-opacity=".14"/>'
        '<path d="M14 29.5 21 22l5 4.5 8-9.5" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
        '<circle cx="34" cy="17" r="2.6" fill="#fff"/></svg>'
    )


def classe_risco(classificacao: str) -> str:
    return {"Baixo Risco": "baixo", "Médio Risco": "medio"}.get(classificacao, "alto")


def rotulo_risco(classificacao: str) -> str:
    return {
        "Baixo Risco": "Baixo risco de insolvência",
        "Médio Risco": "Médio risco: atenção operacional",
    }.get(classificacao, "Alto risco de insolvência")


def medidor_svg(p: float, t_medio: float, t_alto: float) -> str:
    """Medidor semicircular. O degradê acompanha as faixas de risco do modelo."""
    p = min(max(p, 0.0), 1.0)
    cx, cy, r = 120.0, 122.0, 90.0
    total = math.pi * r

    def ponto(frac: float, raio: float) -> Tuple[float, float]:
        ang = math.pi * (1 - frac)
        return cx + raio * math.cos(ang), cy - raio * math.sin(ang)

    def off(frac: float) -> float:  # posição horizontal (0..1) de uma fração do arco
        return (1 - math.cos(math.pi * frac)) / 2

    ticks = ""
    for t in (t_medio, t_alto):
        x1, y1 = ponto(t, r - 14)
        x2, y2 = ponto(t, r + 14)
        ticks += f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="rgba(255,255,255,.4)" stroke-width="1.5" stroke-linecap="round"/>'

    mx, my = ponto(p, r)
    arco = f"M {cx - r:.0f} {cy:.0f} A {r:.0f} {r:.0f} 0 0 1 {cx + r:.0f} {cy:.0f}"
    return (
        f'<svg class="gauge-svg" viewBox="0 0 240 154" role="img" aria-label="Probabilidade de insolvência: {pct(p)}%">'
        '<defs>'
        f'<linearGradient id="arcg" x1="{cx - r:.0f}" y1="0" x2="{cx + r:.0f}" y2="0" gradientUnits="userSpaceOnUse">'
        '<stop offset="0" stop-color="#34d6a0"/>'
        f'<stop offset="{off(t_medio * 0.9):.3f}" stop-color="#7be08a"/>'
        f'<stop offset="{off(t_medio):.3f}" stop-color="#fbbf4a"/>'
        f'<stop offset="{off(t_alto):.3f}" stop-color="#ff8a5c"/>'
        '<stop offset="1" stop-color="#ff4f7a"/></linearGradient>'
        '<radialGradient id="knob" cx=".35" cy=".3" r=".9"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#cfd3ff"/></radialGradient>'
        '</defs>'
        f'<path d="{arco}" fill="none" stroke="rgba(255,255,255,.07)" stroke-width="16" stroke-linecap="round"/>'
        f'<path class="gauge-arc" d="{arco}" fill="none" stroke="url(#arcg)" stroke-width="16" stroke-linecap="round" '
        f'style="--len:{total * p:.2f}; filter: drop-shadow(0 0 9px var(--halo));"/>'
        f'{ticks}'
        f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="11" fill="var(--halo)" opacity=".35"/>'
        f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="7" fill="url(#knob)" stroke="rgba(10,12,32,.9)" stroke-width="2"/>'
        f'<text class="gauge-value" x="{cx:.0f}" y="112" text-anchor="middle">{pct(p)}%</text>'
        f'<text class="gauge-label" x="{cx:.0f}" y="136" text-anchor="middle">chance estimada de insolvência</text>'
        '</svg>'
    )


def cartao_medidor(diag: dict, meta: dict) -> str:
    classe = classe_risco(diag["classificacaoRisco"])
    t_med = float(meta.get("threshold_medio_risco", 0.35))
    t_alto = float(meta.get("threshold_alto_risco", 0.60))
    return (
        f'<div class="glass gauge-card {classe}">'
        f'<span class="risk-pill {classe}">{rotulo_risco(diag["classificacaoRisco"])}</span>'
        f'{medidor_svg(diag["probabilidadeInsolvencia"], t_med, t_alto)}'
        '<div class="gauge-legend">'
        f'<span><i style="background:#34d6a0"></i>Baixo: até {pct(t_med, 0)}%</span>'
        f'<span><i style="background:#fbbf4a"></i>Médio: {pct(t_med, 0)}% a {pct(t_alto, 0)}%</span>'
        f'<span><i style="background:#ff6b8b"></i>Alto: acima de {pct(t_alto, 0)}%</span>'
        '</div></div>'
    )


def cartoes_resumo(diag: dict, meta: dict, motor: str, situacao: str) -> str:
    p_ins, p_sau = diag["probabilidadeInsolvencia"], diag["probabilidadeSaudavel"]
    t_med = float(meta.get("threshold_medio_risco", 0.35))
    n_total = len(diag.get("indicadoresProcessados", {})) or len(meta["feature_names"])
    n_imp = len(diag.get("atributosImputados", []))
    informado = diag.get("percentualIndicadoresInformados", 100)
    return (
        '<div class="stat-grid">'
        f'<div class="stat {"hot" if p_ins >= t_med else ""}"><span class="stat-label">Probabilidade de insolvência</span>'
        f'<span class="stat-value">{pct(p_ins)}<small>%</small></span><span class="stat-foot">estimada pelo modelo</span></div>'
        f'<div class="stat {"cool" if p_sau > 0.5 else ""}"><span class="stat-label">Probabilidade de estabilidade</span>'
        f'<span class="stat-value">{pct(p_sau)}<small>%</small></span><span class="stat-foot">chance de seguir saudável</span></div>'
        f'<div class="stat"><span class="stat-label">Horizonte da projeção</span>'
        f'<span class="stat-value">{diag["horizonteAnos"]}<small>ano(s)</small></span><span class="stat-foot">período avaliado</span></div>'
        f'<div class="stat"><span class="stat-label">Indicadores informados</span>'
        f'<span class="stat-value">{informado:g}<small>%</small></span><span class="stat-foot">{n_total - n_imp} de {n_total} preenchidos</span></div>'
        f'<div class="stat wide"><span class="stat-label">Situação prevista</span>'
        f'<span class="stat-value" style="font-size:1.25rem">{situacao}</span><span class="stat-foot">Motor preditivo: {motor}</span></div>'
        '</div>'
    )


def lista_atencao(pontos: List[str]) -> str:
    icone = (
        '<svg class="ico" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
        'stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 2 20h20L12 3Z"/><path d="M12 10v4M12 17.5v.01"/></svg>'
    )
    itens = "".join(f'<div class="attn-item">{icone}<span>{ind.humanizar(p)}</span></div>' for p in pontos)
    return f'<div class="attn">{itens}</div>'


def barras_importancia(importancias: Dict[str, float], limite: int = 6) -> str:
    top = sorted(importancias.items(), key=lambda kv: kv[1], reverse=True)[:limite]
    maior = max((v for _, v in top), default=1) or 1
    linhas = "".join(
        f'<div class="bar-row"><span>{ind.nome(k)}</span>'
        f'<div class="bar-track"><div class="bar-fill" style="width:{v / maior * 100:.0f}%"></div></div>'
        f'<em>{pct(v)}%</em></div>'
        for k, v in top
    )
    return f'<div class="bars">{linhas}</div>'


def titulo_secao(titulo: str, detalhe: str = "") -> None:
    extra = f"<small>{detalhe}</small>" if detalhe else ""
    html(f'<div class="section-title">{titulo}{extra}</div>')


# ------------------------------------------------------------------ Barra lateral
with st.sidebar:
    html(
        f'<div class="side-brand">{marca_svg(38)}'
        '<div><b>FinGuard</b><small>Diagnóstico de risco empresarial</small></div></div>'
    )
    st.text_input("URL do backend (REST API)", value=ss.backend_url, key="url_input", on_change=trocar_backend)

    st.button(":material/sync: Reconectar", on_click=reconectar, width="stretch")
    st.button(":material/cleaning_services: Limpar conversa do chat", on_click=limpar_chat, width="stretch")

    meta = carregar_metadata()
    if meta:
        html(
            '<div class="status-pill"><span class="dot on"></span>'
            f'<div><b>Backend conectado</b><span class="sub">{len(meta["feature_names"])} indicadores contábeis</span></div></div>'
        )
    else:
        detalhe = ind.humanizar(ss.get("erro_metadata") or "Sem resposta do servidor")
        html(
            '<div class="status-pill"><span class="dot off"></span>'
            f'<div><b>Backend offline</b><span class="sub">{detalhe}</span></div></div>'
        )

    estado_ia = llm.status_assistente()
    if estado_ia == "groq":
        html('<div class="status-pill"><span class="dot on"></span><div><b>Assistente de IA ativo</b><span class="sub">Groq Cloud (Llama 3)</span></div></div>')
    elif estado_ia == "sem_chave":
        html('<div class="status-pill"><span class="dot mid"></span><div><b>Assistente em modo local</b><span class="sub">Defina GROQ_API_KEY para ativar a IA em nuvem</span></div></div>')
    else:
        html('<div class="status-pill"><span class="dot mid"></span><div><b>Assistente em modo local</b><span class="sub">Respostas por regras contábeis</span></div></div>')

    info_modelo = (meta or {}).get("modelo_informacoes") or {}
    metricas = info_modelo.get("metricas_teste") or {}
    roc = metricas.get("ROC-AUC")
    total_amostras = (info_modelo.get("quantidade_amostras_treinamento") or 0) + (info_modelo.get("quantidade_amostras_teste") or 0)
    st.caption(f"{info_modelo.get('nome_modelo', 'Random Forest')} treinado na base Polish Companies Bankruptcy.")
    st.caption("Projeto Integrador IV")


# ------------------------------------------------------------------ Cabeçalho (hero)
stats_hero = ""
if meta:
    stats_hero += f'<div class="hero-stat"><b>{len(meta["feature_names"])}</b><span>indicadores analisados</span></div>'
    if roc is not None:
        stats_hero += f'<div class="hero-stat"><b>{f"{roc:.2f}".replace(".", ",")}</b><span>ROC-AUC do modelo</span></div>'
    if total_amostras:
        stats_hero += f'<div class="hero-stat"><b>{f"{total_amostras / 1000:.1f}".replace(".", ",")} mil</b><span>empresas na base</span></div>'

html(
    '<div class="hero"><div class="hero-main">'
    f'<div class="hero-brand">{marca_svg(52)}<h1 class="hero-title">FinGuard Analytics</h1></div>'
    '<p class="hero-sub">Descubra cedo se sua empresa corre risco de insolvência. '
    'Informe seus indicadores contábeis, veja o diagnóstico do modelo preditivo e converse com um assistente '
    'que explica o resultado em linguagem simples.</p></div>'
    f'<div class="hero-stats">{stats_hero}</div></div>'
)

# Aviso legal obrigatório (topo)
st.warning(AVISO)

if not meta:
    html(
        '<div class="glass empty"><h3>Backend não encontrado</h3>'
        '<p>O diagnóstico depende do serviço de análise. Inicie o backend e clique em Reconectar na barra lateral.</p>'
        '<code>python 02_Backend_Integracao/backend_service.py 5000</code></div>'
    )
    st.error("Não foi possível carregar os atributos do modelo. Inicie o backend e clique em **Reconectar** na barra lateral.")
    st.stop()


# ------------------------------------------------------------------ Formulário financeiro
with st.expander(":material/edit_note: Dados e indicadores da empresa", expanded=ss.diagnostico is None):
    st.markdown("Comece por um exemplo pronto ou preencha os indicadores da sua empresa.")
    col_ex1, col_ex2 = st.columns(2)
    col_ex1.button(":material/trending_up: Exemplo: empresa saudável", on_click=aplicar_exemplo, args=("saudavel",), width="stretch")
    col_ex2.button(":material/trending_down: Exemplo: empresa em risco", on_click=aplicar_exemplo, args=("risco",), width="stretch")

    with st.form("form_dados"):
        col_n, col_h = st.columns([3, 1])
        nome = col_n.text_input("Razão social / nome da empresa", value="Minha Empresa LTDA", max_chars=100)
        horizonte = col_h.selectbox("Horizonte da projeção", [1, 2, 3, 4, 5], index=0, format_func=lambda a: f"{a} ano" if a == 1 else f"{a} anos",
                                    help="Quantos anos à frente avaliar a probabilidade de risco.")

        contexto = st.text_area(
            "Contexto operacional e de mercado (opcional)",
            max_chars=500,
            height=80,
            placeholder="Ex.: Tivemos queda de 25% no faturamento nos últimos 6 meses, com aumento nas despesas financeiras e estoque acumulado.",
        )

        st.markdown(
            "**Indicadores financeiros.** Aceita vírgula ou ponto (`0,25` ou `0.25`). "
            "Campos em branco recebem a mediana do setor."
        )

        for titulo_g, sub_g, codigos in ind.agrupar(meta["feature_names"]):
            html(f'<div class="group-head"><b>{titulo_g}</b><span>{sub_g}</span></div>')
            cols = st.columns(3)
            for i, attr in enumerate(codigos):
                formula = meta["feature_descriptions"].get(attr, "")
                mediana = meta["medians"].get(attr)
                ajuda = ind.explicacao(attr, formula)
                if formula:
                    ajuda = f"{ajuda}\n\nFórmula: {formula}"
                cols[i % 3].text_input(
                    ind.nome(attr),
                    key=f"ind_{attr}",
                    placeholder=f"Mediana: {ind.formatar_numero(mediana)}",
                    help=ajuda,
                )

        enviado = st.form_submit_button("Analisar risco", type="primary", width="stretch")

    if enviado:
        erros: List[str] = []
        indicadores: Dict[str, Optional[float]] = {}
        for attr in meta["feature_names"]:
            valor, erro = parse_decimal(ss.get(f"ind_{attr}", ""))
            if erro:
                erros.append(f"**{ind.nome(attr)}**: {erro}.")
            indicadores[attr] = valor

        if not nome.strip():
            erros.append("**Nome da empresa** é obrigatório.")
        if not erros and all(v is None for v in indicadores.values()):
            erros.append("Informe pelo menos um indicador financeiro.")

        if erros:
            st.error("Corrija os campos abaixo para continuar:\n\n" + "\n".join(f"- {e}" for e in erros))
        else:
            if executar_analise(nome.strip(), int(horizonte), contexto.strip(), indicadores):
                st.rerun()


# ------------------------------------------------------------------ Painel de diagnóstico
diag = ss.diagnostico
if diag:
    titulo_secao("Diagnóstico financeiro", diag["nomeEmpresa"])

    classe_txt = "Alerta de insolvência" if diag["classePrevista"] == 1 else "Saudável / baixo risco"
    modo_exec = diag.get("modoExecucao", "Heurístico")
    modo_txt = "Random Forest (modelo treinado)" if "RandomForest" in modo_exec else modo_exec

    html(f'<div class="diag-grid">{cartao_medidor(diag, meta)}{cartoes_resumo(diag, meta, modo_txt, classe_txt)}</div>')

    # alertas de validação enviados pelo backend
    for alerta in diag.get("alertasValidacao", []):
        st.warning(ind.humanizar(alerta))

    if diag.get("atributosImputados"):
        nomes_imp = "".join(f'<span class="chip">{ind.nome(a)}</span>' for a in diag["atributosImputados"])
        n_imp = len(diag["atributosImputados"])
        st.info(f"{n_imp} indicador(es) não preenchido(s) receberam a mediana da base histórica. Isso reduz a precisão do diagnóstico.")
        html(f'<div class="chips" style="margin-top:-4px">{nomes_imp}</div>')

    if diag.get("pontosDeAtencao"):
        titulo_secao("Pontos de atenção", "o que mais pesa contra a empresa")
        html(lista_atencao(diag["pontosDeAtencao"]))

    st.write("")
    with st.expander(":material/table_chart: Indicadores utilizados e comparação com a mediana"):
        imput = set(diag.get("atributosImputados", []))
        tabela = []
        for k, v in diag["indicadoresProcessados"].items():
            tabela.append({
                "Indicador": ind.nome(k),
                "O que mede": meta["feature_descriptions"].get(k, ""),
                "Valor utilizado": ind.formatar_numero(v),
                "Mediana de referência": ind.formatar_numero(meta["medians"].get(k, 0.0)),
                "Origem": "Mediana (preenchido automaticamente)" if k in imput else "Informado por você",
            })
        st.dataframe(pd.DataFrame(tabela), hide_index=True, width="stretch")

    importancias = (meta.get("modelo_informacoes") or {}).get("importancia_atributos")
    if importancias:
        with st.expander(":material/insights: O que o modelo mais considera ao decidir"):
            st.caption("Peso de cada indicador na decisão do modelo, medido no treinamento.")
            html(barras_importancia(importancias))


# ------------------------------------------------------------------ Chat com IA
titulo_secao("Consultor IA", "tire dúvidas sobre o diagnóstico")

if not diag:
    st.info("Faça a primeira análise acima para liberar o chat com o assistente.")
else:
    cols_s = st.columns(2)
    for i, sug in enumerate(SUGESTOES):
        cols_s[i % 2].button(sug, key=f"sug_{i}", on_click=escolher_sugestao, args=(sug,), width="stretch")

# O histórico fica num container acima do campo de texto. O campo é inline (dentro de um
# container) de propósito: um st.chat_input solto no corpo da página fica fixo no rodapé e
# faz o Streamlit abrir a tela rolada até o fim, escondendo o cabeçalho e o formulário.
caixa_historico = st.container()
with st.container():
    prompt = st.chat_input("Pergunte sobre o diagnóstico (ex.: por onde começar a reduzir o risco?)", disabled=not diag)

if not prompt and ss.sugestao_selecionada:
    prompt = ss.sugestao_selecionada
ss.sugestao_selecionada = None

with caixa_historico:
    for m in ss.mensagens:
        with st.chat_message(m["role"]):
            st.markdown(ind.humanizar(m["content"]))
            if m.get("origem") in ORIGENS:
                st.caption(ORIGENS[m["origem"]])

    if prompt:
        ok, msg_erro = llm.validar_mensagem(prompt)
        if not ok:
            st.error(msg_erro)
        else:
            with st.chat_message("user"):
                st.markdown(prompt)

            historico = [{"role": m["role"], "content": m["content"]} for m in ss.mensagens]
            with st.chat_message("assistant"):
                with st.spinner("O consultor está elaborando as orientações..."):
                    texto, origem = llm.gerar_resposta(prompt.strip(), ss.consulta_chat, historico)
                st.markdown(ind.humanizar(texto))
                if origem in ORIGENS:
                    st.caption(ORIGENS[origem])

            ss.mensagens.append({"role": "user", "content": prompt.strip()})
            ss.mensagens.append({"role": "assistant", "content": texto, "origem": origem})

# Rodapé com aviso legal
html(f"<div class='legal-footer'>{AVISO_HTML}</div>")
