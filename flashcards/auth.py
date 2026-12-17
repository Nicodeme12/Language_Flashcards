import base64
import json
import logging
import jwt
from jwt import PyJWKClient
from django.conf import settings
from rest_framework.response import Response
from rest_framework import status

logger = logging.getLogger(__name__)


def _decode_payload(token):
    try:
        payload = token.split('.')[1]
        payload += '=' * (-len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(payload))
    except (ValueError, IndexError, json.JSONDecodeError):
        return None


def _get_jwks_client():
    supabase_url = getattr(settings, 'SUPABASE_URL', '').rstrip('/')
    anon_key = getattr(settings, 'SUPABASE_ANON_KEY', '')
    jwks_url = f"{supabase_url}/auth/v1/.well-known/jwks.json"
    return PyJWKClient(
        jwks_url,
        headers={"apikey": anon_key},
        cache_keys=True,
        lifespan=300,
    )


def _verify_token(token):
    header = jwt.get_unverified_header(token)
    alg = header.get('alg', 'HS256')

    if alg in ('ES256', 'RS256'):
        client = _get_jwks_client()
        signing_key = client.get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=[alg],
            audience='authenticated',
        )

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
    except jwt.InvalidTokenError as e:
        return Response({"error": f"Invalid access token: {str(e)}"}, status=status.HTTP_401_UNAUTHORIZED)
    except Exception as e:
        return Response({"error": f"Unable to verify token: {str(e)}"}, status=status.HTTP_401_UNAUTHORIZED)
    except Exception as e:
        logger.exception("JWT verification failed unexpectedly")
        return Response({"error": f"Unable to verify token: {str(e)}"}, status=status.HTTP_401_UNAUTHORIZED)

    role = payload.get('app_metadata', {}).get('role') or payload.get('role') or 'learner'
    if role not in ('learner', 'admin'):
        return Response({"error": "Learner role required"}, status=status.HTTP_403_FORBIDDEN)
    return None
