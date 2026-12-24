"""Testes de fumaca: app carrega, busca e filtros funcionam."""
from streamlit.testing.v1 import AppTest


def test_app_carrega_e_filtra():
    at = AppTest.from_file("app.py", default_timeout=60).run()
    assert not at.exception
    assert not [b for b in at.button if b.label == "Ver unidades"]
    limpar = [b for b in at.button if b.label == "Limpar filtros"][0]
    limpar.click().run()
    assert at.session_state["filtro_status"] == "TODOS"
    assert not at.exception
