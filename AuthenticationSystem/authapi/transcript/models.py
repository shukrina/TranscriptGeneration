from django.db import models

class Transcription(models.Model):
    video_file = models.FileField(upload_to="videos/")
    transcript = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Transcription {self.id} - {self.created_at.strftime('%Y-%m-%d %H:%M')}"
