"""Testes headless da interface. Requer o mock (ou o backend C#) em http://localhost:5000."""
import sys, types
from streamlit.testing.v1 import AppTest
from indicadores import nome, humanizar

def novo():
    at = AppTest.from_file("app.py", default_timeout=30); at.run(); return at

def botao(at, rotulo):
    return next(b for b in at.button if rotulo in b.label)

def test_fluxo_feliz_risco():
    at = novo(); assert not at.exception
    botao(at, "em risco").click(); at.run()
    botao(at, "Analisar").click(); at.run()
    assert not at.exception and at.session_state.diagnostico["classificacaoRisco"] == "Alto Risco"
    assert len(at.session_state.mensagens) == 1          # explicação inicial
    assert not at.chat_input[0].disabled

def test_fluxo_saudavel_e_virgula_decimal():
    at = novo(); botao(at, "saudável").click(); at.run()
    botao(at, "Analisar").click(); at.run()
    assert at.session_state.diagnostico["classificacaoRisco"] == "Baixo Risco"
    assert at.session_state.diagnostico["indicadoresProcessados"]["Attr1"] == 0.12

def test_valor_invalido():
    at = novo(); at.text_input(key="ind_Attr1").set_value("abc")
    botao(at, "Analisar").click(); at.run()
    assert any(nome("Attr1") in e.value for e in at.error) and at.session_state.diagnostico is None

def test_nan_rejeitado():
    at = novo(); at.text_input(key="ind_Attr2").set_value("nan")
    botao(at, "Analisar").click(); at.run()
    assert any(nome("Attr2") in e.value for e in at.error)

def test_formulario_vazio():
    at = novo(); botao(at, "Analisar").click(); at.run()
    assert any("pelo menos um" in e.value for e in at.error)

def test_valor_extremo_gera_aviso_e_backend_alerta():
    at = novo(); at.text_input(key="ind_Attr1").set_value("99999")
    botao(at, "Analisar").click(); at.run()
    assert at.session_state.diagnostico["alertasValidacao"]
    assert any("extremo" in w.value for w in at.warning)   # alerta do backend exibido no diagnóstico

def test_incompleto_imputa_mediana():
    at = novo(); at.text_input(key="ind_Attr2").set_value("0,6")
    botao(at, "Analisar").click(); at.run()
    assert len(at.session_state.diagnostico["atributosImputados"]) == 9

def test_chat_envia_e_valida():
    at = novo(); botao(at, "em risco").click(); at.run(); botao(at, "Analisar").click(); at.run()
    at.chat_input[0].set_value("Por onde começar?").run()
    assert len(at.session_state.mensagens) == 3
    at.chat_input[0].set_value("x" * 1500).run()
    assert len(at.session_state.mensagens) == 3 and any("longa" in e.value for e in at.error)

def test_chat_bloqueado_antes_da_analise():
    assert novo().chat_input[0].disabled

def test_backend_offline():
    at = AppTest.from_file("app.py", default_timeout=30)
    at.session_state["backend_url"] = "http://localhost:59999/api/diagnostico"; at.run()
    assert not at.exception and any("offline" in e.value.lower() or "Não foi possível" in e.value for e in at.error)

def test_falha_da_groq_degrada_para_local():
    mod = types.ModuleType("groq_service")
    def boom(*a, **k): raise TimeoutError("groq fora do ar")
    mod.gerar_orientacao = boom; sys.modules["groq_service"] = mod
    try:
        at = novo(); botao(at, "em risco").click(); at.run(); botao(at, "Analisar").click(); at.run()
        assert not at.exception and at.session_state.mensagens[0]["origem"] == "local_erro"
    finally:
        del sys.modules["groq_service"]

def test_groq_ok_usada_quando_presente():
    mod = types.ModuleType("groq_service"); mod.gerar_orientacao = lambda m, r, h: "RESPOSTA GROQ"
    sys.modules["groq_service"] = mod
    try:
        at = novo(); botao(at, "saudável").click(); at.run(); botao(at, "Analisar").click(); at.run()
        assert at.session_state.mensagens[0] == {"role": "assistant", "content": "RESPOSTA GROQ", "origem": "groq"}
    finally:
        del sys.modules["groq_service"]

def test_aviso_legal_presente():
    assert any("não substitui" in w.value for w in novo().warning)


# ------------------------------------------------------------------ novos testes
def _textos_visiveis(at):
    partes = [m.value for m in at.markdown] + [w.value for w in at.warning] + [i.value for i in at.info] + [e.value for e in at.error]
    partes += [t.label for t in at.text_input] + [b.label for b in at.button]
    partes += [h for t in at.text_input for h in [t.help or "", t.placeholder or ""]]
    partes += [m["content"] for m in at.session_state.mensagens] if "mensagens" in at.session_state else []
    return "\n".join(partes)

def test_nenhum_codigo_attr_na_tela_antes_e_depois_da_analise():
    at = novo()
    assert "Attr" not in _textos_visiveis(at)
    botao(at, "em risco").click(); at.run(); botao(at, "Analisar").click(); at.run()
    assert not at.exception
    # o estado interno mantém os códigos, mas nada do que o usuário lê pode conter "AttrN"
    visivel = "\n".join([m.value for m in at.markdown] + [w.value for w in at.warning] + [i.value for i in at.info] + [e.value for e in at.error])
    assert "Attr" not in visivel
    assert "Attr" not in "\n".join(str(d.value) for d in at.dataframe)

def test_formulario_usa_nomes_amigaveis():
    at = novo()
    rotulos = {t.label for t in at.text_input}
    assert nome("Attr1") in rotulos and nome("Attr10") in rotulos

def test_parse_decimal_formatos():
    import importlib, sys
    from streamlit.testing.v1 import AppTest as _A
    at = novo()
    # a função vive em app.py; valida via campos: vírgula, ponto e milhar
    for txt, esperado in [("0,25", 0.25), ("0.25", 0.25), ("1.234,5", 1234.5), ("1,234.5", 1234.5), ("-0,08", -0.08)]:
        at.text_input(key="ind_Attr1").set_value(txt)
        at.text_input(key="ind_Attr2").set_value("0,5")
        botao(at, "Analisar").click(); at.run()
        assert at.session_state.diagnostico["indicadoresProcessados"]["Attr1"] == esperado, txt

def test_sugestao_de_chat_envia_mensagem():
    at = novo(); botao(at, "saudável").click(); at.run(); botao(at, "Analisar").click(); at.run()
    antes = len(at.session_state.mensagens)
    botao(at, "Por onde devo começar").click(); at.run()
    assert not at.exception and len(at.session_state.mensagens) == antes + 2
    assert at.session_state.mensagens[-2]["content"].startswith("Por onde devo começar")

def test_trocar_url_do_backend_recarrega_metadata():
    at = novo(); assert at.session_state.metadata is not None
    at.text_input(key="url_input").set_value("http://localhost:59999/api/diagnostico").run()
    assert at.session_state.metadata is None and any("offline" in e.value.lower() or "Não foi possível" in e.value for e in at.error)
    at.text_input(key="url_input").set_value("http://localhost:5000/api/diagnostico").run()
    assert at.session_state.metadata is not None and not at.error

def test_humanizar_remove_parenteses_redundantes():
    assert humanizar("Prejuízo líquido (Attr1 negativo).") == "Prejuízo líquido."
    assert humanizar("Veja Attr10 e Attr2") == "Veja Capital próprio sobre o ativo e Endividamento geral"
