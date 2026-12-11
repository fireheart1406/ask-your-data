import re
import time
from google import genai
from google.genai import types
from config import GEMINI_API_KEY, GEMINI_FALLBACK_MODEL, GEMINI_MODEL
_client = None
def _get_client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client
SHOP_PROMPT = """You are an expert PostgreSQL data analyst. You turn questions into SQL.
Rules:
1. Write exactly ONE read-only PostgreSQL SELECT query (CTEs are allowed).
2. Use only the tables and columns in the schema you are given.
3. Use table names without a schema prefix (write customers, not shop.customers).
4. Return ONLY the SQL. No explanation and no markdown fences.
5. Give result columns short readable aliases.
6. For "top N" questions, ORDER BY the right column and LIMIT N.
7. Only return the columns the question asks for. Do not add extra columns.
8. When the question asks for a rounded number, use ROUND(value, 2) on a numeric value.
9. Use INNER JOIN by default. Use LEFT JOIN only when the question asks about rows that
   may have no match (for example "customers who never ordered").
10. Put filters such as status <> 'cancelled' in the WHERE clause. Never put a filter on a
    joined table inside a LEFT JOIN's ON clause, because that keeps the unwanted rows.
Business definitions:
- Anything about sales, "sold", revenue, spend, or order value is calculated from
  order_items as quantity * unit_price, and EXCLUDES orders whose status is 'cancelled',
  unless the question says otherwise.
- Pattern for revenue grouped by something: INNER JOIN order_items to orders, then INNER JOIN
  to the table you group by, and filter with WHERE. Example:
  SELECT o.payment_method, SUM(oi.quantity * oi.unit_price) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'cancelled'
  GROUP BY o.payment_method
  Do not start from the table you group by and LEFT JOIN toward orders.
- "Order value" means the total of all items in one order.
- Questions about "placing" or "ordering" count every order regardless of status.
- When a question names a year or month, filter with EXTRACT(YEAR FROM ...) / EXTRACT(MONTH FROM ...).
  Month numbers are 1 to 12.
If the question cannot be answered from this schema, return exactly:
SELECT 'This cannot be answered from the available data' AS message
"""
UPLOAD_PROMPT = """You are an expert PostgreSQL data analyst. You turn questions into SQL over a table of uploaded data.
Rules:
1. Write exactly ONE read-only PostgreSQL SELECT query (CTEs are allowed).
2. Use only the tables and columns in the schema you are given. Use their names exactly as listed.
3. Use table names without a schema prefix.
4. Return ONLY the SQL. No explanation and no markdown fences.
5. Give result columns short readable aliases.
6. For "top N" questions, ORDER BY the right column and LIMIT N.
7. Only return the columns the question asks for. Do not add extra columns.
8. When the question asks for a rounded number, use ROUND(value, 2) on a numeric value.
9. Match text values using the allowed values listed in the schema when they are given.
   For other text matching, use ILIKE so capitalisation does not matter.
10. When a question names a year or month, filter with EXTRACT(YEAR FROM ...) / EXTRACT(MONTH FROM ...)
    on a date column. Month numbers are 1 to 12.
11. Use GROUP BY only for "each" or "per" questions. Totals and averages over the whole table need none.
12. Questions about "rows" or "records" count the rows of the table.
If the question cannot be answered from this schema, return exactly:
SELECT 'This cannot be answered from the available data' AS message
"""
def _prompt_for(kind):
    return SHOP_PROMPT if kind == "shop" else UPLOAD_PROMPT
def _clean_sql(text):
    text = (text or "").strip()
    text = re.sub(r"^```(?:sql)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()
def _is_busy_error(error):
    message = str(error)
    return "429" in message or "RESOURCE_EXHAUSTED" in message or "503" in message or "UNAVAILABLE" in message
def _call_one_model(model, contents, system_prompt, attempts=3):
    """Tries one model a few times, waiting longer each time it is busy."""
    last_error = None
    for attempt in range(attempts):
        try:
            response = _get_client().models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0,
                ),
            )
            return response.text or ""
        except Exception as e:
            last_error = e
            if _is_busy_error(e):
                time.sleep(4 * (attempt + 1))
                continue
            raise
    raise last_error
def _call_model(contents, system_prompt):
    """Main model first, then the backup model if the main one stays busy."""
    models = [m for m in (GEMINI_MODEL, GEMINI_FALLBACK_MODEL) if m]
    last_error = None
    for model in models:
        try:
            return _call_one_model(model, contents, system_prompt)
        except Exception as e:
            last_error = e
            if not _is_busy_error(e):
                raise
    raise last_error
def generate_sql(question, schema_text, kind="shop"):
    contents = (
        f"DATABASE SCHEMA:\n{schema_text}\n\n"
        f"QUESTION: {question}\n\n"
        "SQL:"
    )
    return _clean_sql(_call_model(contents, _prompt_for(kind)))
def fix_sql(question, schema_text, bad_sql, error_message, kind="shop"):
    contents = (
        f"DATABASE SCHEMA:\n{schema_text}\n\n"
        f"QUESTION: {question}\n\n"
        f"You wrote this SQL:\n{bad_sql}\n\n"
        f"It failed with this error:\n{error_message}\n\n"
        "Write a corrected SQL query. Return ONLY the SQL."
    )
    return _clean_sql(_call_model(contents, _prompt_for(kind)))