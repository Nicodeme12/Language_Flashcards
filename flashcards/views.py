import logging
import os
from functools import lru_cache

from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from datetime import timedelta
from .models import Deck, Card, Review, HelpRequest
from .serializers import CardSerializer
from rest_framework.exceptions import AuthenticationFailed
import jwt
from django.conf import settings
import requests

logger = logging.getLogger(__name__)


def generate_help_reply(message):
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        raise RuntimeError('OPENAI_API_KEY is not configured')

    response = requests.post(
        'https://api.openai.com/v1/chat/completions',
        headers={
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json',
        },
        json={
            'model': os.getenv('OPENAI_MODEL', 'gpt-4o-mini'),
            'messages': [
                {
                    'role': 'system',
                    'content': (
                        'You are a patient, professional language-learning tutor. '
                        'Answer the learner directly and kindly, explain the '
                        'relevant concept step by step, and include a short example '
                        'when useful. Do not invent context that the learner did not '
                        'provide. If the question is unclear, say what detail is '
                        'needed and offer one useful next step. Keep the answer '
                        'focused and under 250 words.'
                    ),
                },
                {'role': 'user', 'content': message},
            ],
            'temperature': 0.4,
            'max_completion_tokens': 500,
        },
        timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    reply = payload['choices'][0]['message']['content'].strip()
    if not reply:
        raise ValueError('OpenAI returned an empty help reply')
    return reply


# --- HELPER: Verify Supabase Token (manual JWKS fetch via requests) ---
@lru_cache(maxsize=4)
def _fetch_jwks(url):
    anon_key = getattr(settings, 'SUPABASE_ANON_KEY', '')
    response = requests.get(
        url,
        headers={"apikey": anon_key},
        timeout=10,
    )
    response.raise_for_status()
    return response.json().get("keys", [])


def _supabase_signing_key(token, algorithm):
    if algorithm == 'HS256':
        if not settings.SUPABASE_JWT_SECRET:
            raise AuthenticationFailed('Authentication is not configured on the server')
        return settings.SUPABASE_JWT_SECRET

    if algorithm in {'ES256', 'RS256'}:
        jwks_url = f'{settings.SUPABASE_URL}/auth/v1/.well-known/jwks.json'
        try:
            keys = _fetch_jwks(jwks_url)
            header = jwt.get_unverified_header(token)
            kid = header.get('kid')

            for key_data in keys:
                if key_data.get('kid') == kid:
                    if algorithm == 'ES256':
                        return jwt.algorithms.ECAlgorithm.from_jwk(key_data)
                    else:
                        return jwt.algorithms.RSAAlgorithm.from_jwk(key_data)

            if keys:
                if algorithm == 'ES256':
                    return jwt.algorithms.ECAlgorithm.from_jwk(keys[0])
                else:
                    return jwt.algorithms.RSAAlgorithm.from_jwk(keys[0])

            raise AuthenticationFailed('Matching signing key not found')
        except Exception as error:
            raise AuthenticationFailed(f'Unable to verify token: {error}') from error

    raise AuthenticationFailed('Unsupported token algorithm')


def _supabase_role(payload):
    app_metadata = payload.get('app_metadata')
    return app_metadata.get('role', 'learner') if isinstance(app_metadata, dict) else 'learner'


def verify_supabase_token(request, allowed_roles=('learner',)):
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        raise AuthenticationFailed('No token provided')

    token = auth_header.split(' ', 1)[1].strip()
    if not token:
        raise AuthenticationFailed('No token provided')
    if not settings.SUPABASE_URL:
        raise AuthenticationFailed('Authentication is not configured on the server')

    try:
        algorithm = jwt.get_unverified_header(token).get('alg')
        signing_key = _supabase_signing_key(token, algorithm)
        payload = jwt.decode(
            token,
            signing_key,
            algorithms=[algorithm],
            audience='authenticated',
            issuer=f"{settings.SUPABASE_URL}/auth/v1",
        )
    except jwt.ExpiredSignatureError:
        raise AuthenticationFailed('Token expired')
    except jwt.PyJWKClientError:
        raise AuthenticationFailed('Unable to verify token')
    except jwt.InvalidTokenError:
        raise AuthenticationFailed('Invalid token')

    if _supabase_role(payload) not in allowed_roles:
        raise AuthenticationFailed('Wrong role')
    return payload


# --- HELPER: Free Translation API ---
def get_translation(text, source, target):
    if source == target:
        return text

    response = requests.get(
        'https://api.mymemory.translated.net/get',
        params={'q': text, 'langpair': f'{source}|{target}'},
        timeout=5,
    )
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict):
        raise ValueError('Translation provider returned an invalid response')
    if data.get('responseStatus') != 200:
        raise ValueError('Translation provider could not translate this language pair')

    response_data = data.get('responseData')
    if not isinstance(response_data, dict):
        raise ValueError('Translation provider returned an invalid translation')
    translated_text = response_data.get('translatedText')
    if not translated_text:
        raise ValueError('Translation provider returned an empty translation')
    return translated_text


@api_view(['POST'])
@authentication_classes([])
def translate_text(request):
    try:
        verify_supabase_token(request)
    except AuthenticationFailed as e:
        return Response({'error': str(e)}, status=status.HTTP_401_UNAUTHORIZED)

    text = request.data.get('text')
    source_language = request.data.get('source_language')
    target_language = request.data.get('target_language')
    if not isinstance(text, str) or not text.strip():
        return Response(
            {'error': 'Text is required'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if len(text) > 500:
        return Response(
            {'error': 'Text cannot exceed 500 characters'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if (
        not isinstance(source_language, str)
        or not source_language.strip()
        or len(source_language) > 10
        or not isinstance(target_language, str)
        or not target_language.strip()
        or len(target_language) > 10
    ):
        return Response(
            {'error': 'Valid source and target languages are required'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        translation = get_translation(
            text.strip(), source_language, target_language
        )
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return Response(
            {'error': 'Automatic translation is unavailable for this pair'},
            status=status.HTTP_502_BAD_GATEWAY,
        )

    return Response({'translation': translation})


# 1. GET all cards and POST a new card
@api_view(['GET', 'POST'])
@authentication_classes([])
def card_list(request):
    try:
        payload = verify_supabase_token(request)
    except AuthenticationFailed as e:
        return Response({'error': str(e)}, status=status.HTTP_401_UNAUTHORIZED)

    if request.method == 'GET':
        cards = Card.objects.all()
        serializer = CardSerializer(cards, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        data = request.data.copy()
        deck_id = data.get('deck')
        try:
            deck = Deck.objects.get(pk=deck_id) if deck_id else Deck.objects.first()
        except (Deck.DoesNotExist, ValueError, TypeError):
            deck = None
        if deck is None:
            return Response(
                {'error': 'A valid deck is required to create a card'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        source_language = data.get('source_language', deck.source_language)
        target_language = data.get('target_language', deck.target_language)
        data['deck'] = deck.id
        data['source_language'] = source_language
        data['target_language'] = target_language

        # AUTO-TRANSLATE: If user sends 'front' but no 'back', translate it
        front_word = data.get('front')
        if front_word and not data.get('back'):
            try:
                data['back'] = get_translation(
                    front_word, source_language, target_language
                )
            except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
                logger.warning('Automatic card translation failed: %s', exc)
                return Response(
                    {
                        'error': (
                            'Automatic translation is unavailable for this pair. '
                            'Enter the translation manually and try again.'
                        )
                    },
                    status=status.HTTP_502_BAD_GATEWAY,
                )

        serializer = CardSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# 2. GET, PATCH, or DELETE a specific card
@api_view(['GET', 'PATCH', 'DELETE'])
@authentication_classes([])
def card_detail(request, card_id):
    try:
        verify_supabase_token(request)
    except AuthenticationFailed as e:
        return Response({'error': str(e)}, status=status.HTTP_401_UNAUTHORIZED)

    try:
        card = Card.objects.get(id=card_id)
    except Card.DoesNotExist:
        return Response({'error': 'Card not found'}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        return Response(CardSerializer(card).data)
    elif request.method == 'PATCH':
        serializer = CardSerializer(card, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    elif request.method == 'DELETE':
        card.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# 3. The Spaced Repetition Rule
@api_view(['POST'])
@authentication_classes([])
def rate_card(request, card_id):
    try:
        verify_supabase_token(request)
    except AuthenticationFailed as e:
        return Response({'error': str(e)}, status=status.HTTP_401_UNAUTHORIZED)

    try:
        card = Card.objects.get(id=card_id)
    except Card.DoesNotExist:
        return Response({"error": "Card not found"}, status=status.HTTP_404_NOT_FOUND)

    result = request.data.get('result')

    if result not in ['correct', 'wrong']:
        return Response({"error": "Result must be 'correct' or 'wrong'"}, status=status.HTTP_400_BAD_REQUEST)

    if result == 'correct':
        next_date = timezone.now().date() + timedelta(days=3)
    else:
        next_date = timezone.now().date() + timedelta(days=1)

    review = Review.objects.create(card=card, result=result, next_review=next_date)
    return Response({"message": "Review saved", "next_review": next_date}, status=status.HTTP_201_CREATED)


# 4. The Analytics Endpoint (Cards Due Today)
@api_view(['GET'])
@authentication_classes([])
def cards_due_today(request):
    try:
        verify_supabase_token(request)
    except AuthenticationFailed as e:
        return Response({'error': str(e)}, status=status.HTTP_401_UNAUTHORIZED)

    today = timezone.now().date()
    due_cards = []
    all_cards = Card.objects.all()

    for card in all_cards:
        latest_review = card.reviews.order_by('-id').first()
        if not latest_review or latest_review.next_review <= today:
            due_cards.append(card)

    serializer = CardSerializer(due_cards, many=True)
    return Response({"count": len(due_cards), "cards": serializer.data})


# 5. Deck List
@api_view(['GET', 'POST'])
@authentication_classes([])
def deck_list(request):
    try:
        payload = verify_supabase_token(request)
    except AuthenticationFailed as e:
        return Response({'error': str(e)}, status=status.HTTP_401_UNAUTHORIZED)

    user_email = payload.get('email', 'unknown@example.com')

    if request.method == 'GET':
        decks = Deck.objects.filter(user_email=user_email)
        return Response([{
            "id": d.id,
            "name": d.name,
            "source_language": d.source_language,
            "target_language": d.target_language
        } for d in decks])

    elif request.method == 'POST':
        name = request.data.get('name')
        source_lang = request.data.get('source_language', 'en')
        target_lang = request.data.get('target_language', 'rw')

        if not name:
            return Response({"error": "Name is required"}, status=status.HTTP_400_BAD_REQUEST)

        deck = Deck.objects.create(
            name=name,
            user_email=user_email,
            source_language=source_lang,
            target_language=target_lang
        )
        return Response({
            "id": deck.id,
            "name": deck.name,
            "source_language": deck.source_language,
            "target_language": deck.target_language
        }, status=status.HTTP_201_CREATED)


# 6. Deck Detail
@api_view(['GET', 'PATCH', 'DELETE'])
@authentication_classes([])
def deck_detail(request, deck_id):
    try:
        verify_supabase_token(request)
    except AuthenticationFailed as e:
        return Response({'error': str(e)}, status=status.HTTP_401_UNAUTHORIZED)

    try:
        deck = Deck.objects.get(id=deck_id)
    except Deck.DoesNotExist:
        return Response({'error': 'Deck not found'}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        return Response({
            "id": deck.id,
            "name": deck.name,
            "source_language": deck.source_language,
            "target_language": deck.target_language
        })
    elif request.method == 'PATCH':
        deck.name = request.data.get('name', deck.name)
        deck.source_language = request.data.get('source_language', deck.source_language)
        deck.target_language = request.data.get('target_language', deck.target_language)
        deck.save()
        return Response({
            "id": deck.id,
            "name": deck.name,
            "source_language": deck.source_language,
            "target_language": deck.target_language
        })
    elif request.method == 'DELETE':
        deck.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- 7. HELP REQUEST & TUTOR REPLY ENDPOINTS ---
@api_view(['POST', 'GET'])
@authentication_classes([])
def help_request(request):
    try:
        payload = verify_supabase_token(request)
    except AuthenticationFailed as e:
        return Response({'error': str(e)}, status=status.HTTP_401_UNAUTHORIZED)

    user_email = payload.get('email', 'unknown@example.com')

    if request.method == 'POST':
        if _supabase_role(payload) not in ('learner',):
            return Response({'error': 'Only learners can submit help requests'}, status=status.HTTP_403_FORBIDDEN)

        message = str(request.data.get('message', '')).strip()
        if not message:
            return Response({"error": "Message cannot be empty"}, status=status.HTTP_400_BAD_REQUEST)
        if len(message) < 10:
            return Response({"error": "Please provide at least 10 characters of detail"}, status=status.HTTP_400_BAD_REQUEST)
        if len(message) > 2000:
            return Response({"error": "Message cannot exceed 2000 characters"}, status=status.HTTP_400_BAD_REQUEST)

        help_req = HelpRequest.objects.create(user_email=user_email, message=message)
        try:
            help_req.reply = generate_help_reply(message)
            help_req.reply_source = 'ai'
            help_req.status = 'answered'
            help_req.replied_at = timezone.now()
            help_req.save(
                update_fields=['reply', 'reply_source', 'status', 'replied_at']
            )
        except RuntimeError as exc:
            logger.error('Could not generate help reply: %s', exc)
            return Response({
                'message': 'Your request was saved, but an automatic reply is unavailable right now.',
                'id': help_req.id,
                'status': help_req.status,
                'reply': help_req.reply,
                'reply_source': help_req.reply_source,
                'created_at': help_req.created_at,
                'replied_at': help_req.replied_at,
            }, status=status.HTTP_201_CREATED)
        except requests.RequestException as exc:
            logger.error('OpenAI help reply request failed: %s', exc)
            return Response({
                'message': 'Your request was saved, but an automatic reply is temporarily unavailable. A tutor can follow up.',
                'id': help_req.id,
                'status': help_req.status,
                'reply': help_req.reply,
                'reply_source': help_req.reply_source,
                'created_at': help_req.created_at,
                'replied_at': help_req.replied_at,
            }, status=status.HTTP_201_CREATED)
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            logger.error('Could not read OpenAI help reply: %s', exc)
            return Response({
                'message': 'Your request was saved, but an automatic reply could not be prepared. A tutor can follow up.',
                'id': help_req.id,
                'status': help_req.status,
                'reply': help_req.reply,
                'reply_source': help_req.reply_source,
                'created_at': help_req.created_at,
                'replied_at': help_req.replied_at,
            }, status=status.HTTP_201_CREATED)

        return Response({
            "message": "Help request sent successfully!",
            "id": help_req.id,
            "status": help_req.status,
            "reply": help_req.reply,
            "reply_source": help_req.reply_source,
            "created_at": help_req.created_at,
            "replied_at": help_req.replied_at,
        }, status=status.HTTP_201_CREATED)

    elif request.method == 'GET':
        role = _supabase_role(payload)
        help_requests = HelpRequest.objects.all().order_by('-created_at')
        if role == 'learner':
            help_requests = help_requests.filter(user_email=user_email)

        data = [{
            "id": r.id,
            "email": r.user_email,
            "message": r.message,
            "status": r.status,
            "reply": r.reply,
            "reply_source": r.reply_source,
            "created_at": r.created_at,
            "replied_at": r.replied_at,
        } for r in help_requests]
        return Response(data)


@api_view(['POST'])
@authentication_classes([])
def reply_to_help(request, help_id):
    try:
        verify_supabase_token(request, allowed_roles=('tutor', 'admin'))
    except AuthenticationFailed as e:
        return Response({'error': str(e)}, status=status.HTTP_401_UNAUTHORIZED)

    reply_text = str(request.data.get('reply', '')).strip()
    if not reply_text:
        return Response({"error": "Reply cannot be empty"}, status=status.HTTP_400_BAD_REQUEST)
    if len(reply_text) < 10:
        return Response({"error": "Please provide at least 10 characters in the reply"}, status=status.HTTP_400_BAD_REQUEST)
    if len(reply_text) > 2000:
        return Response({"error": "Reply cannot exceed 2000 characters"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        help_req = HelpRequest.objects.get(id=help_id)
        help_req.reply = reply_text
        help_req.reply_source = 'tutor'
        help_req.status = 'resolved'
        help_req.replied_at = timezone.now()
        help_req.save(update_fields=['reply', 'reply_source', 'status', 'replied_at'])
        return Response({
            "message": "Reply sent successfully!",
            "reply": reply_text,
            "status": "resolved",
            "replied_at": help_req.replied_at,
        }, status=status.HTTP_200_OK)
    except HelpRequest.DoesNotExist:
        return Response({"error": "Help request not found"}, status=status.HTTP_404_NOT_FOUND)
