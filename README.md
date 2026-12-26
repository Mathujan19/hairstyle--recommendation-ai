# hairstyle--recommendation-ai

FastAPI service for Salon WOW: checks a selfie (face detection, not recognition),
asks Gemini for hairstyle suggestions, and can preview one style.

Flutter -> NestJS (login, credits) -> this service -> Gemini

## Run locally (Python 3.12)
    python -m venv .venv
    source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements-dev.txt
    mkdir models
    curl -L -o models/face_landmarker.task https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task
    cp .env.example .env             # fill in both keys
    uvicorn app.main:app --reload    # open http://localhost:8000/docs
    python -m pytest

## API (send header X-API-Key)
| Route | Input (multipart) |
|---|---|
| GET /health | none, no key |
| POST /validate-face | photo |
| POST /analyze | photo, services (JSON), preference |
| POST /try-on | photo, style |

## Rules
- NestJS takes a credit only after a 200 response.
- The app must get consent and confirm the user is 18+.
- Use the Gemini paid tier before real customers upload photos.
- Never commit .env.
