from django.urls import path
from . import views

urlpatterns = [
    # Deck routes
    path('decks/', views.deck_list, name='deck-list'),
    path('decks/<int:deck_id>/', views.deck_detail, name='deck-detail'),
    
    # Card routes
    path('translate/', views.translate_text, name='translate-text'),
    path('cards/', views.card_list, name='card-list'),
    path('cards/due/', views.cards_due_today, name='cards-due'), # Must be before <int:card_id>
    path('cards/<int:card_id>/', views.card_detail, name='card-detail'),
    path('cards/<int:card_id>/rate/', views.rate_card, name='rate-card'),
        path('help/', views.help_request, name='help-request'),
            path('help/<int:help_id>/reply/', views.reply_to_help, name='reply-help'),
]

