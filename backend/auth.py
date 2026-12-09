import time
import requests
from config import SUPABASE_PUBLISHABLE_KEY, SUPABASE_URL
CACHE_SECONDS = 60
_cache = {}
class AuthError(Exception):
    """Raised when a login token is missing, invalid, or expired."""
def verify_token(token):
    """Asks Supabase whether the token is valid. Returns {"id": ..., "email": ...}."""
    now = time.time()
    cached = _cache.get(token)
    if cached and cached[0] > now:
        return cached[1]
    try:
        response = requests.get(
            f"{SUPABASE_URL}/auth/v1/user",
            headers={"Authorization": f"Bearer {token}", "apikey": SUPABASE_PUBLISHABLE_KEY},
            timeout=10,
        )
    except requests.RequestException:
        raise AuthError("Could not check your login. Please try again.")
    if response.status_code in (401, 403):
        raise AuthError("Your session has expired. Please sign in again.")
    if response.status_code != 200:
        raise AuthError("Could not check your login. Please try again.")
    data = response.json()
    user = {"id": data["id"], "email": data.get("email")}
    if len(_cache) > 500:
        for key in [k for k, v in _cache.items() if v[0] <= now]:
            del _cache[key]
    _cache[token] = (now + CACHE_SECONDS, user)
    return user