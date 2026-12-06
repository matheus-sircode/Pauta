-- Esquema do banco da Pauta (SQLite).
-- Executado automaticamente na inicialização; é seguro rodar mais de uma vez.

CREATE TABLE IF NOT EXISTS usuarios (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    nome_usuario  TEXT NOT NULL UNIQUE COLLATE NOCASE,
    senha_hash    TEXT NOT NULL,
    criado_em     TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS tarefas (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id    INTEGER NOT NULL
                  REFERENCES usuarios (id) ON DELETE CASCADE,
    titulo        TEXT NOT NULL CHECK (length(titulo) BETWEEN 1 AND 120),
    descricao     TEXT NOT NULL DEFAULT '' CHECK (length(descricao) <= 500),
    prioridade    TEXT NOT NULL DEFAULT 'media'
                  CHECK (prioridade IN ('baixa', 'media', 'alta')),
    prazo         TEXT,                       -- data no formato AAAA-MM-DD
    concluida     INTEGER NOT NULL DEFAULT 0 CHECK (concluida IN (0, 1)),
    concluida_em  TEXT,
    criada_em     TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Acelera a listagem principal: tarefas de um usuário filtradas por status e prazo.
CREATE INDEX IF NOT EXISTS idx_tarefas_usuario
    ON tarefas (usuario_id, concluida, prazo);
