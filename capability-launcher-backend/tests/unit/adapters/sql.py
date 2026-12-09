import re
from typing import Any

from sqlalchemy.dialects.postgresql.psycopg import PGDialect_psycopg
from sqlalchemy.sql import ClauseElement

_CAST = re.compile(r"::(?:TIMESTAMP WITH TIME ZONE|[A-Z]+)(?:\[\])?")


def compile_sql(statement: ClauseElement) -> tuple[str, dict[str, Any]]:
    compiled = statement.compile(dialect=PGDialect_psycopg())  # type: ignore[no-untyped-call]
    return _CAST.sub("", " ".join(str(compiled).split())), compiled.params
