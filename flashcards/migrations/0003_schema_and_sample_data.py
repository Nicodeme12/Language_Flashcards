from django.db import migrations, models
from datetime import timedelta
from django.utils import timezone


def seed(apps, schema_editor):
    Deck = apps.get_model('flashcards', 'Deck')
    Card = apps.get_model('flashcards', 'Card')
    Review = apps.get_model('flashcards', 'Review')

    french, _ = Deck.objects.get_or_create(name='French Basics')
    spanish, _ = Deck.objects.get_or_create(name='Spanish Travel')
    science, _ = Deck.objects.get_or_create(name='Science Terms')

    french_cards = [
        ('Bonjour', 'Hello'),
        ('Merci beaucoup', 'Thank you very much'),
        ('Comment allez-vous ?', 'How are you?'),
        ('À bientôt', 'See you soon'),
        ('S’il vous plaît', 'Please'),
    ]
    spanish_cards = [
        ('Hola', 'Hello'),
        ('¿Dónde está?', 'Where is it?'),
        ('Una mesa para dos', 'A table for two'),
    ]
    science_cards = [
        ('Photosynthesis', 'Using light to make chemical energy'),
        ('Gravity', 'A force attracting masses'),
    ]

    all_cards = []
    for deck, pairs in ((french, french_cards), (spanish, spanish_cards), (science, science_cards)):
        for front, back in pairs:
            card, created = Card.objects.get_or_create(deck=deck, front=front, defaults={'back': back})
            if not created:
                card.back = back
                card.save(update_fields=['back'])
            all_cards.append(card)

    today = timezone.now().date()
    for card in all_cards[:4]:
        if not Review.objects.filter(card=card).exists():
            Review.objects.create(card=card, result='wrong', next_review=today)
    for card in all_cards[4:7]:
        if not Review.objects.filter(card=card).exists():
            Review.objects.create(card=card, result='correct', next_review=today + timedelta(days=3))


def unseed(apps, schema_editor):
    Deck = apps.get_model('flashcards', 'Deck')
    Deck.objects.filter(name__in=['French Basics', 'Spanish Travel', 'Science Terms']).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('flashcards', '0002_alter_card_table_alter_deck_table_alter_review_table'),
    ]
    operations = [
        migrations.AlterField(
            model_name='deck',
            name='name',
            field=models.CharField(max_length=100, unique=True),
        ),
        migrations.AlterField(
            model_name='card',
            name='front',
            field=models.TextField(),
        ),
        migrations.AlterField(
            model_name='card',
            name='back',
            field=models.TextField(),
        ),
        migrations.AlterField(
            model_name='review',
            name='result',
            field=models.CharField(choices=[('correct', 'Correct'), ('wrong', 'Wrong')], max_length=20),
        ),
        migrations.RunPython(seed, unseed),
    ]
