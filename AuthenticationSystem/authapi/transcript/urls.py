from django.urls import path
from .views import TranscriptionView, TranscriptionDetailView

urlpatterns = [
    # URL for listing all transcriptions and creating a new transcription.
    path('transcriptions/', TranscriptionView.as_view(), name='transcription-list'),

    # URL for retrieving or deleting a specific transcription by ID.
    path('transcriptions/<int:pk>/', TranscriptionDetailView.as_view(), name='transcription-detail'),
]
