import base64
import json
import requests
import jwt
from django.conf import settings
from rest_framework.response import Response
from rest_framework import status


def _decode_payload(token):
    try:
        payload = token.split('.')[1]
        payload += '=' * (-len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(payload))
    except (ValueError, IndexError, json.JSONDecodeError):
        return None


def _fetch_jwks():
    supabase_url = getattr(settings, 'SUPABASE_URL', '').rstrip('/')
    if not supabase_url:
        raise jwt.InvalidTokenError('SUPABASE_URL not configured')
    jwks_url = f"{supabase_url}/auth/v1/.well-known/jwks.json"
    # Supabase requires apikey header for JWKS
    apikey = getattr(settings, 'SUPABASE_ANON_KEY', '') or getattr(settings, 'SUPABASE_JWT_SECRET', '')
    headers = {}
    if apikey:
        headers['apikey'] = apikey
    resp = requests.get(jwks_url, headers=headers, timeout=10)
    resp.raise_for_status()
    return resp.json().get('keys', [])


def _verify_token(token):
    header = jwt.get_unverified_header(token)
    alg = header.get('alg', 'HS256')

    if alg in ('ES256', 'RS256'):
        keys = _fetch_jwks()
        kid = header.get('kid')
        key_data = None
        if kid:
            matched = [k for k in keys if k.get('kid') == kid]
            key_data = matched[0] if matched else None
        if not key_data and keys:
            key_data = keys[0]
        if not key_data:
            raise jwt.InvalidTokenError('Matching signing key not found')
        if alg == 'ES256':
            public_key = jwt.algorithms.ECAlgorithm.from_jwk(json.dumps(key_data))
        else:
            public_key = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(key_data))
        return jwt.decode(token, public_key, algorithms=[alg], audience='authenticated')

    # Legacy HS256 fallback
    secret = getattr(settings, 'SUPABASE_JWT_SECRET', '')
    if not secret:
        raise jwt.InvalidTokenError('SUPABASE_JWT_SECRET not configured')
    return jwt.decode(token, secret, algorithms=['HS256'], audience='authenticated')


def require_learner(request):
    authorization = request.headers.get('Authorization', '')
    if not authorization.startswith('Bearer '):
        return Response({"error": "Authentication required"}, status=status.HTTP_401_UNAUTHORIZED)

    token = authorization.split(' ', 1)[1]

    try:
        payload = _verify_token(token)
    except jwt.ExpiredSignatureError:
        return Response({"error": "Access token has expired"}, status=status.HTTP_401_UNAUTHORIZED)
    except jwt.InvalidTokenError:
        return Response({"error": "Invalid access token"}, status=status.HTTP_401_UNAUTHORIZED)
    except Exception:
        return Response({"error": "Unable to verify token"}, status=status.HTTP_401_UNAUTHORIZED)

    role = payload.get('app_metadata', {}).get('role') or payload.get('role') or 'learner'
    if role not in ('learner', 'admin'):
        return Response({"error": "Learner role required"}, status=status.HTTP_403_FORBIDDEN)
    return None
