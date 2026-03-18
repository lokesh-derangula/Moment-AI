from sentence_transformers import SentenceTransformer  # type: ignore
from youtube_transcript_api import YouTubeTranscriptApi  # type: ignore
from faster_whisper import WhisperModel  # type: ignore
import yt_dlp  # type: ignore
import os
import re

# faster-whisper is 4-6x faster than openai-whisper on CPU (CTranslate2 engine)
print("Loading Whisper model (faster-whisper tiny)...")
# int8 quantisation further speeds up CPU inference
whisper_model = WhisperModel("tiny", device="cpu", compute_type="int8")
print("Whisper ready.")

# Load the embedding model slightly early to avoid slow cold-starts
# all-MiniLM-L6-v2 is fast and produces 384-dimensional vectors
print("Loading semantic model...")
model = SentenceTransformer('all-MiniLM-L6-v2')
print("Model loaded.")

def extract_video_id(url: str) -> str:
    """Extracts the YouTube video ID from a URL."""
    pattern = r'(?:v=|\/)([0-9A-Za-z_-]{11}).*'
    match = re.search(pattern, url)
    if match:
        return match.group(1)
    raise ValueError("Could not extract YouTube video ID from URL")

def get_transcript_chunks(video_id: str, chunk_duration: int = 30):
    """
    Attempts to fetch transcript via API first for speed.
    If unavailable, falls back to downloading audio and using Whisper.
    """
    chunks = []
    
    try:
        print(f"Attempting fast API transcript for {video_id}...")
        transcript = YouTubeTranscriptApi.get_transcript(video_id, languages=['en', 'hi', 'es', 'fr', 'de'])
        
        if not transcript:
            raise Exception("Empty transcript returned")
            
        current_chunk_text = ""
        current_chunk_start = transcript[0]['start']
        
        for entry in transcript:
            text = entry['text'].replace('\n', ' ')
            start = entry['start']
            
            if (start - current_chunk_start) >= chunk_duration and current_chunk_text:
                chunks.append({
                    "text": current_chunk_text.strip(),
                    "start": current_chunk_start,
                    "end": start
                })
                current_chunk_text = text + " "
                current_chunk_start = start
            else:
                current_chunk_text += text + " "
                
        if current_chunk_text:
            chunks.append({
                "text": current_chunk_text.strip(),
                "start": current_chunk_start,
                "end": transcript[-1]['start'] + transcript[-1]['duration']
            })
            
        print("Fast API transcript succeeded!")
        return chunks
        
    except Exception as e:
        print(f"Fast API failed ({e}). Falling back to Whisper AI for transcription...")
        
        url = f"https://www.youtube.com/watch?v={video_id}"
        outtmpl = f"{video_id}.%(ext)s"

        print(f"Downloading audio for {video_id}...")
        ydl_opts = {
            # worstaudio = smallest file (speech needs no hi-fi quality)
            'format': 'worstaudio/worst',
            'outtmpl': outtmpl,
            'quiet': True,
        }
        # Determine the actual output filename before downloading
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            audio_path = ydl.prepare_filename(info)
            ydl.download([url])

        print(f"Transcribing {audio_path} with faster-whisper...")
        # faster-whisper returns a generator of segments; collect them all
        segments_gen, _ = whisper_model.transcribe(audio_path, beam_size=1)
        segments_list = list(segments_gen)  # materialise the generator

        if os.path.exists(audio_path):
            os.remove(audio_path)

        if not segments_list:
            return chunks

        current_chunk_text = ""
        current_chunk_start = segments_list[0].start

        # faster-whisper segments are objects with .start, .end, .text attributes
        for seg in segments_list:
            text = seg.text.strip()
            start = seg.start

            if (start - current_chunk_start) >= chunk_duration and current_chunk_text:
                chunks.append({
                    "text": current_chunk_text.strip(),
                    "start": current_chunk_start,
                    "end": start
                })
                current_chunk_text = text + " "
                current_chunk_start = start
            else:
                current_chunk_text += text + " "

        if current_chunk_text:
            chunks.append({
                "text": current_chunk_text.strip(),
                "start": current_chunk_start,
                "end": segments_list[-1].end
            })

        return chunks

def embed_text(text: str):
    """Generates a 384-dimensional vector for the given text."""
    embedding = model.encode(text, show_progress_bar=False)
    return embedding.tolist()

def embed_texts_batch(texts: list) -> list:
    """Generates 384-dimensional vectors for all texts in a single batched call.
    Much faster than calling embed_text() in a loop."""
    embeddings = model.encode(texts, batch_size=64, show_progress_bar=False)
    return embeddings.tolist()
