import os
import whisper
import logging
import tempfile
import ffmpeg
from django.core.files.storage import FileSystemStorage
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework import status
from .models import Transcription
from .serializers import TranscriptionSerializer
from django.conf import settings
from django.core.exceptions import (
    PermissionDenied,
    ValidationError as DjangoValidationError,
)
from rest_framework.exceptions import ValidationError as DRFValidationError

# Load Whisper Model
model = whisper.load_model("small.en")

# Set up logging
logger = logging.getLogger(__name__)

def extract_audio_from_video(video_path):
    """Extracts audio from a video file and converts it to WAV format."""
    try:
        with tempfile.NamedTemporaryFile(
            suffix=".wav", delete=False
        ) as temp_audio:
            temp_audio_path = temp_audio.name
            ffmpeg.input(video_path).output(
                temp_audio_path, format="wav", ar="16000", ac=1
            ).overwrite_output().run(capture_stdout=True, capture_stderr=True)
        return temp_audio_path
    except ffmpeg.Error as e:
        logger.error(f"Error extracting audio: {e.stderr.decode()}")
        raise RuntimeError("Audio extraction failed") from e
    except Exception as e:
        logger.error(f"An unexpected error occurred during audio extraction: {e}")
        raise

def generate_transcript(audio_path):
    """Transcribes audio using Whisper ASR model."""
    try:
        result = model.transcribe(audio_path)
        transcript = result["text"]
        logger.info(f"Transcription completed: {transcript}")
        return transcript.strip()
    except Exception as e:
        logger.error(f"Error during transcription: {e}")
        raise RuntimeError("Transcription failed") from e

class TranscriptionView(APIView):
    parser_classes = (MultiPartParser, FormParser)

    def post(self, request, *args, **kwargs):
        if "video" not in request.FILES:
            return Response(
                {"error": "No video file provided"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        video = request.FILES["video"]
        fs = FileSystemStorage()

        try:
            # Check for valid file extension
            if not video.name.endswith((".mp4", ".avi", ".mov", ".mkv")):
                raise DRFValidationError("Invalid video file format.")

            # Save uploaded video with original file name
            video_path = fs.save(video.name, video)
            video_full_path = fs.path(video_path)

            # Extract audio from video
            audio_path = extract_audio_from_video(video_full_path)

            # Generate transcript using Whisper
            transcript = generate_transcript(audio_path)

            # Save transcription to database
            transcription_obj = Transcription.objects.create(
                video_file=video, transcript=transcript
            )
            serializer = TranscriptionSerializer(transcription_obj)

            # Clean up temporary files
            os.remove(audio_path)
            # Consider not deleting the video if you want to keep it
            # os.remove(video_full_path)

            return Response(serializer.data, status=status.HTTP_201_CREATED)

        except (
            PermissionDenied,
            DjangoValidationError,
            DRFValidationError,
            RuntimeError,
        ) as e:
            logger.error(f"An error occurred: {e}")
            error_message = {"error": str(e)}
            return Response(error_message, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"An unexpected error occurred: {e}")
            error_message = {"error": "An unexpected error occurred on the server."}
            return Response(
                error_message, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def get(self, request, *args, **kwargs):
        """Retrieve all transcriptions."""
        transcriptions = Transcription.objects.all().order_by("-created_at")
        serializer = TranscriptionSerializer(transcriptions, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

class TranscriptionDetailView(APIView):
    """Retrieve or delete a specific transcription by ID."""

    def get(self, request, pk, *args, **kwargs):
        try:
            transcription = Transcription.objects.get(pk=pk)
            serializer = TranscriptionSerializer(transcription)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Transcription.DoesNotExist:
            return Response(
                {"error": "Transcription not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

    def delete(self, request, pk, *args, **kwargs):
        try:
            transcription = Transcription.objects.get(pk=pk)
            # Consider not deleting the associated file if you want to keep it
            # video_path = transcription.video_file.path
            # if os.path.exists(video_path):
            #     os.remove(video_path)
            transcription.delete()
            return Response(
                {"message": "Transcription deleted successfully"},
                status=status.HTTP_204_NO_CONTENT,
            )
        except Transcription.DoesNotExist:
            return Response(
                {"error": "Transcription not found"},
                status=status.HTTP_404_NOT_FOUND,
            )