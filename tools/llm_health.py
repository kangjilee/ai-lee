import os, requests

def _check(base_url: str, api_key: str, timeout=3):
    try:
        r = requests.get(base_url.rstrip('/') + "/models",
                         headers={"Authorization": f"Bearer {api_key}"},
                         timeout=timeout)
        return r.ok, (r.json() if r.headers.get("content-type","").startswith("application/json") else r.text)
    except Exception as e:
        return False, str(e)

def pick_healthy_endpoint():
    p_url = os.getenv("AI_BASE_URL", "http://127.0.0.1:1234/v1")
    p_key = os.getenv("AI_API_KEY", "lm-studio")
    model = os.getenv("AI_MODEL", "gpt-4o-mini")

    ok, info = _check(p_url, p_key)
    if ok:
        return {"base_url": p_url, "api_key": p_key, "model": model, "source":"primary", "info":info}

    f_url = os.getenv("AI_FALLBACK_BASE_URL", "").strip()
    f_key = os.getenv("AI_FALLBACK_API_KEY", "").strip()
    f_model = os.getenv("AI_FALLBACK_MODEL", "").strip() or model
    if f_url and f_key:
        ok2, info2 = _check(f_url, f_key)
        if ok2:
            return {"base_url": f_url, "api_key": f_key, "model": f_model, "source":"fallback", "info":info2}

    return {"base_url": p_url, "api_key": p_key, "model": model, "source":"unhealthy", "error":info}