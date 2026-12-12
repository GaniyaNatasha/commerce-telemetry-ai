from pathlib import Path
import re
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline

DEFAULT_ARTIFACTS_DIR = Path("backend/artifacts")
SENTIMENT_MODEL_FILE = "review_sentiment_pipeline.joblib"
RATING_MODEL_FILE = "review_rating_pipeline.joblib"


def map_sentiment_label(review_score: int) -> str:
    if review_score <= 2:
        return "negative"
    if review_score == 3:
        return "neutral"
    return "positive"


def build_review_text(title: Any, message: Any) -> str:
    t = "" if title is None or (isinstance(title, float) and np.isnan(title)) else str(title)
    m = "" if message is None or (isinstance(message, float) and np.isnan(message)) else str(message)
    combined = f"{t.strip()} {m.strip()}".strip()
    return re.sub(r"\s+", " ", combined)


def _build_text_pipeline(max_iter: int = 1000) -> Pipeline:
    features = FeatureUnion(
        [
            (
                "word_tfidf",
                TfidfVectorizer(
                    lowercase=True,
                    ngram_range=(1, 2),
                    max_features=25000,
                    min_df=2,
                    sublinear_tf=True,
                ),
            ),
            (
                "char_tfidf",
                TfidfVectorizer(
                    lowercase=True,
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                    max_features=25000,
                    min_df=3,
                    sublinear_tf=True,
                ),
            ),
        ]
    )
    classifier = LogisticRegression(
        max_iter=max_iter,
        class_weight="balanced",
        random_state=42,
    )
    return Pipeline([("features", features), ("clf", classifier)])


def train_and_evaluate_models(
    csv_path: str | Path,
    artifacts_dir: str | Path = DEFAULT_ARTIFACTS_DIR,
) -> dict[str, Any]:
    out_dir = Path(artifacts_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(csv_path)
    df["review_score"] = pd.to_numeric(df["review_score"], errors="coerce")
    df = df.dropna(subset=["review_score"]).copy()
    df["review_score"] = df["review_score"].astype(int)
    df["review_text"] = [
        build_review_text(t, m)
        for t, m in zip(
            df.get("review_comment_title", [""] * len(df)),
            df.get("review_comment_message", [""] * len(df)),
        )
    ]

    # Filter to rows that actually contain review text so models learn from text signals
    text_df = df[df["review_text"].str.len() > 0].copy()
    text_df["sentiment"] = text_df["review_score"].map(map_sentiment_label)

    X = text_df["review_text"]
    y_sent = text_df["sentiment"]
    y_rating = text_df["review_score"]

    X_train, X_test, y_sent_train, y_sent_test, y_rating_train, y_rating_test = (
        train_test_split(
            X,
            y_sent,
            y_rating,
            test_size=0.2,
            random_state=42,
            stratify=y_rating,
        )
    )

    sentiment_pipe = _build_text_pipeline(max_iter=1000)
    sentiment_pipe.fit(X_train, y_sent_train)
    sent_preds = sentiment_pipe.predict(X_test)
    sent_macro_f1 = float(f1_score(y_sent_test, sent_preds, average="macro"))
    sent_weighted_f1 = float(f1_score(y_sent_test, sent_preds, average="weighted"))

    rating_pipe = _build_text_pipeline(max_iter=1000)
    rating_pipe.fit(X_train, y_rating_train)
    rating_preds = rating_pipe.predict(X_test)
    rating_macro_f1 = float(f1_score(y_rating_test, rating_preds, average="macro"))
    rating_weighted_f1 = float(f1_score(y_rating_test, rating_preds, average="weighted"))

    joblib.dump(sentiment_pipe, out_dir / SENTIMENT_MODEL_FILE)
    joblib.dump(rating_pipe, out_dir / RATING_MODEL_FILE)

    return {
        "total_rows_in_csv": int(len(df)),
        "rows_with_text": int(len(text_df)),
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "sentiment_macro_f1": round(sent_macro_f1, 4),
        "sentiment_weighted_f1": round(sent_weighted_f1, 4),
        "sentiment_report": classification_report(y_sent_test, sent_preds, zero_division=0),
        "rating_macro_f1": round(rating_macro_f1, 4),
        "rating_weighted_f1": round(rating_weighted_f1, 4),
        "rating_report": classification_report(y_rating_test, rating_preds, zero_division=0),
        "artifacts_dir": str(out_dir),
    }


class ReviewPredictor:
    def __init__(self, artifacts_dir: str | Path = DEFAULT_ARTIFACTS_DIR) -> None:
        base = Path(artifacts_dir)
        self.sentiment_model: Pipeline = joblib.load(base / SENTIMENT_MODEL_FILE)
        self.rating_model: Pipeline = joblib.load(base / RATING_MODEL_FILE)

    def predict(self, title: str | None, message: str | None) -> dict[str, Any]:
        text = build_review_text(title, message)
        if not text:
            raise ValueError("Review title or message must be non-empty for text prediction.")

        sent_label = str(self.sentiment_model.predict([text])[0])
        sent_probs = self.sentiment_model.predict_proba([text])[0]
        sent_classes = [str(c) for c in self.sentiment_model.classes_]
        sent_confidence = float(np.max(sent_probs))

        pred_rating = int(self.rating_model.predict([text])[0])
        rating_probs = self.rating_model.predict_proba([text])[0]
        rating_classes = [int(c) for c in self.rating_model.classes_]
        rating_confidence = float(np.max(rating_probs))

        return {
            "text_used": text,
            "sentiment": sent_label,
            "sentiment_confidence": round(sent_confidence, 4),
            "sentiment_probabilities": {
                k: round(float(v), 4) for k, v in zip(sent_classes, sent_probs)
            },
            "predicted_rating": pred_rating,
            "rating_confidence": round(rating_confidence, 4),
            "rating_probabilities": {
                str(k): round(float(v), 4) for k, v in zip(rating_classes, rating_probs)
            },
        }