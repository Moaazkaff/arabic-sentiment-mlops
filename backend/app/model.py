import json
import os
from pathlib import Path

import torch
from arabert.preprocess import ArabertPreprocessor
from transformers import AutoModelForSequenceClassification, AutoTokenizer

DEFAULT_DIR = (
    Path(__file__).resolve().parents[2]
    / "notebooks" / "saved_models" / "arabic_sentiment_final"
)
MODEL_DIR = Path(os.getenv("MODEL_DIR", DEFAULT_DIR))


class SentimentModel:
    def __init__(self, model_dir: Path = MODEL_DIR):
        with open(model_dir / "inference_config.json", encoding="utf-8") as f:
            self.cfg = json.load(f)

        self.tokenizer = AutoTokenizer.from_pretrained(str(model_dir))
        self.model = (
            AutoModelForSequenceClassification.from_pretrained(str(model_dir))
            .to("cpu")
            .eval()
        )
        self.prep = ArabertPreprocessor(model_name=self.cfg["base_model"])

    def predict(self, text: str) -> dict:
        cleaned = self.prep.preprocess(text)
        enc = self.tokenizer(
            cleaned, truncation=True, max_length=self.cfg["max_len"], return_tensors="pt"
        )
        with torch.no_grad():
            probs = torch.softmax(self.model(**enc).logits, dim=1)[0]

        id2label = self.model.config.id2label
        idx = int(probs.argmax())
        return {
            "label": id2label[idx],
            "confidence": round(float(probs[idx]), 4),
            "probabilities": {id2label[i]: round(float(p), 4) for i, p in enumerate(probs)},
        }