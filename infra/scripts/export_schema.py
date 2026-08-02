import cashando.models  # noqa: F401
from pathlib import Path

from cashando.db.base import Base
from sqlalchemy import create_mock_engine

statements: list[str] = []


def dump(sql, *multiparams, **params):
    statements.append(str(sql.compile(dialect=engine.dialect)).rstrip() + ";")


engine = create_mock_engine("postgresql+psycopg://", dump)
Base.metadata.create_all(engine)
Path("schema.sql").write_text("\n\n".join(statements) + "\n", encoding="utf-8")
print(f"Wrote schema.sql with {len(Base.metadata.tables)} tables")
