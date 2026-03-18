<div align="center">
  <h1>🎬 MomentAI: Semantic Video Moment Search</h1>
  <p><i>An intelligent Retrieval-Augmented Generation (RAG) application that finds exact concepts within hours of YouTube video using the <b>Endee Vector Database</b>.</i></p>
</div>

<hr>

## 🎯 Project Overview

Have you ever remembered a specific concept from a 2-hour podcast or lecture, but couldn't find the exact timestamp? **MomentAI** solves this. 

Instead of relying on Ctrl+F exact keyword matching, MomentAI allows users to paste any YouTube URL and search for **ideas, concepts, and semantics**. The application transcribes the audio, generates high-dimensional embeddings for every chunk of dialogue, and uses the **Endee Vector Database** to instantly calculate the mathematical similarity between your query and the video's contents.

Clicking a search result opens an embedded player directly at the magical timestamp.

---

## 🏗️ System Design

MomentAI is built with a clean, decoupled architecture optimized for rapid vector retrieval and smooth user experience.

```mermaid
graph TD
    A[Client UI / Browser] -->|1. YouTube URL| B(FastAPI Backend)
    B -->|2. Fetch Audio/Transcript| C{YouTube DL / Fast API}
    C -->|3. Audio File| D[Faster-Whisper AI]
    D -->|4. Text Chunks| E[SentenceTransformers<br>all-MiniLM-L6-v2]
    E -->|5. 384D Vectors| F[(Endee Vector Database)]
    
    A -->|6. Semantic Query| B
    B -->|7. Embed Query| E
    E -->|8. Vector| F
    F -->|9. Top-K Matches| B
    B -->|10. Jump to Timestamp| A
    
    style F fill:#2A1B82,stroke:#a78bfa,stroke-width:3px,color:#fff
```

### Tech Stack:
- **Frontend:** Vanilla JS, HTML, CSS (Deep Cosmos UI Theme)
- **Backend:** Python, FastAPI, Uvicorn
- **AI Models:** `faster-whisper` (transcription), `sentence-transformers` (embeddings)
- **Database:** **Endee Vector Database**

---

## 🧠 Use of Endee Vector Database

To achieve true semantic search (searching by meaning rather than exact string matches), the application relies fundamentally on vector mathematics. **Endee was selected as the core engine powering this RAG workflow.**

1. **Storage:** As `faster-whisper` processes the video audio, the text runs through our embedding model to generate dense `384-dimensional` vector representations. These vectors, along with essential payload metadata (video ID, start time, end time, and text chunk), are bulk-inserted into Endee.
2. **Retrieval:** When a user searches for *"philosophical debate about war"*, the query is embedded into a vector in real-time. Endee performs a blazing-fast Inner Product / Cosine Similarity calculation across the video's index to return the most semantically relevant chunks in milliseconds.

By leveraging Endee, the application avoids the overhead of massive, heavyweight databases while maintaining instantaneous, production-grade similarity search.

---

## 🚀 Setup Instructions

### Prerequisites
- Python 3.9+
- A working installation of the **Endee Vector Database** (Forked and running locally).

### 1. Mandatory Repository Steps 
As per the assignment requirements, ensure you have:
1. Starred the official [Endee GitHub repository](https://github.com/endee-io/endee).
2. Forked the repository to your personal account.
3. Cloned your fork locally to run the database.

### 2. Backend Setup

Navigate to the `backend` directory of this project:

```bash
cd backend

# Create a virtual environment
python -m venv venv

# Activate the virtual environment
# On Windows:
.\venv\Scripts\activate
# On Mac/Linux:
source venv/bin/activate

# Install the required AI and API dependencies
pip install -r requirements.txt
```

### 3. Run the Application

Start the **FastAPI** backend server (ensure the Endee database is actively running on your machine alongside this):

```bash
uvicorn app.main:app --reload
```

Finally, open the `frontend/index.html` file in your favorite web browser (or serve it via Live Server extensions) to access the UI!

---

## 🔮 Future Scope
- **Multi-Video Indexing**: Allow users to query across an entire YouTube playlist or channel portfolio simultaneously using Endee's scalable collections.
- **LLM Synthesis**: Instead of just navigating to the timestamp, pass the top-K Endee results to a local LLM (like Llama 3) to generate a synthesized conversational answer before showing the video clips. 

<br>
<p align="center"><i>Developed for the Endee.io Assessment</i></p>
