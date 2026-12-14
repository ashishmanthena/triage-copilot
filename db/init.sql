-- db/init.sql - runs once, the first time the database container starts.
-- Day 3: switch on pgvector, so Postgres can store and search embeddings.
-- Day 4 adds the tables.

CREATE EXTENSION IF NOT EXISTS vector;
