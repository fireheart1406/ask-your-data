from psycopg2.extras import Json
from db import get_admin_conn
MAX_STORED_ROWS = 200
def save_history(user_id, question, result):
    stored = dict(result)
    rows = stored.get("rows", [])
    if len(rows) > MAX_STORED_ROWS:
        stored["rows"] = rows[:MAX_STORED_ROWS]
        stored["row_count"] = MAX_STORED_ROWS
        stored["truncated"] = True
    conn = get_admin_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO app_data.query_history (user_id, question, result) "
                "VALUES (%s, %s, %s) RETURNING id",
                (user_id, question, Json(stored)),
            )
            new_id = cur.fetchone()[0]
        conn.commit()
        return str(new_id)
    finally:
        conn.close()
def list_history(user_id, limit=30):
    conn = get_admin_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, question, created_at FROM app_data.query_history "
                "WHERE user_id = %s ORDER BY created_at DESC LIMIT %s",
                (user_id, limit),
            )
            return [
                {"id": str(r[0]), "question": r[1], "created_at": r[2].isoformat()}
                for r in cur.fetchall()
            ]
    finally:
        conn.close()
def get_history_item(user_id, item_id):
    conn = get_admin_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, question, result, created_at FROM app_data.query_history "
                "WHERE id = %s AND user_id = %s",
                (item_id, user_id),
            )
            row = cur.fetchone()
            if row is None:
                return None
            return {
                "id": str(row[0]),
                "question": row[1],
                "result": row[2],
                "created_at": row[3].isoformat(),
            }
    finally:
        conn.close()