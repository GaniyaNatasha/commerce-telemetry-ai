from pathlib import Path
import pandas as pd
import pytest

from backend.app.sentiment import (
    ReviewPredictor,
    build_review_text,
    map_sentiment_label,
    train_and_evaluate_models,
)


def _sample_reviews_df(per_class: int = 5) -> pd.DataFrame:
    rows = []
    for i in range(per_class):
        rows.append(
            {
                "review_id": f"pos_{i}",
                "order_id": f"ord_pos_{i}",
                "review_score": 5,
                "review_comment_title": "muito bom",
                "review_comment_message": "produto excelente e chegou antes do prazo",
            }
        )
        rows.append(
            {
                "review_id": f"neg_{i}",
                "order_id": f"ord_neg_{i}",
                "review_score": 1,
                "review_comment_title": "nao recebi",
                "review_comment_message": "pedido atrasado e produto com defeito",
            }
        )
        rows.append(
            {
                "review_id": f"neu_{i}",
                "order_id": f"ord_neu_{i}",
                "review_score": 3,
                "review_comment_title": "razoavel",
                "review_comment_message": "produto ok mas demorou um pouco",
            }
        )
    return pd.DataFrame(rows)


def test_map_sentiment_label():
    assert map_sentiment_label(1) == "negative"
    assert map_sentiment_label(2) == "negative"
    assert map_sentiment_label(3) == "neutral"
    assert map_sentiment_label(4) == "positive"
    assert map_sentiment_label(5) == "positive"


def test_build_review_text_handles_missing_values():
    assert build_review_text(None, "  entrega   rapida  ") == "entrega rapida"
    assert build_review_text("otimo", None) == "otimo"
    assert build_review_text(None, float("nan")) == ""


def test_train_and_predict_roundtrip(tmp_path: Path):
    csv_file = tmp_path / "reviews.csv"
    _sample_reviews_df(per_class=15).to_csv(csv_file, index=False)

    artifacts_dir = tmp_path / "artifacts"
    metrics = train_and_evaluate_models(csv_file, artifacts_dir=artifacts_dir)
    assert metrics["rows_with_text"] == 45

    predictor = ReviewPredictor(artifacts_dir=artifacts_dir)
    pred = predictor.predict("excelente", "chegou rapido e bem embalado")
    assert pred["sentiment"] in {"positive", "neutral", "negative"}
    assert 1 <= pred["predicted_rating"] <= 5
    assert 0.0 <= pred["sentiment_confidence"] <= 1.0


def test_predictor_rejects_empty_text(tmp_path: Path):
    csv_file = tmp_path / "reviews.csv"
    _sample_reviews_df(per_class=5).to_csv(csv_file, index=False)

    artifacts_dir = tmp_path / "artifacts"
    train_and_evaluate_models(csv_file, artifacts_dir=artifacts_dir)
    predictor = ReviewPredictor(artifacts_dir=artifacts_dir)

    with pytest.raises(ValueError):
        predictor.predict("", "   ")