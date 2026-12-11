import os
from dotenv import load_dotenv
load_dotenv()
REQUIRED = [
    "GEMINI_API_KEY", "DB_HOST", "DB_PORT", "DB_NAME",
    "ADMIN_USER", "ADMIN_PASSWORD", "READONLY_USER", "READONLY_PASSWORD",
    "SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY",
]
missing = [name for name in REQUIRED if not os.getenv(name)]
if missing:
    raise RuntimeError(f"Missing values in .env: {', '.join(missing)}")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "postgres")
ADMIN_USER = os.getenv("ADMIN_USER")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")
READONLY_USER = os.getenv("READONLY_USER")
READONLY_PASSWORD = os.getenv("READONLY_PASSWORD")
READONLY_ROLE = os.getenv("READONLY_ROLE", READONLY_USER.split(".")[0])
SUPABASE_URL = os.getenv("SUPABASE_URL").rstrip("/")
SUPABASE_PUBLISHABLE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY")
SCHEMA_NAME = "shop"                                   # the sample dataset's schema
MAX_ROWS = int(os.getenv("MAX_ROWS", "500"))           # most rows we ever return
QUERY_TIMEOUT_MS = int(os.getenv("QUERY_TIMEOUT_MS", "5000"))   # 5seconds
MAX_RETRIES = 2                                        # how many times ai allowed to fix a failed query
MAX_UPLOAD_MB = 5
MAX_UPLOAD_ROWS = 50000
MAX_UPLOAD_COLUMNS = 30
MAX_DATASETS_PER_USER = 3