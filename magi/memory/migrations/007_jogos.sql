-- 007_jogos: biblioteca de jogos do PC (ideias-assistente IL6.0; spec §17.3, RL.14, D21–D28).
--
-- Série do PC, separada das 008–023 do node 2 (DSJ3). Chave do jogo (DSJ2): 'steam:<appid>' ou
-- 'local:<slug>'; em game_indicacoes, 'nome:<slug>' para jogo novo sem appid achado.
--   game_status     = status e gosto falados ou inferidos; fonte 'fala' só muda com outra fala
--   game_sessoes    = sessões dos jogos fora da Steam (horas que a Steam não conta)
--   game_iniciativa = falas de jogo por iniciativa da Condessa (cota diária, DSJ8)
--   game_indicacoes = o que foi indicado em voz e o que ele recusou
--   game_seed       = versões do seed.toml já aplicadas (DSJ5)

CREATE TABLE game_status (
    chave         text PRIMARY KEY,
    nome          text NOT NULL,
    status        text CHECK (status IN ('zerado', 'jogando', 'largado', 'nao_curti', 'quero_jogar',
                                         'nunca_abri')),
    gosto         smallint CHECK (gosto BETWEEN -2 AND 2),
    nota          smallint CHECK (nota BETWEEN 1 AND 5),
    fonte         text NOT NULL CHECK (fonte IN ('fala', 'inferido')),
    atualizado_em timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE game_sessoes (
    id      bigserial PRIMARY KEY,
    chave   text NOT NULL,
    nome    text NOT NULL,
    inicio  timestamptz NOT NULL,
    fim     timestamptz NOT NULL,
    minutos integer NOT NULL CHECK (minutos >= 0)
);
CREATE INDEX game_sessoes_chave_idx ON game_sessoes (chave);

CREATE TABLE game_iniciativa (
    id     bigserial PRIMARY KEY,
    tipo   text NOT NULL CHECK (tipo IN ('parado', 'zerado')),
    chave  text NOT NULL,
    quando timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX game_iniciativa_quando_idx ON game_iniciativa (quando);

CREATE TABLE game_indicacoes (
    id        bigserial PRIMARY KEY,
    chave     text NOT NULL,
    quando    timestamptz NOT NULL DEFAULT now(),
    recusada  boolean NOT NULL DEFAULT false
);
CREATE INDEX game_indicacoes_chave_idx ON game_indicacoes (chave);

CREATE TABLE game_seed (
    versao      integer PRIMARY KEY,
    aplicado_em timestamptz NOT NULL DEFAULT now()
);
