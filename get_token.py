import sys

import requests


def get_access_token() -> str:
    supabase_url = "https://pdaujiwoopfirfclorx.supabase.co"
    anon_key = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InBkYXVqaXdvb2ZwZmlyZmNsb3J4Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTUxNTA5ODQsImV4cCI6MjExMDcyNjk4NH0.r2xRomEP3C-qQUfz60uByH5ObggpkjzwzPluiF9D9gg"
    email = "nicodemetuyubahe7@gmail.com"
    password = "oketcho2002@#"

    url = f"{supabase_url.rstrip('/')}/auth/v1/token?grant_type=password"
    headers = {
        "apikey": anon_key,
        "Content-Type": "application/json",
    }
    data = {"email": email, "password": password}

    response = requests.post(url, headers=headers, json=data, timeout=30)
    try:
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        details = ""
        try:
            details = response.json().get("msg", "")
        except requests.JSONDecodeError:
            details = response.text
        raise RuntimeError(details or str(exc)) from exc
    except ValueError as exc:
        raise RuntimeError("Supabase returned invalid JSON") from exc

    access_token = payload.get("access_token")
    if not access_token:
        raise RuntimeError("Supabase response did not include an access_token")
    return access_token


if __name__ == "__main__":
    try:
        token = get_access_token()
        print("SUCCESS! Copy this token:\n")
        print(token)
    except (RuntimeError, requests.RequestException) as exc:
        print(f"Error getting token: {exc}", file=sys.stderr)
        sys.exit(1)