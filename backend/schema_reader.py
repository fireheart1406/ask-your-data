from psycopg2 import sql
from config import SCHEMA_NAME
from db import get_admin_conn
_cache = {}
def invalidate(schema):
    for key in [k for k in _cache if k[0] == schema]:
        del _cache[key]
def get_schema_text(schema=SCHEMA_NAME, samples=False, refresh=False):
    key = (schema, samples)
    if key not in _cache or refresh:
        _cache[key] = _build_schema_text(schema, samples)
    return _cache[key]
def _short(value):
    text = repr(value)
    return text if len(text) <= 40 else text[:37] + "..."
def _build_schema_text(schema, samples):
    conn = get_admin_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT table_name, column_name, data_type
                FROM information_schema.columns
                WHERE table_schema = %s
                ORDER BY table_name, ordinal_position
                """,
                (schema,),
            )
            columns = cur.fetchall()
            cur.execute(
                """
                SELECT cl.relname, pg_get_constraintdef(c.oid)
                FROM pg_constraint c
                JOIN pg_class cl ON cl.oid = c.conrelid
                JOIN pg_namespace n ON n.oid = cl.relnamespace
                WHERE n.nspname = %s AND c.contype IN ('p', 'f')
                ORDER BY cl.relname
                """,
                (schema,),
            )
            constraints = {}
            for table, definition in cur.fetchall():
                constraints.setdefault(table, []).append(definition)
            tables = {}
            for table, column, dtype in columns:
                tables.setdefault(table, []).append((column, dtype))
            lines = []
            for table, cols in tables.items():
                if samples:
                    cur.execute(
                        sql.SQL("SELECT COUNT(*) FROM {}.{}").format(sql.Identifier(schema), sql.Identifier(table))
                    )
                    lines.append(f"Table {table} ({cur.fetchone()[0]} rows)")
                else:
                    lines.append(f"Table {table}")
                for column, dtype in cols:
                    note = ""
                    if dtype in ("text", "character varying"):
                        query = sql.SQL(
                            "SELECT DISTINCT {c} FROM {s}.{t} WHERE {c} IS NOT NULL ORDER BY 1 LIMIT 13"
                        ).format(c=sql.Identifier(column), s=sql.Identifier(schema), t=sql.Identifier(table))
                        cur.execute(query)
                        values = [str(r[0])[:40] for r in cur.fetchall()]
                        if len(values) <= 12:
                            note = f"  allowed values: {values}"
                    lines.append(f"  - {column} ({dtype}){note}")
                for definition in constraints.get(table, []):
                    lines.append(f"  {definition}")
                if samples:
                    cur.execute(
                        sql.SQL("SELECT * FROM {}.{} LIMIT 3").format(sql.Identifier(schema), sql.Identifier(table))
                    )
                    names = [d[0] for d in cur.description]
                    for row in cur.fetchall():
                        pairs = ", ".join(f"{n}={_short(v)}" for n, v in zip(names, row))
                        lines.append(f"  sample row: {pairs}")
                lines.append("")
            return "\n".join(lines)
    finally:
        conn.close()
if __name__ == "__main__":
    print(get_schema_text())