from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):

    dependencies = [
        ('flashcards', '0004_helprequest'), # <-- ⚠️ CHANGE THIS TO YOUR ACTUAL 0004 FILE NAME
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        # 1. Add Language fields to Deck
        migrations.AddField(
            model_name='deck',
            name='source_language',
            field=models.CharField(default='en', max_length=10),
        ),
        migrations.AddField(
            model_name='deck',
            name='target_language',
            field=models.CharField(default='rw', max_length=10),
        ),
        
        # 2. Add User field to Deck (Null=True prevents crashing existing decks)
        migrations.AddField(
            model_name='deck',
            name='user',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL),
        ),
        
        # 3. Alter Card 'back' field to allow blank text for the API translation
        migrations.AlterField(
            model_name='card',
            name='back',
            field=models.TextField(blank=True, null=True),
        ),
        
        # NOTE: The 'reply' field for HelpRequest has been intentionally removed 
        # from this file because your Supabase database already has that column.
    ]