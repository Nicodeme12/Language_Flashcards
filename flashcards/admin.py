from django.contrib import admin
from django.utils import timezone

from .models import HelpRequest


@admin.register(HelpRequest)
class HelpRequestAdmin(admin.ModelAdmin):
    list_display = ('id', 'user_email', 'status', 'created_at', 'replied_at')
    list_filter = ('status', 'created_at')
    search_fields = ('user_email', 'message', 'reply')
    ordering = ('-created_at',)
    fields = (
        'user_email',
        'message',
        'reply',
        'status',
        'reply_source',
        'created_at',
        'replied_at',
    )
    readonly_fields = (
        'user_email',
        'message',
        'status',
        'reply_source',
        'created_at',
        'replied_at',
    )

    def save_model(self, request, obj, form, change):
        previous_reply = None
        if change:
            previous_reply = HelpRequest.objects.get(pk=obj.pk).reply

        obj.reply = (obj.reply or '').strip() or None
        if obj.reply != previous_reply:
            if obj.reply:
                obj.status = 'resolved'
                obj.reply_source = 'tutor'
                obj.replied_at = timezone.now()
            else:
                obj.status = 'pending'
                obj.replied_at = None

        super().save_model(request, obj, form, change)
