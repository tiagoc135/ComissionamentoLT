"""Valores padrão: campos iniciais da torre e configurações visuais."""

GRUPO_GERAL = "Geral"
GRUPO_PES = "Fundações – Pés"
GRUPO_ESTAIS = "Fundações – Estais"
GRUPO_MASTRO = "Fundação – Mastro central"

# (chave, rótulo, tipo, grupo, exibir_no_card)
# As fundações agora vêm do TIPO DE TORRE (pés, estais, mastros, fases e cabos configuráveis).
CAMPOS_PADRAO = [
    ("trecho", "Trecho da torre", "TEXTO", GRUPO_GERAL, 1),
    ("tipo_torre", "Tipo de torre", "TEXTO", GRUPO_GERAL, 1),
]

# (nome, pés, estais, mastros, fases, cabos, nomes_cabos, descrição)
TIPOS_TORRE_PADRAO = [
    ("Autoportante", 4, 0, 0, 3, 2, "Para-raios 1\nPara-raios 2",
     "Torre autoportante com 4 pés"),
    ("Estaiada monomastro", 0, 4, 1, 3, 2, "Para-raios 1\nPara-raios 2",
     "Mastro central único com 4 estais"),
    ("Estaiada dois mastros em V", 0, 4, 2, 3, 2, "Para-raios 1\nPara-raios 2",
     "Dois mastros em V com 4 estais"),
]

MAX_FASES = 5
FASES_PADRAO = [
    {"id": "COMPLETACAO_MECANICA", "nome": "Completação mecânica", "cor": "#6A1B9A"},
    {"id": "COMISSIONAMENTO", "nome": "Comissionamento", "cor": "#00838F"},
]

# Listas suspensas pré-definidas (Cadastros → Pré-definições)
LISTAS_INFO = {   # chave -> (título, descrição)
    "trechos": ("Trechos", "Usados no cadastro da torre e no agrupamento da tela principal"),
    "tipos_fundacao": ("Tipos de fundação", "Opções para as fundações de pés, estais e mastros"),
    "responsaveis": ("Responsáveis / empresas", "Responsáveis pela resolução, execução e equipamentos"),
    "identificadores": ("Quem identifica / inspetores", "Quem identificou a pendência ou verificou a solução"),
    "locais": ("Locais gerais na torre", "Além dos componentes do tipo de torre (pés, estais…)"),
    "categorias": ("Categorias de pendência", "Disciplina / assunto da pendência"),
    "gravidades": ("Gravidade da pendência", "Classificação da gravidade (ex.: baixa, média, alta)"),
    "equipes": ("Equipes", "Equipes da programação"),
    "locais_guarda": ("Locais de guarda", "Onde ficam os equipamentos"),
    "tipos_evento": ("Tipos de evento da agenda", "Marco, reunião, inspeção…"),
}
LISTAS_PADRAO = {
    "trechos": [],
    "tipos_fundacao": ["Tubulão", "Sapata", "Grelha", "Estaca", "Bloco", "Ancoragem em rocha"],
    "responsaveis": [],
    "identificadores": [],
    "locais": ["Estrutura", "Cadeia de isoladores", "Aterramento", "Sinalização",
               "Faixa / entorno", "Acesso", "Geral"],
    "categorias": ["Fundação", "Estrutura metálica", "Aterramento", "Cabos e para-raios",
                   "Isoladores e ferragens", "Sinalização", "Faixa de servidão", "Acessos",
                   "Documentação", "Outros"],
    "gravidades": ["Baixa", "Média", "Alta", "Crítica"],
    "equipes": [],
    "locais_guarda": ["Almoxarifado", "Canteiro", "Veículo da equipe"],
    "tipos_evento": ["Marco", "Reunião", "Inspeção", "Entrega", "Treinamento", "Outro"],
}

PALETAS = {
    "Azul técnico": {
        "primaria": "#1F4E79", "secundaria": "#2E75B6", "destaque": "#F4B183",
        "fundo": "#F3F5F8", "superficie": "#FFFFFF", "texto": "#1E2329",
        "texto_secundario": "#5B6573", "borda": "#D5DBE3",
    },
    "Verde energia": {
        "primaria": "#1B5E20", "secundaria": "#2E7D32", "destaque": "#FBC02D",
        "fundo": "#F2F6F2", "superficie": "#FFFFFF", "texto": "#1C241C",
        "texto_secundario": "#56635A", "borda": "#D3DED4",
    },
    "Grafite": {
        "primaria": "#37474F", "secundaria": "#546E7A", "destaque": "#FF8A65",
        "fundo": "#F4F5F6", "superficie": "#FFFFFF", "texto": "#202426",
        "texto_secundario": "#5F6A70", "borda": "#D8DCDF",
    },
    "Laranja obra": {
        "primaria": "#BF360C", "secundaria": "#E64A19", "destaque": "#37474F",
        "fundo": "#FBF6F3", "superficie": "#FFFFFF", "texto": "#2A1F1A",
        "texto_secundario": "#6E5F57", "borda": "#E6D9D1",
    },
    "Escuro": {
        "primaria": "#4FA3E0", "secundaria": "#2F7FBF", "destaque": "#F6C177",
        "fundo": "#1B1F24", "superficie": "#252B32", "texto": "#E6EAEE",
        "texto_secundario": "#9AA5B1", "borda": "#3A424C",
    },
}

PALETA_PADRAO = "Azul técnico"

# Cores pré-definidas oferecidas nos seletores (além do HEX livre)
CORES_PRESET = [
    "#C62828", "#E53935", "#AD1457", "#6A1B9A", "#4527A0", "#283593",
    "#1565C0", "#0277BD", "#00838F", "#00695C", "#2E7D32", "#558B2F",
    "#9E9D24", "#F9A825", "#FF8F00", "#EF6C00", "#D84315", "#4E342E",
    "#424242", "#757575", "#90A4AE", "#000000",
]

SINALIZACAO_PADRAO = {
    "IMPEDITIVA": {"cor": "#C62828", "icone": "octogono_alerta"},
    "NAO_IMPEDITIVA": {"cor": "#F9A825", "icone": "triangulo_alerta"},
    "LIBERADA": {"cor": "#2E7D32", "icone": "circulo_check"},
    "NAO_INSPECIONADA": {"cor": "#90A4AE", "icone": "circulo_tracejado"},
}

CONFIG_PADRAO = {
    "tema.interface": {"paleta": PALETA_PADRAO, "cores": PALETAS[PALETA_PADRAO]},
    "tema.pdf": {"usar_tema_interface": True, "paleta": PALETA_PADRAO,
                 "cores": PALETAS[PALETA_PADRAO]},
    "sinalizacao": SINALIZACAO_PADRAO,
    "logos": [
        {"arquivo": None, "na_interface": True, "no_pdf": True},
        {"arquivo": None, "na_interface": True, "no_pdf": True},
        {"arquivo": None, "na_interface": True, "no_pdf": True},
    ],
    "pdf.cabecalho": {
        "titulo": "Relatório de Comissionamento – Linha de Transmissão",
        "codigo": "", "revisao": "00", "data": "",
        "mostrar_codigo": True, "mostrar_revisao": True, "mostrar_data": True,
    },
    "projeto": {"nome_lt": "", "empresa": ""},
    "fases": FASES_PADRAO,
    "tipos_pendencia": [{"id": "IMPEDITIVA", "nome": "Impeditiva", "efeito": "IMPEDITIVA",
                         "descricao": "Impede o comissionamento da torre até ser sanada."},
                        {"id": "NAO_IMPEDITIVA", "nome": "Não impeditiva", "efeito": "NAO_IMPEDITIVA",
                         "descricao": "Deve ser resolvida, mas não impede o comissionamento."}],
    "listas": LISTAS_PADRAO,
    "notificacoes": {
        "dias_antecedencia": 3,        # avisar quando faltar até N dias para o prazo
        "avisar_a_vencer": True,
        "avisar_vencidas": True,
        "repetir_a_cada_dias": 1,      # repetir o aviso de uma mesma pendência
        "intervalo_minutos": 60,       # frequência da verificação automática
        "windows": True,               # notificação na área de notificações do Windows
        "iniciar_com_windows": True,   # agente na bandeja ao entrar no Windows
        "email": False,
    },
    "email": {
        "servidor": "", "porta": 587, "seguranca": "STARTTLS",   # STARTTLS | SSL | NENHUMA
        "usuario": "", "remetente": "", "destinatarios": [],
        "assunto": "[Comissionamento LT] Pendências com prazo vencido / a vencer",
    },
}

CATEGORIAS_PADRAO = ["Fundação", "Estrutura metálica", "Aterramento", "Cabos e para-raios",
                     "Isoladores e ferragens", "Sinalização", "Faixa de servidão",
                     "Acessos", "Documentação", "Outros"]

LOCAIS_PADRAO = ["Pé A", "Pé B", "Pé C", "Pé D", "Estai A", "Estai B", "Estai C", "Estai D",
                 "Mastro central", "Estrutura", "Cadeia de isoladores", "Aterramento",
                 "Faixa / entorno", "Geral"]
