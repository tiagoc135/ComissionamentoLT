"""Projeto de exemplo (dados fictícios) para conhecer o programa sem cadastrar nada.

Cria uma LT fictícia com 120 torres em 3 trechos, pendências de vários tipos (algumas com
fotos ilustrativas e solução), programação das fases, agenda e equipamentos.
"""
from __future__ import annotations

import random
from datetime import date, timedelta
from pathlib import Path

from ..data.repositories.pendencias import Pendencia, Solucao

NOME_LT = "LT 500 kV Exemplo – Projeto fictício"
MARCADOR = "exemplo.txt"

TITULOS = [
    ("Parafusos faltantes na conexão da diagonal", "Estrutura metálica", "Alta"),
    ("Cantoneira empenada no montante", "Estrutura metálica", "Alta"),
    ("Cabo de aterramento desconectado", "Aterramento", "Crítica"),
    ("Resistência de aterramento acima do especificado", "Aterramento", "Alta"),
    ("Erosão junto à fundação", "Fundação", "Média"),
    ("Concreto do coroamento com trinca", "Fundação", "Média"),
    ("Placa de identificação da torre ausente", "Sinalização", "Baixa"),
    ("Placa de advertência de perigo ausente", "Sinalização", "Baixa"),
    ("Pino de travamento ausente na cadeia de isoladores", "Isoladores e ferragens", "Crítica"),
    ("Isolador com dano no disco", "Isoladores e ferragens", "Alta"),
    ("Espaçador amortecedor fora de posição", "Cabos e para-raios", "Média"),
    ("Vegetação na faixa acima do permitido", "Faixa de servidão", "Média"),
    ("Acesso à torre interditado por erosão", "Acessos", "Média"),
    ("Relatório de inspeção sem assinatura", "Documentação", "Baixa"),
    ("Certificado de ensaio de aterramento pendente", "Documentação", "Baixa"),
]
CORES_FOTO = ["#8D6E63", "#78909C", "#A1887F", "#6D8B74", "#90A4AE"]


def _d(n: int) -> str:
    return (date.today() + timedelta(days=n)).isoformat()


def _fotos(pasta: Path) -> list[str]:
    from PIL import Image, ImageDraw
    pasta.mkdir(parents=True, exist_ok=True)
    arqs = []
    for i, cor in enumerate(CORES_FOTO):
        f = pasta / f"foto_ilustrativa_{i + 1}.jpg"
        im = Image.new("RGB", (800, 600), cor)
        dr = ImageDraw.Draw(im)
        # torre estilizada
        dr.line([(400, 80), (300, 540)], fill="white", width=8)
        dr.line([(400, 80), (500, 540)], fill="white", width=8)
        for y in range(160, 540, 70):
            dr.line([(400 - (y - 80) * 100 / 460, y), (400 + (y - 80) * 100 / 460, y)],
                    fill="white", width=5)
        dr.line([(250, 150), (550, 150)], fill="white", width=6)
        dr.rectangle([0, 560, 800, 600], fill="#263238")
        dr.text((16, 572), "FOTO ILUSTRATIVA - PROJETO DE EXEMPLO", fill="white")
        im.save(f, quality=85)
        arqs.append(str(f))
    doc = pasta / "relatorio_inspecao_exemplo.pdf"
    doc.write_bytes(b"%PDF-1.4\n% documento ilustrativo do projeto de exemplo\n")
    arqs.append(str(doc))
    return arqs


def criar(ctx, pasta_temp: Path | None = None) -> None:
    """Preenche um projeto VAZIO com os dados de exemplo."""
    import tempfile
    rnd = random.Random(42)
    pasta_temp = Path(pasta_temp or tempfile.mkdtemp())
    fotos = _fotos(pasta_temp)
    imgs, doc = fotos[:-1], fotos[-1]

    ctx.config.definir("projeto", {"nome_lt": NOME_LT, "empresa": "Dados fictícios"})
    ctx.listas.definir("trechos", ["Trecho 1", "Trecho 2", "Trecho 3"])
    ctx.listas.definir("responsaveis", ["Montadora Exemplo Ltda.", "Construtora Modelo S.A.",
                                        "Equipe de Comissionamento", "Fiscalização"])
    ctx.listas.definir("identificadores", ["Eng. Ana Souza", "Téc. Bruno Lima",
                                           "Eng. Carla Mendes"])
    ctx.listas.definir("equipes", ["Equipe CM 1", "Equipe CM 2", "Equipe COM"])
    seg = ctx.tipos_pendencia.adicionar("Segurança", "IMPEDITIVA", "#6A1B9A", "losango",
                                        "Risco à segurança de pessoas ou da instalação.")
    docu = ctx.tipos_pendencia.adicionar("Documentação", "NAO_IMPEDITIVA", "#1565C0", "quadrado",
                                         "Registros, certificados e relatórios pendentes.")

    campos = {c.chave: c.id for c in ctx.campos.listar()}
    trechos = ctx.listas.valores("trechos")
    siglas = {"Autoportante": "AP", "Estaiada monomastro": "EM",
              "Estaiada dois mastros em V": "EV"}
    ctx.torres.criar_em_lote("T-", 1, 120, 3)
    torres = ctx.torres.listar_resumo()
    fundacoes = ctx.listas.valores("tipos_fundacao")
    responsaveis = ctx.listas.valores("responsaveis")
    identificadores = ctx.listas.valores("identificadores")
    for r in torres:
        n = int(r.identificacao[2:])
        t = ctx.torres.obter(r.id)
        tipo = "Autoportante" if n % 10 in (0, 1) else rnd.choice(
            ["Estaiada monomastro", "Estaiada monomastro", "Estaiada dois mastros em V"])
        t.valores[campos["trecho"]] = trechos[min(2, (n - 1) // 40)]
        t.valores[campos["tipo_torre"]] = tipo
        t.sigla = siglas[tipo] + ("-ANC" if n % 10 == 0 else "")
        comp = {}
        for c in ctx.tipos_torre.componentes_da_torre(t.id, tipo):
            if c.fundacao:
                comp[c.chave] = (rnd.choice(fundacoes[:4]), "")
        t.componentes = comp
        if n <= 85:
            t.status_inspecao, t.data_inspecao = "INSPECIONADA", _d(-40 + n // 4)
            t.inspecionado_por = rnd.choice(identificadores)
        ctx.torres.atualizar(t)

    tipos_pend = ["IMPEDITIVA", "NAO_IMPEDITIVA", "NAO_IMPEDITIVA", seg.id, docu.id]
    for r in torres:
        n = int(r.identificacao[2:])
        if n > 85 or rnd.random() > 0.5:
            continue
        for _ in range(rnd.choice([1, 1, 2])):
            titulo, cat, grav = rnd.choice(TITULOS)
            cls = docu.id if cat == "Documentação" else rnd.choice(tipos_pend)
            ident = -rnd.randint(5, 35)
            p = Pendencia(None, r.id, titulo=titulo, classificacao=cls, categoria=cat,
                          gravidade=grav, local=rnd.choice(["Pé A", "Pé B", "Estai C", "Mastro 1",
                                                            "Estrutura", "Aterramento"]),
                          descricao="Registro do projeto de exemplo (dados fictícios).",
                          data_identificacao=_d(ident), identificado_por=rnd.choice(identificadores),
                          responsavel=rnd.choice(responsaveis[:2]),
                          data_prevista_resolucao=_d(ident + rnd.choice([10, 15, 20, 30, 45])))
            pid = ctx.pendencias.salvar(p, [rnd.choice(imgs)] if rnd.random() < 0.5 else None)
            if rnd.random() < 0.35:
                ctx.pendencias.registrar_solucao(
                    Solucao(None, pid, descricao="Correção executada e verificada em campo.",
                            data_solucao=_d(min(-1, ident + rnd.randint(3, 12))),
                            executado_por=p.responsavel, verificado_por=rnd.choice(identificadores)),
                    "SANADA", [rnd.choice(imgs)])

    # torre T-001 com um histórico completo, para o relatório PDF de exemplo
    t1 = torres[0].id
    ctx.pendencias.salvar(Pendencia(
        None, t1, titulo="Falta de parafusos na conexão da diagonal (perna B)",
        classificacao="IMPEDITIVA", categoria="Estrutura metálica", local="Pé B", gravidade="Alta",
        descricao="Identificados 3 parafusos faltantes na conexão da diagonal principal, nível 2. "
                  "Ver fotos e relatório de inspeção.",
        data_identificacao=_d(-12), identificado_por="Eng. Ana Souza",
        responsavel="Montadora Exemplo Ltda.", data_prevista_resolucao=_d(2)),
        imgs[:2] + [doc])
    p3 = ctx.pendencias.salvar(Pendencia(
        None, t1, titulo="Cabo de aterramento solto no pé D", classificacao="IMPEDITIVA",
        categoria="Aterramento", local="Pé D", gravidade="Crítica",
        data_identificacao=_d(-12), identificado_por="Téc. Bruno Lima",
        responsavel="Montadora Exemplo Ltda.", data_prevista_resolucao=_d(-4)), [imgs[2]])
    ctx.pendencias.registrar_solucao(
        Solucao(None, p3, descricao="Conector reapertado e resistência de aterramento medida: 8 Ω.",
                data_solucao=_d(-3), executado_por="Montadora Exemplo Ltda.",
                verificado_por="Téc. Bruno Lima"), "SANADA", [imgs[3]])

    # programação das fases
    ids = [t.id for t in torres]
    fases = ctx.fases.ids()
    ctx.programacao.programar_lote(ids[:50], fases[0], _d(-15), "Equipe CM 1", hora="07:30")
    ctx.programacao.programar_lote(ids[50:70], fases[0], _d(0), "Equipe CM 2", hora="07:30")
    ctx.programacao.programar_lote(ids[70:85], fases[0], _d(4), "Equipe CM 2", hora="13:00")
    if len(fases) > 1:
        ctx.programacao.programar_lote(ids[:25], fases[1], _d(6), "Equipe COM", hora="08:00")
    for g in ctx.programacao.listar():
        if g.fase == fases[0] and g.data_prevista and g.data_prevista < _d(-5) \
                and rnd.random() < 0.85:
            ctx.programacao.marcar_executada(g.id, _d(-rnd.randint(3, 14)))

    # agenda e equipamentos
    from .agenda_service import Evento
    from .equipamento_service import Equipamento
    for tit, tipo, dd, hora in [("Reunião semanal de comissionamento", "Reunião", 1, "09:00"),
                                ("Inspeção conjunta com a fiscalização – Trecho 1", "Inspeção", 3,
                                 "08:00"),
                                ("Treinamento de segurança da equipe de campo", "Treinamento", -2,
                                 "14:00"),
                                ("Liberação do Trecho 1 para energização", "Marco", 14, None),
                                ("Entrega da documentação as built", "Entrega", 30, None)]:
        ctx.agenda.salvar(Evento(None, tit, _d(dd), hora, tipo=tipo,
                                 responsavel="Eng. Ana Souza", concluido=dd < 0))
    for nome, cod, est, val, f in [("Megômetro 5 kV", "EQ-001", "Calibrado", _d(200), fases[:1]),
                                   ("Terrômetro digital", "EQ-002", "Calibrado", _d(15), fases),
                                   ("Torquímetro 50–300 N·m", "EQ-003", "Calibrado", _d(-3),
                                    fases[:1]),
                                   ("Microhmímetro 100 A", "EQ-004", "Em calibração", None,
                                    fases[1:]),
                                   ("Binóculo 10x50", "EQ-005", "Não se aplica", None, fases)]:
        ctx.equipamentos.salvar(Equipamento(None, nome, cod, f, estado_calibracao=est,
                                            validade_calibracao=val, responsavel="Téc. Bruno Lima",
                                            local_guarda="Almoxarifado", previsao_inicio=_d(-10),
                                            previsao_fim=_d(45)),
                                [imgs[4]] if cod == "EQ-001" else None)
    ctx.notificacoes.verificar()
    try:
        (ctx.paths.raiz / MARCADOR).write_text(
            "Projeto de exemplo do Comissionamento LT Simplificado (dados fictícios).\n"
            "Pode apagar esta pasta quando quiser.\n", encoding="utf-8")
    except OSError:
        pass


def eh_exemplo(pasta: str | Path) -> bool:
    return (Path(pasta) / MARCADOR).exists()
