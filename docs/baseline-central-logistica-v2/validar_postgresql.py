"""Stage 0 evidence against a temporary PostgreSQL cluster on loopback only.

Run from backend, using the project's Python dependencies. This script never
reads a deployment URL and creates a uniquely named database for each run.
Start the temporary cluster on port 55439 with the test-only login below.
"""
import json
import os
from pathlib import Path
from uuid import uuid4

import psycopg


def main():
    database = "baseline_v2_" + uuid4().hex[:12]
    connection = dict(host="127.0.0.1", port=55439, user="baseline",
                      password="baseline-only-test-password")
    with psycopg.connect(dbname="postgres", autocommit=True, **connection) as db:
        db.execute(psycopg.sql.SQL("CREATE DATABASE {}").format(psycopg.sql.Identifier(database)))

    os.environ.update(
        DATABASE_URL=f"postgresql+psycopg://baseline:baseline-only-test-password@127.0.0.1:55439/{database}",
        ENVIRONMENT="test", SECRET_KEY="baseline-test-secret-with-more-than-32-characters",
        POSITRON_LOGIN="", POSITRON_PASSWORD="", GEOAPIFY_API_KEY="",
        SANKHYA_CLIENT_ID="", SANKHYA_CLIENT_SECRET="", SANKHYA_TOKEN="",
    )
    from alembic import command
    from alembic.config import Config
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from sqlalchemy import inspect, text
    from app.core.database import Base, engine
    from app import models  # noqa: F401

    config = Config("alembic.ini")
    result = {"database": database, "host": "127.0.0.1", "port": 55439}
    command.upgrade(config, "head")
    with engine.connect() as db:
        result["server_version"] = db.scalar(text("SHOW server_version"))
        result["fresh_revision"] = db.scalar(text("SELECT version_num FROM alembic_version"))
        result["tables"] = inspect(db).get_table_names()
        result["metadata_differences"] = [{"operation": diff[0], "name": diff[1].name} for diff in compare_metadata(
            MigrationContext.configure(db, opts={"compare_type": True}), Base.metadata)]
    command.upgrade(config, "head")
    result["repeated_upgrade"] = "passed"
    command.downgrade(config, "20261110_0022")
    with engine.begin() as db:
        db.execute(text("""INSERT INTO users
            (id,nome,email,senha_hash,role,ativo,created_at,updated_at)
            VALUES (900,'Baseline','baseline@example.com','unused','ADMIN',true,now(),now())"""))
        db.execute(text("""INSERT INTO tasks
            (id,titulo,endereco,observacoes,status,created_by,created_at,updated_at)
            VALUES (900,'Preservar','Rua Teste','Baseline','DISPONIVEL',900,now(),now())"""))
    command.upgrade(config, "head")
    with engine.begin() as db:
        assert db.scalar(text("SELECT titulo FROM tasks WHERE id=900")) == "Preservar"
        db.execute(text("UPDATE tasks SET status='CANCELADA' WHERE id=900"))
        assert db.scalar(text("SELECT status FROM tasks WHERE id=900")) == "CANCELADA"
    result["upgrade_previous_revision_preserves_task"] = "passed"
    try:
        command.downgrade(config, "20261110_0022")
    except RuntimeError as exc:
        result["downgrade_cancelled_task_guard"] = str(exc)
    else:
        raise AssertionError("Downgrade must reject existing cancelled tasks")
    with engine.connect() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == result["fresh_revision"]
        assert db.scalar(text("SELECT status FROM tasks WHERE id=900")) == "CANCELADA"
    result["failed_downgrade_preserves_data_and_revision"] = "passed"
    engine.dispose()
    output = Path(__file__).with_name("postgresql.json")
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
