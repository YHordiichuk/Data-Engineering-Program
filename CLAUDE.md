# Data-Engineering-Program

A collection of self-contained data-engineering learning modules. Each
top-level folder is an independent topic — its own README, dependencies,
and code — there is no shared build system or root-level dependency file.

## Modules

- `KAFKA-BASICS/` — Clickstream demo with Confluent Platform, ksqlDB, and Elasticsearch.
- `KAFKA-CONNECT/` — Kafka Connect example.
- `KAFKA-STREAM/` — Kafka Streams example (Python).
- `SPARK-BASICS/` — Spark ETL basics (Python/PySpark, `src/main/python` + `src/test`).
- `SPARK-ML/` — Spark ML on Databricks.
- `SPARK STREAMING/` — Spark Structured Streaming on Databricks.
- `SPARK-SQL-WITH-DATABRICKS/` — Spark SQL on Databricks.
- `SPIKE-MOTIVATION-ADVISER-BOT/` — Spike/PoC: an extensible event-notification
  bot (stargazing + motivation-adviser example events), Telegram or console
  output. See its own README for architecture and how to add new events.

## Conventions

- Folder names are `ALL-CAPS-WITH-DASHES`.
- Course/tutorial modules typically include: `README.md`, `requirements.txt`
  (Python modules), `setup-ubuntu.md` / `setup-macos.md` / `setup-windows.md`,
  `.gitignore`, and often `terraform/` or `docker/` for infra.
- Spike/PoC modules (prefixed `SPIKE-`) are lighter-weight: no infra
  scaffolding, just a runnable `src/` with tests — meant to validate an
  approach quickly, not to be production-hardened.
- Python modules keep code under `src/main/python/` (or a flat `src/` for
  smaller ones) with tests under `src/test/`, importing via
  `sys.path.insert(..., "main"/"python")` from test files where needed.
- Never commit real secrets (API keys, bot tokens). Use `.env` (gitignored)
  with a checked-in `.env.example` documenting the required variables.
