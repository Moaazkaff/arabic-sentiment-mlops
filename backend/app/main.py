import os                                              
from contextlib import asynccontextmanager
from pathlib import Path                               

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles            

from .model import SentimentModel
from .schemas import PredictRequest, PredictResponse

FRONTEND_DIR = Path(                                   
    os.getenv("FRONTEND_DIR", Path(__file__).resolve().parents[2] / "frontend")
)

state = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    state["model"] = SentimentModel()
    yield
    state.clear()


app = FastAPI(
    title="Arabic Hotel Review Sentiment API", version="0.1.0", lifespan=lifespan
)


@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": "model" in state}


@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest):
    if not req.text.strip():
        raise HTTPException(status_code=422, detail="Text must not be blank.")
    return state["model"].predict(req.text)


app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")   