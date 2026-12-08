from django.db import models
from django.contrib.auth.models import User # Import User for linking decks to specific accounts

class Deck(models.Model):
    # Added user so every user has their own decks
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True) 
    
    name = models.CharField(max_length=100, unique=True)
    
    # --- NEW LANGUAGE FIELDS ---
    source_language = models.CharField(max_length=10, default='en') # e.g., "en" (Language they know)
    target_language = models.CharField(max_length=10, default='rw') # e.g., "rw" (Language they are learning)
    # ---------------------------

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'decks'

    def __str__(self):
        return self.name

class Card(models.Model):
    deck = models.ForeignKey(Deck, on_delete=models.CASCADE, related_name='cards')
    front = models.TextField(blank=False)
    # Changed blank=False to blank=True so the API can fill it in automatically
    back = models.TextField(blank=True, null=True) 
    source_language = models.CharField(max_length=10, default='en')
    target_language = models.CharField(max_length=10, default='rw')

    class Meta:
        db_table = 'cards'

    def __str__(self):
        return self.front

class Review(models.Model):
    card = models.ForeignKey(Card, on_delete=models.CASCADE, related_name='reviews')
    result = models.CharField(max_length=20, choices=(('correct', 'Correct'), ('wrong', 'Wrong')))
    next_review = models.DateField()

    class Meta:
        db_table = 'reviews'

    def __str__(self):
        return f"{self.card.front} - {self.result}"

# --- HELP REQUEST MODEL ---
class HelpRequest(models.Model):
    user_email = models.EmailField()
    message = models.TextField(max_length=2000)
    status = models.CharField(
        max_length=20,
        choices=(
            ('pending', 'Pending'),
            ('answered', 'Answered'),
            ('resolved', 'Resolved'),
        ),
        default='pending',
    )
    reply = models.TextField(blank=True, null=True)
    reply_source = models.CharField(
        max_length=20,
        choices=(('ai', 'AI tutor'), ('tutor', 'Human tutor')),
        default='tutor',
    )
    replied_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'help_requests'

    def __str__(self):
        return f"{self.user_email} - {self.status}"