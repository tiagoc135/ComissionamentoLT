from comissionamento.services.conectividade import ResultadoConexao, barras_sinal
from comissionamento.ui.theme.qss_builder import aplicar_acessibilidade


def test_barras_sinal():
    assert barras_sinal(False, 10) == 0
    assert barras_sinal(True, 30) == 4
    assert barras_sinal(True, 150) == 3
    assert barras_sinal(True, 300) == 2
    assert barras_sinal(True, 900) == 1
    assert barras_sinal(True, None) == 2
    assert ResultadoConexao(True, True, True, "", 50).barras == 4


def test_acessibilidade_qss():
    qss = "* { font-size: 10pt; color: #000000; } QLabel { background: rgba(255,255,255,0.1); }"
    assert "font-size: 13.0pt" in aplicar_acessibilidade(qss, {"escala": 1.3})
    inv = aplicar_acessibilidade(qss, {"inverter": True})
    assert "#FFFFFF" in inv and "rgba(0,0,0" in inv
    assert "font-weight: 700" in aplicar_acessibilidade(qss, {"negrito": True})
    assert aplicar_acessibilidade(qss, {"escala": 5})  .count("18.0pt") == 1   # limite 1.8
