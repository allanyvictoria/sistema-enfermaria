-- Migração aditiva para limitar contas de professora às suas turmas e
-- separar cuidados essenciais das anotações clínicas internas.
-- Não altera nem remove os dados já existentes.

ALTER TABLE usuario
    ADD COLUMN IF NOT EXISTS professora_id BIGINT;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'fk_usuario_professora'
          AND conrelid = 'usuario'::regclass
    ) THEN
        ALTER TABLE usuario
            ADD CONSTRAINT fk_usuario_professora
            FOREIGN KEY (professora_id)
            REFERENCES professora(id)
            ON DELETE SET NULL;
    END IF;
END;
$$;

CREATE UNIQUE INDEX IF NOT EXISTS idx_usuario_professora_unica
    ON usuario (professora_id)
    WHERE professora_id IS NOT NULL;

ALTER TABLE aluno
    ADD COLUMN IF NOT EXISTS cuidados_essenciais TEXT;
