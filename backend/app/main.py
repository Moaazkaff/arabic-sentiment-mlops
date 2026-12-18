from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from .model import SentimentModel
from .schemas import PredictRequest, PredictResponse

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