from django.test import TestCase
from rest_framework.test import APIClient
from django.contrib.admin.sites import AdminSite
from django.test import RequestFactory
from .models import Card, Deck, Review, HelpRequest
from .views import get_translation
from .admin import HelpRequestAdmin
from unittest.mock import patch

class FlashcardAPITests(TestCase):
    def setUp(self):
        # CLEAR OLD DATA JUST IN CASE
        Review.objects.all().delete()
        Card.objects.all().delete()
        Deck.objects.all().delete()

        self.client = APIClient()
        self.deck = Deck.objects.create(name="Test Deck")
        self.card = Card.objects.create(deck=self.deck, front="Hello", back="Bonjour")
        jwt_header_patcher = patch(
            'flashcards.views.jwt.get_unverified_header',
            return_value={'alg': 'HS256'},
        )
        jwt_header_patcher.start()
        self.addCleanup(jwt_header_patcher.stop)

    # ... keep the rest of the tests exactly the same ...

    @patch('flashcards.views.requests.get')
    def test_translation_uses_selected_language_pair(self, mock_get):
        mock_response = mock_get.return_value
        mock_response.json.return_value = {
            'responseStatus': 200,
            'responseData': {'translatedText': 'Bonjour'},
        }

        translation = get_translation('Muraho & friends', 'rw', 'fr')

        self.assertEqual(translation, 'Bonjour')
        mock_get.assert_called_once_with(
            'https://api.mymemory.translated.net/get',
            params={'q': 'Muraho & friends', 'langpair': 'rw|fr'},
            timeout=5,
        )

    @patch('flashcards.views.get_translation')
    @patch('jwt.decode')
    def test_translate_endpoint_returns_translation_for_selected_pair(
        self, mock_decode, mock_translate
    ):
        mock_decode.return_value = {
            'email': 'learner@example.com',
            'user_metadata': {'role': 'learner'},
        }
        mock_translate.return_value = 'Bonjour'
        self.client.credentials(HTTP_AUTHORIZATION='Bearer fake-token')

        response = self.client.post(
            '/api/translate/',
            {
                'text': 'Muraho',
                'source_language': 'rw',
                'target_language': 'fr',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {'translation': 'Bonjour'})
        mock_translate.assert_called_once_with('Muraho', 'rw', 'fr')
        mock_decode.assert_called_once_with(
            'fake-token',
            'test-only-secret',
            algorithms=['HS256'],
            audience='authenticated',
            issuer='https://test.supabase.co/auth/v1',
        )

    @patch('jwt.decode')
    def test_translate_endpoint_rejects_empty_text(self, mock_decode):
        mock_decode.return_value = {
            'email': 'learner@example.com',
            'user_metadata': {'role': 'learner'},
        }
        self.client.credentials(HTTP_AUTHORIZATION='Bearer fake-token')

        response = self.client.post(
            '/api/translate/',
            {'text': ' ', 'source_language': 'rw', 'target_language': 'fr'},
        )

        self.assertEqual(response.status_code, 400)

    @patch('flashcards.views.get_translation')
    @patch('jwt.decode')
    def test_translate_endpoint_reports_unavailable_translation(
        self, mock_decode, mock_translate
    ):
        mock_decode.return_value = {
            'email': 'learner@example.com',
            'user_metadata': {'role': 'learner'},
        }
        mock_translate.side_effect = ValueError('unsupported language pair')
        self.client.credentials(HTTP_AUTHORIZATION='Bearer fake-token')

        response = self.client.post(
            '/api/translate/',
            {
                'text': 'Muraho',
                'source_language': 'rw',
                'target_language': 'fr',
            },
        )

        self.assertEqual(response.status_code, 502)
        self.assertIn('error', response.data)

    @patch('jwt.decode')
    def test_1_rate_card_success(self, mock_decode):
        # 1. SUCCESS TEST
        mock_decode.return_value = {"user_metadata": {"role": "learner"}}
        self.client.credentials(HTTP_AUTHORIZATION='Bearer fake-token')
        
        response = self.client.post(f'/api/cards/{self.card.id}/rate/', {'result': 'correct'})
        
        self.assertEqual(response.status_code, 201)
        self.assertIn('next_review', response.data)
        self.assertEqual(Review.objects.count(), 1)

    @patch('jwt.decode')
    def test_2_rate_card_bad_input(self, mock_decode):
        # 2. BAD INPUT TEST (400)
        mock_decode.return_value = {"user_metadata": {"role": "learner"}}
        self.client.credentials(HTTP_AUTHORIZATION='Bearer fake-token')
        
        response = self.client.post(f'/api/cards/{self.card.id}/rate/', {'result': 'banana'})
        
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['error'], "Result must be 'correct' or 'wrong'")

    @patch('jwt.decode')
    def test_3_wrong_role(self, mock_decode):
        # 3. WRONG ROLE TEST (401)
        mock_decode.return_value = {"app_metadata": {"role": "admin"}}
        self.client.credentials(HTTP_AUTHORIZATION='Bearer fake-token')
        
        response = self.client.post(f'/api/cards/{self.card.id}/rate/', {'result': 'correct'})
        
        self.assertEqual(response.status_code, 401)

    @patch('jwt.decode')
    def test_4_missing_card_404(self, mock_decode):
        # 4. MISSING RECORD TEST (404)
        mock_decode.return_value = {"user_metadata": {"role": "learner"}}
        self.client.credentials(HTTP_AUTHORIZATION='Bearer fake-token')
        
        response = self.client.post('/api/cards/9999/rate/', {'result': 'correct'})
        
        self.assertEqual(response.status_code, 404)

    @patch('jwt.decode')
    def test_5_no_token_401(self, mock_decode):
        # 5. NO TOKEN TEST (401)
        # No credentials set
        response = self.client.post(f'/api/cards/{self.card.id}/rate/', {'result': 'correct'})
        self.assertEqual(response.status_code, 401)

    def test_token_with_unsupported_algorithm_is_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION='Bearer fake-token')

        with patch(
            'flashcards.views.jwt.get_unverified_header',
            return_value={'alg': 'none'},
        ), patch('jwt.decode') as mock_decode:
            response = self.client.post(
                f'/api/cards/{self.card.id}/rate/',
                {'result': 'correct'},
            )

        self.assertEqual(response.status_code, 401)
        mock_decode.assert_not_called()

    @patch('jwt.decode')
    @patch('flashcards.views._supabase_jwks_client')
    def test_asymmetric_token_uses_supabase_jwks(self, mock_jwks_client, mock_decode):
        mock_jwks_client.return_value.get_signing_key_from_jwt.return_value.key = 'public-key'
        mock_decode.return_value = {'app_metadata': {'role': 'learner'}}
        self.client.credentials(HTTP_AUTHORIZATION='Bearer fake-token')

        with patch(
            'flashcards.views.jwt.get_unverified_header',
            return_value={'alg': 'ES256'},
        ):
            response = self.client.post(
                f'/api/cards/{self.card.id}/rate/',
                {'result': 'correct'},
            )

        self.assertEqual(response.status_code, 201)
        mock_jwks_client.assert_called_once_with(
            'https://test.supabase.co/auth/v1/.well-known/jwks.json'
        )
        mock_decode.assert_called_once_with(
            'fake-token',
            'public-key',
            algorithms=['ES256'],
            audience='authenticated',
            issuer='https://test.supabase.co/auth/v1',
        )

    @patch('flashcards.views.get_translation')
    @patch('jwt.decode')
    def test_create_card_translates_from_selected_source_to_target(
        self, mock_decode, mock_translate
    ):
        mock_decode.return_value = {
            'email': 'learner@example.com',
            'user_metadata': {'role': 'learner'},
        }
        mock_translate.return_value = 'Bonjour'
        self.client.credentials(HTTP_AUTHORIZATION='Bearer fake-token')

        response = self.client.post(
            '/api/cards/',
            {
                'front': 'Muraho',
                'deck': self.deck.id,
                'source_language': 'rw',
                'target_language': 'fr',
            },
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['back'], 'Bonjour')
        self.assertEqual(response.data['source_language'], 'rw')
        self.assertEqual(response.data['target_language'], 'fr')
        mock_translate.assert_called_once_with('Muraho', 'rw', 'fr')

    @patch('flashcards.views.get_translation')
    @patch('jwt.decode')
    def test_card_creation_surfaces_translation_failure(
        self, mock_decode, mock_translate
    ):
        mock_decode.return_value = {
            'email': 'learner@example.com',
            'user_metadata': {'role': 'learner'},
        }
        mock_translate.side_effect = ValueError('unsupported language pair')
        self.client.credentials(HTTP_AUTHORIZATION='Bearer fake-token')

        response = self.client.post(
            '/api/cards/',
            {
                'front': 'Muraho',
                'deck': self.deck.id,
                'source_language': 'rw',
                'target_language': 'fr',
            },
        )

        self.assertEqual(response.status_code, 502)
        self.assertIn('error', response.data)
        self.assertEqual(Card.objects.count(), 1)

    @patch('jwt.decode')
    def test_help_request_requires_detail_and_filters_by_learner(self, mock_decode):
        HelpRequest.objects.create(
            user_email='learner@example.com',
            message='I need help understanding this card.',
        )
        HelpRequest.objects.create(
            user_email='other@example.com',
            message='Another learner needs help.',
        )
        mock_decode.return_value = {
            'email': 'learner@example.com',
            'user_metadata': {'role': 'learner'},
        }
        self.client.credentials(HTTP_AUTHORIZATION='Bearer fake-token')

        short_response = self.client.post('/api/help/', {'message': 'Help'})
        self.assertEqual(short_response.status_code, 400)

        get_response = self.client.get('/api/help/')
        self.assertEqual(get_response.status_code, 200)
        self.assertEqual(len(get_response.data), 1)
        self.assertEqual(get_response.data[0]['email'], 'learner@example.com')

    @patch('jwt.decode')
    def test_tutor_can_reply_and_resolve_help_request(self, mock_decode):
        help_request = HelpRequest.objects.create(
            user_email='learner@example.com',
            message='I need help understanding this card.',
        )
        mock_decode.return_value = {
            'email': 'tutor@example.com',
            'app_metadata': {'role': 'tutor'},
        }
        self.client.credentials(HTTP_AUTHORIZATION='Bearer fake-token')

        response = self.client.post(
            f'/api/help/{help_request.id}/reply/',
            {'reply': 'Review the word pair, then compare it with the example in the next card.'},
        )

        self.assertEqual(response.status_code, 200)
        help_request.refresh_from_db()
        self.assertEqual(help_request.status, 'resolved')
        self.assertIsNotNone(help_request.replied_at)

    @patch('jwt.decode')
    def test_user_metadata_cannot_grant_tutor_access(self, mock_decode):
        help_request = HelpRequest.objects.create(
            user_email='learner@example.com',
            message='I need help understanding this card.',
        )
        mock_decode.return_value = {
            'user_metadata': {'role': 'tutor'},
        }
        self.client.credentials(HTTP_AUTHORIZATION='Bearer fake-token')

        response = self.client.post(
            f'/api/help/{help_request.id}/reply/',
            {'reply': 'You should review this again.'},
        )

        self.assertEqual(response.status_code, 401)

    @patch('flashcards.views.generate_help_reply')
    @patch('jwt.decode')
    def test_help_request_returns_and_saves_ai_reply(self, mock_decode, mock_generate):
        mock_decode.return_value = {
            'email': 'learner@example.com',
            'user_metadata': {'role': 'learner'},
        }
        mock_generate.return_value = 'Here is a clear explanation with an example.'
        self.client.credentials(HTTP_AUTHORIZATION='Bearer fake-token')

        response = self.client.post(
            '/api/help/',
            {'message': 'Please explain how to remember this vocabulary.'},
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['status'], 'answered')
        self.assertEqual(response.data['reply_source'], 'ai')
        self.assertEqual(response.data['reply'], mock_generate.return_value)
        self.assertIsNotNone(response.data['created_at'])
        self.assertIsNotNone(response.data['replied_at'])
        saved_request = HelpRequest.objects.get(id=response.data['id'])
        self.assertEqual(saved_request.reply, mock_generate.return_value)

    @patch('flashcards.views.generate_help_reply')
    @patch('jwt.decode')
    def test_help_request_is_saved_when_ai_reply_is_unavailable(
        self, mock_decode, mock_generate
    ):
        mock_decode.return_value = {
            'email': 'learner@example.com',
            'user_metadata': {'role': 'learner'},
        }
        mock_generate.side_effect = RuntimeError('OPENAI_API_KEY is not configured')
        self.client.credentials(HTTP_AUTHORIZATION='Bearer fake-token')

        response = self.client.post(
            '/api/help/',
            {'message': 'Please explain how to remember this vocabulary.'},
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['status'], 'pending')
        self.assertIsNotNone(response.data['created_at'])
        saved_request = HelpRequest.objects.get(id=response.data['id'])
        self.assertEqual(saved_request.message, 'Please explain how to remember this vocabulary.')
        self.assertIsNone(saved_request.reply)

    def test_admin_reply_sets_reply_source_status_and_timestamp(self):
        help_request = HelpRequest.objects.create(
            user_email='learner@example.com',
            message='Please explain how to remember this vocabulary.',
        )
        help_request.reply = 'Break the word into smaller parts and practise with an example.'
        model_admin = HelpRequestAdmin(HelpRequest, AdminSite())

        model_admin.save_model(
            RequestFactory().post('/admin/flashcards/helprequest/'),
            help_request,
            form=None,
            change=True,
        )

        help_request.refresh_from_db()
        self.assertEqual(help_request.status, 'resolved')
        self.assertEqual(help_request.reply_source, 'tutor')
        self.assertIsNotNone(help_request.replied_at)