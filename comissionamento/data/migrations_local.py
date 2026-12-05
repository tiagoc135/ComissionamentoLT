"""Banco LOCAL de cada usuário (não sincronizado): notificações recebidas neste PC."""

MIGRACOES_LOCAL: list[tuple[int, str]] = [
    (1, """
    CREATE TABLE notificacoes (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        pendencia_id     INTEGER,
        torre_id         INTEGER,
        tipo             TEXT NOT NULL,
        titulo           TEXT NOT NULL,
        mensagem         TEXT NOT NULL,
        data_ref         TEXT NOT NULL,
        criada_em        TEXT NOT NULL DEFAULT (datetime('now','localtime')),
        lida             INTEGER NOT NULL DEFAULT 0,
        enviada_windows  INTEGER NOT NULL DEFAULT 0,
        enviada_email    INTEGER NOT NULL DEFAULT 0,
        UNIQUE (pendencia_id, tipo, data_ref)
    );
    CREATE INDEX ix_notif_lida ON notificacoes(lida, criada_em);
    """),
]
