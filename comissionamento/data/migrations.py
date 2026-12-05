"""Migrações versionadas (PRAGMA user_version).

Para evoluir o banco: acrescente um novo item em MIGRACOES com a próxima versão.
Nunca altere uma migração já publicada.
"""

MIGRACOES: list[tuple[int, str]] = [
    (1, """
    CREATE TABLE torres (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        identificacao    TEXT NOT NULL UNIQUE COLLATE NOCASE,
        ordem            INTEGER NOT NULL DEFAULT 0,
        status_inspecao  TEXT NOT NULL DEFAULT 'NAO_INSPECIONADA',
        data_inspecao    TEXT,
        inspecionado_por TEXT,
        observacoes      TEXT,
        criado_em        TEXT NOT NULL DEFAULT (datetime('now','localtime')),
        atualizado_em    TEXT NOT NULL DEFAULT (datetime('now','localtime'))
    );

    CREATE TABLE campos_definicao (
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        chave          TEXT NOT NULL UNIQUE,
        rotulo         TEXT NOT NULL,
        tipo           TEXT NOT NULL DEFAULT 'TEXTO',
        opcoes_json    TEXT NOT NULL DEFAULT '[]',
        grupo          TEXT NOT NULL DEFAULT 'Geral',
        ordem          INTEGER NOT NULL DEFAULT 0,
        obrigatorio    INTEGER NOT NULL DEFAULT 0,
        ativo          INTEGER NOT NULL DEFAULT 1,
        padrao_sistema INTEGER NOT NULL DEFAULT 0,
        exibir_no_card INTEGER NOT NULL DEFAULT 0,
        exibir_no_pdf  INTEGER NOT NULL DEFAULT 1,
        criado_em      TEXT NOT NULL DEFAULT (datetime('now','localtime'))
    );

    CREATE TABLE torre_valores (
        torre_id INTEGER NOT NULL REFERENCES torres(id) ON DELETE CASCADE,
        campo_id INTEGER NOT NULL REFERENCES campos_definicao(id) ON DELETE CASCADE,
        valor    TEXT,
        PRIMARY KEY (torre_id, campo_id)
    );

    CREATE TABLE pendencias (
        id                      INTEGER PRIMARY KEY AUTOINCREMENT,
        torre_id                INTEGER NOT NULL REFERENCES torres(id) ON DELETE CASCADE,
        numero                  INTEGER NOT NULL,
        titulo                  TEXT NOT NULL,
        descricao               TEXT,
        classificacao           TEXT NOT NULL,
        categoria               TEXT,
        local                   TEXT,
        data_identificacao      TEXT NOT NULL,
        identificado_por        TEXT,
        responsavel             TEXT,
        data_prevista_resolucao TEXT,
        status                  TEXT NOT NULL DEFAULT 'ABERTA',
        data_resolucao          TEXT,
        criado_em               TEXT NOT NULL DEFAULT (datetime('now','localtime')),
        atualizado_em           TEXT NOT NULL DEFAULT (datetime('now','localtime')),
        UNIQUE (torre_id, numero)
    );
    CREATE INDEX ix_pendencias_torre ON pendencias(torre_id);
    CREATE INDEX ix_pendencias_status ON pendencias(status, classificacao);

    CREATE TABLE solucoes (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        pendencia_id     INTEGER NOT NULL REFERENCES pendencias(id) ON DELETE CASCADE,
        descricao        TEXT NOT NULL,
        data_solucao     TEXT NOT NULL,
        executado_por    TEXT,
        verificado_por   TEXT,
        data_verificacao TEXT,
        aprovada         INTEGER NOT NULL DEFAULT 1,
        criado_em        TEXT NOT NULL DEFAULT (datetime('now','localtime'))
    );
    CREATE INDEX ix_solucoes_pendencia ON solucoes(pendencia_id);

    CREATE TABLE anexos (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        entidade         TEXT NOT NULL,          -- TORRE | PENDENCIA | SOLUCAO
        entidade_id      INTEGER NOT NULL,
        nome_original    TEXT NOT NULL,
        caminho_relativo TEXT NOT NULL,
        mime             TEXT,
        tamanho_bytes    INTEGER,
        sha256           TEXT,
        legenda          TEXT,
        incluir_no_pdf   INTEGER NOT NULL DEFAULT 1,
        criado_em        TEXT NOT NULL DEFAULT (datetime('now','localtime'))
    );
    CREATE INDEX ix_anexos_entidade ON anexos(entidade, entidade_id);

    CREATE TABLE historico (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        entidade    TEXT NOT NULL,
        entidade_id INTEGER,
        acao        TEXT NOT NULL,
        antes_json  TEXT,
        depois_json TEXT,
        usuario     TEXT,
        data        TEXT NOT NULL DEFAULT (datetime('now','localtime'))
    );

    CREATE TABLE configuracoes (
        chave      TEXT PRIMARY KEY,
        valor_json TEXT NOT NULL
    );
    """),
    (2, """
    CREATE TABLE programacao (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        torre_id         INTEGER NOT NULL REFERENCES torres(id) ON DELETE CASCADE,
        fase             TEXT NOT NULL,          -- COMPLETACAO_MECANICA | COMISSIONAMENTO
        data_prevista    TEXT,
        data_execucao    TEXT,
        status           TEXT NOT NULL DEFAULT 'PROGRAMADA',  -- PROGRAMADA | EXECUTADA | CANCELADA
        responsavel      TEXT,
        observacoes      TEXT,
        criado_em        TEXT NOT NULL DEFAULT (datetime('now','localtime')),
        atualizado_em    TEXT NOT NULL DEFAULT (datetime('now','localtime')),
        UNIQUE (torre_id, fase)
    );
    CREATE INDEX ix_programacao_datas ON programacao(data_prevista, data_execucao);

    CREATE TABLE notificacoes (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        pendencia_id     INTEGER REFERENCES pendencias(id) ON DELETE CASCADE,
        tipo             TEXT NOT NULL,          -- VENCIDA | A_VENCER
        titulo           TEXT NOT NULL,
        mensagem         TEXT NOT NULL,
        data_ref         TEXT NOT NULL,          -- dia (AAAA-MM-DD) em que foi gerada
        criada_em        TEXT NOT NULL DEFAULT (datetime('now','localtime')),
        lida             INTEGER NOT NULL DEFAULT 0,
        enviada_windows  INTEGER NOT NULL DEFAULT 0,
        enviada_email    INTEGER NOT NULL DEFAULT 0,
        UNIQUE (pendencia_id, tipo, data_ref)
    );
    CREATE INDEX ix_notificacoes_lida ON notificacoes(lida, criada_em);
    """),
    (3, """
    ALTER TABLE pendencias ADD COLUMN gravidade TEXT;

    CREATE TABLE tipos_torre (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        nome        TEXT NOT NULL UNIQUE COLLATE NOCASE,
        pes         INTEGER NOT NULL DEFAULT 0,
        estais      INTEGER NOT NULL DEFAULT 0,
        mastros     INTEGER NOT NULL DEFAULT 0,
        fases       INTEGER NOT NULL DEFAULT 3,
        cabos       INTEGER NOT NULL DEFAULT 0,
        nomes_fases TEXT,              -- opcional: um nome por linha
        nomes_cabos TEXT,              -- opcional: um nome por linha
        descricao   TEXT,
        criado_em   TEXT NOT NULL DEFAULT (datetime('now','localtime'))
    );

    CREATE TABLE torre_componentes (
        torre_id   INTEGER NOT NULL REFERENCES torres(id) ON DELETE CASCADE,
        chave      TEXT NOT NULL,      -- PE:A, ESTAI:B, MASTRO:1, FASE:A, CABO:1
        valor      TEXT,               -- fundação (pés/estais/mastros) ou especificação
        observacao TEXT,
        PRIMARY KEY (torre_id, chave)
    );

    CREATE TABLE eventos (
        id            INTEGER PRIMARY KEY AUTOINCREMENT,
        titulo        TEXT NOT NULL,
        data          TEXT NOT NULL,
        hora          TEXT,
        data_fim      TEXT,
        tipo          TEXT,
        descricao     TEXT,
        responsavel   TEXT,
        local         TEXT,
        torre_id      INTEGER REFERENCES torres(id) ON DELETE SET NULL,
        concluido     INTEGER NOT NULL DEFAULT 0,
        criado_em     TEXT NOT NULL DEFAULT (datetime('now','localtime')),
        atualizado_em TEXT NOT NULL DEFAULT (datetime('now','localtime'))
    );
    CREATE INDEX ix_eventos_data ON eventos(data);

    CREATE TABLE equipamentos (
        id                  INTEGER PRIMARY KEY AUTOINCREMENT,
        nome                TEXT NOT NULL,
        codigo              TEXT,
        fases_json          TEXT NOT NULL DEFAULT '[]',
        descricao           TEXT,
        fabricante_modelo   TEXT,
        numero_serie        TEXT,
        quantidade          INTEGER NOT NULL DEFAULT 1,
        situacao            TEXT,
        estado_calibracao   TEXT,
        data_calibracao     TEXT,
        validade_calibracao TEXT,
        certificado         TEXT,
        responsavel         TEXT,
        local_guarda        TEXT,
        previsao_inicio     TEXT,
        previsao_fim        TEXT,
        observacoes         TEXT,
        criado_em           TEXT NOT NULL DEFAULT (datetime('now','localtime')),
        atualizado_em       TEXT NOT NULL DEFAULT (datetime('now','localtime'))
    );

    -- fundações das versões anteriores (campos fixos) viram componentes da torre
    INSERT OR IGNORE INTO torre_componentes (torre_id, chave, valor)
    SELECT v.torre_id,
           CASE c.chave
             WHEN 'fundacao_pe_a' THEN 'PE:A' WHEN 'fundacao_pe_b' THEN 'PE:B'
             WHEN 'fundacao_pe_c' THEN 'PE:C' WHEN 'fundacao_pe_d' THEN 'PE:D'
             WHEN 'fundacao_estai_a' THEN 'ESTAI:A' WHEN 'fundacao_estai_b' THEN 'ESTAI:B'
             WHEN 'fundacao_estai_c' THEN 'ESTAI:C' WHEN 'fundacao_estai_d' THEN 'ESTAI:D'
             WHEN 'fundacao_mastro_central' THEN 'MASTRO:1' END,
           v.valor
    FROM torre_valores v JOIN campos_definicao c ON c.id = v.campo_id
    WHERE c.chave IN ('fundacao_pe_a','fundacao_pe_b','fundacao_pe_c','fundacao_pe_d',
                      'fundacao_estai_a','fundacao_estai_b','fundacao_estai_c',
                      'fundacao_estai_d','fundacao_mastro_central')
      AND COALESCE(v.valor, '') <> '';
    UPDATE campos_definicao SET ativo = 0
    WHERE chave IN ('fundacao_pe_a','fundacao_pe_b','fundacao_pe_c','fundacao_pe_d',
                    'fundacao_estai_a','fundacao_estai_b','fundacao_estai_c',
                    'fundacao_estai_d','fundacao_mastro_central');
    """),
    (4, """
    ALTER TABLE torres ADD COLUMN sigla TEXT;
    ALTER TABLE programacao ADD COLUMN hora TEXT;
    ALTER TABLE tipos_torre ADD COLUMN padrao INTEGER NOT NULL DEFAULT 0;

    -- tipos de torre padrão com os nomes usados em campo
    UPDATE torre_valores SET valor = 'Estaiada monomastro'
     WHERE valor = 'Estaiada – mastro central'
       AND campo_id IN (SELECT id FROM campos_definicao WHERE chave = 'tipo_torre')
       AND NOT EXISTS (SELECT 1 FROM tipos_torre WHERE nome = 'Estaiada monomastro');
    UPDATE tipos_torre SET nome = 'Estaiada monomastro'
     WHERE nome = 'Estaiada – mastro central'
       AND NOT EXISTS (SELECT 1 FROM tipos_torre WHERE nome = 'Estaiada monomastro');
    UPDATE torre_valores SET valor = 'Estaiada dois mastros em V'
     WHERE valor = 'Estaiada em V (2 mastros)'
       AND campo_id IN (SELECT id FROM campos_definicao WHERE chave = 'tipo_torre')
       AND NOT EXISTS (SELECT 1 FROM tipos_torre WHERE nome = 'Estaiada dois mastros em V');
    UPDATE tipos_torre SET nome = 'Estaiada dois mastros em V'
     WHERE nome = 'Estaiada em V (2 mastros)'
       AND NOT EXISTS (SELECT 1 FROM tipos_torre WHERE nome = 'Estaiada dois mastros em V');

    INSERT OR IGNORE INTO tipos_torre (nome, pes, estais, mastros, fases, cabos, nomes_cabos, descricao)
    VALUES ('Autoportante', 4, 0, 0, 3, 2, 'Para-raios 1' || char(10) || 'Para-raios 2',
            'Torre autoportante com 4 pés'),
           ('Estaiada monomastro', 0, 4, 1, 3, 2, 'Para-raios 1' || char(10) || 'Para-raios 2',
            'Mastro central único com 4 estais'),
           ('Estaiada dois mastros em V', 0, 4, 2, 3, 2, 'Para-raios 1' || char(10) || 'Para-raios 2',
            'Dois mastros em V com 4 estais');
    UPDATE tipos_torre SET padrao = 1
     WHERE nome IN ('Autoportante', 'Estaiada monomastro', 'Estaiada dois mastros em V');
    """),
]


def versao_mais_recente() -> int:
    return max(v for v, _ in MIGRACOES)
