import base64
import json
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


def require_learner(request):
    authorization = request.headers.get('Authorization', '')
    if not authorization.startswith('Bearer '):
        return Response({"error": "Authentication required"}, status=status.HTTP_401_UNAUTHORIZED)

    token = authorization.split(' ', 1)[1]
    secret = getattr(settings, 'SUPABASE_JWT_SECRET', '')
    if not secret:
        return Response({"error": "Server authentication is not configured"}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

    try:
        import jwt
        payload = jwt.decode(token, secret, algorithms=['HS256'], audience='authenticated')
    except jwt.ExpiredSignatureError:
        return Response({"error": "Access token has expired"}, status=status.HTTP_401_UNAUTHORIZED)
    except jwt.InvalidTokenError:
        return Response({"error": "Invalid access token"}, status=status.HTTP_401_UNAUTHORIZED)

    role = payload.get('app_metadata', {}).get('role') or payload.get('role') or 'learner'
    if role not in ('learner', 'admin'):
        return Response({"error": "Learner role required"}, status=status.HTTP_403_FORBIDDEN)
    return None
