import logging
import secrets

import cv2
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from pydantic import TypeAdapter, ValidationError

from . import face_check, gemini
from .config import Settings, get_settings
from .schemas import Analysis, FaceCheck, Service

log = logging.getLogger("hair-ai")
app = FastAPI(title="Hairstyle Recommendation AI")


def require_key(x_api_key: str = Header(""), s: Settings = Depends(get_settings)):
    # Fails closed: no configured key means no access
    if not s.service_api_key or not secrets.compare_digest(
            x_api_key.encode(), s.service_api_key.encode()):
        raise HTTPException(401, "Invalid API key")


def load(photo: UploadFile, s: Settings):
    """Read, size-check, decode and re-encode. Photos are never written to disk by us."""
    limit = s.max_upload_mb * 1024 * 1024
    data = photo.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, "Photo is too large")
    image = face_check.decode(data)
    if image is None:
        raise HTTPException(400, "File is not a valid image")
    scale = 1280 / max(image.shape[:2])
    if scale < 1:
        image = cv2.resize(image, None, fx=scale, fy=scale)
    jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tobytes()
    return image, jpeg


def checked(image, s: Settings) -> FaceCheck:
    result = face_check.check(image, s)
    if not result.ok:
        raise HTTPException(422, result.reason)
    return result


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/validate-face", response_model=FaceCheck, dependencies=[Depends(require_key)])
def validate_face(photo: UploadFile = File(...), s: Settings = Depends(get_settings)):
    image, _ = load(photo, s)
    return face_check.check(image, s)


@app.post("/analyze", response_model=Analysis, dependencies=[Depends(require_key)])
def analyze(photo: UploadFile = File(...), services: str = Form("[]"),
            preference: str = Form(""), s: Settings = Depends(get_settings)):
    try:
        service_list = TypeAdapter(list[Service]).validate_json(services)
    except ValidationError:
        raise HTTPException(400, 'services must be JSON like [{"id":"1","name":"Cut"}]')
    image, jpeg = load(photo, s)
    face = checked(image, s)
    try:
        return gemini.analyze(jpeg, service_list, preference, face.hints, s)
    except Exception as error:
        log.error("analysis failed: %s", type(error).__name__)
        raise HTTPException(502, "AI service unavailable. No credit should be used.")


@app.post("/try-on", dependencies=[Depends(require_key)])
def try_on(photo: UploadFile = File(...), style: str = Form(...),
           s: Settings = Depends(get_settings)):
    image, jpeg = load(photo, s)
    checked(image, s)
    try:
        mime_type, data = gemini.try_on(jpeg, style, s)
    except Exception as error:
        log.error("try-on failed: %s", type(error).__name__)
        raise HTTPException(502, "AI service unavailable. No credit should be used.")
    return {"mimeType": mime_type, "imageBase64": data}
