import io
import os
import re
import uuid
import warnings
import pandas as pd
from psycopg2 import sql
from psycopg2.extras import Json, execute_values
from config import (
    MAX_DATASETS_PER_USER, MAX_UPLOAD_COLUMNS, MAX_UPLOAD_ROWS,
    READONLY_ROLE, SCHEMA_NAME,
)
from db import get_admin_conn
from schema_reader import invalidate
SHOP_DATASET = {
    "id": "shop", "name": "Sample shop", "kind": "shop",
    "schema": SCHEMA_NAME, "table": None, "rows": None, "columns": [],
}
MAX_TEXT_LENGTH = 1000
DATE_RE = re.compile(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}([ T]\d{1,2}:\d{2}(:\d{2})?)?$")
RESERVED = {
    "all", "analyse", "analyze", "and", "any", "array", "as", "asc", "both", "case", "cast",
    "check", "collate", "column", "constraint", "create", "default", "desc", "distinct", "do",
    "else", "end", "except", "false", "fetch", "for", "foreign", "from", "grant", "group",
    "having", "in", "initially", "intersect", "into", "leading", "limit", "not", "null",
    "offset", "on", "only", "or", "order", "placing", "primary", "references", "returning",
    "select", "some", "symmetric", "table", "then", "to", "trailing", "true", "union",
    "unique", "user", "using", "variadic", "when", "where", "window", "with",
}

FRIENDLY_TYPES = {
    "BIGINT": "whole number",
    "DOUBLE PRECISION": "number",
    "BOOLEAN": "yes/no",
    "DATE": "date",
    "TIMESTAMP": "date and time",
    "TEXT": "text",
}
class DatasetError(Exception):
    """A problem with the uploaded file that the user can fix."""
def _clean_identifier(raw, fallback):
    text = re.sub(r"[^a-z0-9]+", "_", str(raw).strip().lower()).strip("_")
    if not text:
        text = fallback
    if text[0].isdigit():
        text = f"c_{text}"
    text = text[:40]
    if text in RESERVED or text.startswith("pg_"):
        text = f"{text[:36]}_col"
    return text
def _read_csv(raw):
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    try:
        df = pd.read_csv(io.StringIO(text), sep=None, engine="python", nrows=MAX_UPLOAD_ROWS + 1)
    except Exception:
        raise DatasetError("Could not read that file as a CSV. Check that the first row has column names.")
    df = df.dropna(axis=1, how="all").dropna(axis=0, how="all")
    if df.shape[1] == 0 or len(df) == 0:
        raise DatasetError("The file has no data rows.")
    if len(df) > MAX_UPLOAD_ROWS:
        raise DatasetError(f"The file has more than {MAX_UPLOAD_ROWS:,} rows. Please upload a smaller file.")
    if df.shape[1] > MAX_UPLOAD_COLUMNS:
        raise DatasetError(f"The file has more than {MAX_UPLOAD_COLUMNS} columns. Please remove some.")
    return df
def _convert(series):
    """Returns (postgres type, list of plain Python values) for one column."""
    if pd.api.types.is_bool_dtype(series) and not series.isna().any():
        return "BOOLEAN", [bool(v) for v in series.tolist()]
    if pd.api.types.is_integer_dtype(series):
        return "BIGINT", series.tolist()
    if pd.api.types.is_float_dtype(series):
        return "DOUBLE PRECISION", [None if pd.isna(v) else float(v) for v in series.tolist()]
    text = [None if pd.isna(v) else str(v).strip() for v in series.astype(object).tolist()]
    non_null = [v for v in text if v is not None]
    if non_null and sum(1 for v in non_null if DATE_RE.match(v)) / len(non_null) >= 0.95:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            parsed = pd.to_datetime(pd.Series(text, dtype=object), errors="coerce")
        if pd.api.types.is_datetime64_any_dtype(parsed) and parsed.notna().sum() >= 0.95 * len(non_null):
            has_time = bool(((parsed.dt.hour != 0) | (parsed.dt.minute != 0) | (parsed.dt.second != 0)).any())
            fmt = "%Y-%m-%d %H:%M:%S" if has_time else "%Y-%m-%d"
            values = [None if pd.isna(v) else v.strftime(fmt) for v in parsed.tolist()]
            return ("TIMESTAMP" if has_time else "DATE"), values
    values = [None if v is None else v.replace("\x00", "")[:MAX_TEXT_LENGTH] for v in text]
    return "TEXT", values
def _prepare(df):
    names, pg_types, data = [], [], []
    used = set()
    for index in range(df.shape[1]):
        name = _clean_identifier(df.columns[index], f"column_{index + 1}")
        base, counter = name, 2
        while name in used:
            name = f"{base[:36]}_{counter}"
            counter += 1
        used.add(name)
        pg_type, values = _convert(df.iloc[:, index])
        names.append(name)
        pg_types.append(pg_type)
        data.append(values)
    return names, pg_types, data
def _to_dataset(row):
    dataset_id, name, schema_name, table_name, row_count, columns = row
    return {
        "id": str(dataset_id), "name": name, "kind": "upload",
        "schema": schema_name, "table": table_name,
        "rows": row_count, "columns": columns,
    }
def _public(dataset):
    return {k: v for k, v in dataset.items() if k != "schema"}
def list_datasets(user_id):
    conn = get_admin_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, name, schema_name, table_name, row_count, columns "
                "FROM app_data.datasets WHERE user_id = %s ORDER BY created_at DESC",
                (user_id,),
            )
            uploads = [_to_dataset(r) for r in cur.fetchall()]
    finally:
        conn.close()
    return [_public(SHOP_DATASET)] + [_public(d) for d in uploads]
def get_dataset(user_id, dataset_id):
    """Returns the dataset (including its schema) only if this user owns it."""
    if dataset_id == "shop":
        return SHOP_DATASET
    try:
        uuid.UUID(dataset_id)
    except (ValueError, AttributeError, TypeError):
        return None
    conn = get_admin_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, name, schema_name, table_name, row_count, columns "
                "FROM app_data.datasets WHERE id = %s AND user_id = %s",
                (dataset_id, user_id),
            )
            row = cur.fetchone()
            return _to_dataset(row) if row else None
    finally:
        conn.close()
def create_dataset(user_id, filename, raw):
    df = _read_csv(raw)
    names, pg_types, data = _prepare(df)
    display_name = os.path.basename(filename)[:80] or "data.csv"
    table_base = _clean_identifier(re.sub(r"\.csv$", "", display_name, flags=re.IGNORECASE), "data")
    schema = "u_" + user_id.replace("-", "")
    columns_info = [{"name": n, "type": FRIENDLY_TYPES[t]} for n, t in zip(names, pg_types)]
    conn = get_admin_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT table_name FROM app_data.datasets WHERE user_id = %s", (user_id,))
            taken = {r[0] for r in cur.fetchall()}
            if len(taken) >= MAX_DATASETS_PER_USER:
                raise DatasetError(f"You can keep {MAX_DATASETS_PER_USER} uploads. Remove one first.")
            table, counter = table_base, 2
            while table in taken:
                table = f"{table_base[:36]}_{counter}"
                counter += 1
            schema_id = sql.Identifier(schema)
            table_id = sql.Identifier(table)
            cur.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(schema_id))
            definitions = sql.SQL(", ").join(
                sql.SQL("{} {}").format(sql.Identifier(col), sql.SQL(pg_type))
                for col, pg_type in zip(names, pg_types)
            )
            cur.execute(sql.SQL("CREATE TABLE {}.{} ({})").format(schema_id, table_id, definitions))
            cur.execute(sql.SQL("ALTER TABLE {}.{} DISABLE ROW LEVEL SECURITY").format(schema_id, table_id))
            insert_query = sql.SQL("INSERT INTO {}.{} VALUES %s").format(schema_id, table_id).as_string(cur)
            execute_values(cur, insert_query, list(zip(*data)), page_size=1000)
            role = sql.Identifier(READONLY_ROLE)
            cur.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(schema_id, role))
            cur.execute(sql.SQL("GRANT SELECT ON {}.{} TO {}").format(schema_id, table_id, role))
            cur.execute(
                "INSERT INTO app_data.datasets (user_id, name, schema_name, table_name, row_count, columns) "
                "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
                (user_id, display_name, schema, table, len(df), Json(columns_info)),
            )
            new_id = cur.fetchone()[0]
        conn.commit()
    finally:
        conn.close()
    invalidate(schema)
    return _public(_to_dataset((new_id, display_name, schema, table, len(df), columns_info)))
def delete_dataset(user_id, dataset_id):
    dataset = get_dataset(user_id, dataset_id)
    if dataset is None or dataset["kind"] != "upload":
        return False
    conn = get_admin_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                sql.SQL("DROP TABLE IF EXISTS {}.{}").format(
                    sql.Identifier(dataset["schema"]), sql.Identifier(dataset["table"])
                )
            )
            cur.execute(
                "DELETE FROM app_data.datasets WHERE id = %s AND user_id = %s",
                (dataset["id"], user_id),
            )
        conn.commit()
    finally:
        conn.close()
    invalidate(dataset["schema"])
    return True