"""
Multi-output XGBoost model for land-use suitability prediction.

This module provides a function to predict suitability scores for multiple
land-use types: [residential, commercial, industrial, green].

The model outputs a vector of scores for each parcel, where each score
represents the suitability (0-1) for that land-use type.
"""
import json
import logging
import pickle
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.multioutput import MultiOutputRegressor
from sklearn.pipeline import Pipeline
import xgboost as xgb

from .normalize import normalize_suitability_scores
from .preprocessing import (
    build_preprocessing_pipeline,
    load_preprocessing_pipeline,
    transform_features,
)

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")

# Land-use types we predict suitability for
SUITABILITY_TARGETS = ["residential", "commercial", "industrial", "green"]


def load_feature_schema(schema_path: Optional[Path] = None) -> Dict[str, str]:
    """
    Load the shared feature schema from backend/data/feature_schema.json.

    This ensures the model uses the same feature names as the backend.
    """
    if schema_path is None:
        # Default to backend root's feature_schema.json
        backend_root = Path(__file__).resolve().parent.parent.parent
        schema_path = backend_root / "data" / "feature_schema.json"

    if not schema_path.exists():
        logging.warning(
            f"Feature schema not found at {schema_path}. Using default schema."
        )
        return {
            "lon": "Longitude",
            "lat": "Latitude",
            "soil_sand_pct": "SandContent",
            "soil_clay_pct": "ClayContent",
            "aqi_mean": "AirQualityIndex",
            "impervious_mean": "ImperviousSurface",
        }

    with schema_path.open() as f:
        return json.load(f)


def build_multi_output_model(
    X: pd.DataFrame,
    preprocessor_path: Optional[Path] = None,
    random_state: int = 42,
    n_outputs: int = 4,
) -> Pipeline:
    """
    Build a multi-output XGBoost model pipeline using the C3 preprocessing module.

    Parameters
    ----------
    X : pd.DataFrame
        Training features. Column names should match the model schema
        (e.g., "Longitude", "Latitude", "SandContent", etc.)
    preprocessor_path : Optional[Path]
        Path to saved preprocessing pipeline. If provided, loads it instead of building new one.
    random_state : int
        Random seed for reproducibility
    n_outputs : int
        Number of output targets (default: 4 for [residential, commercial, industrial, green])

    Returns
    -------
    Pipeline
        sklearn Pipeline with preprocessing (from C3) and multi-output XGBRegressor
    """

    if preprocessor_path and preprocessor_path.exists():
        logging.info(f"Loading preprocessing pipeline from {preprocessor_path}")
        preprocessor = load_preprocessing_pipeline(preprocessor_path)
    else:
        logging.info("Building new preprocessing pipeline")
        preprocessor = build_preprocessing_pipeline(X)

    # Multi-output XGBoost regressor
    base_model = xgb.XGBRegressor(
        n_estimators=400,
        learning_rate=0.05,
        max_depth=5,
        subsample=0.9,
        colsample_bytree=0.8,
        reg_lambda=1.0,
        objective="reg:squarederror",
        random_state=random_state,
        n_jobs=4,
    )

    multi_output_model = MultiOutputRegressor(base_model)

    return Pipeline([("preprocess", preprocessor), ("model", multi_output_model)])


def predict_suitability(
    df: pd.DataFrame,
    model: Optional[Pipeline] = None,
    model_path: Optional[Path] = None,
    schema_path: Optional[Path] = None,
) -> List[List[float]]:
    """
    Predict suitability scores for multiple land-use types.

    Parameters
    ----------
    df : pd.DataFrame
        Input features DataFrame. Should have columns matching the feature schema
        (either frontend keys like "lon", "lat" or model keys like "Longitude", "Latitude").
        Must include "parcel_id" column.
    model : Optional[Pipeline]
        Pre-trained model pipeline. If None, will try to load from model_path.
    model_path : Optional[Path]
        Path to saved model pickle file. Used if model is None.
    schema_path : Optional[Path]
        Path to feature_schema.json. Used to rename columns if needed.

    Returns
    -------
    List[List[float]]
        List of score vectors, one per row in df.
        Each vector is [residential_score, commercial_score, industrial_score, green_score]
        where scores are in range [0, 1].

    Example
    -------
    >>> df = pd.DataFrame({
    ...     "parcel_id": ["p1", "p2"],
    ...     "lon": [73.05, 73.10],
    ...     "lat": [31.42, 31.45],
    ...     "soil_sand_pct": [50, 60],
    ...     "soil_clay_pct": [20, 15],
    ...     "aqi_mean": [80, 90],
    ...     "impervious_mean": [0.5, 0.6]
    ... })
    >>> scores = predict_suitability(df)
    >>> # Returns: [[0.5, 0.2, 0.1, 0.2], [0.4, 0.3, 0.2, 0.1]]
    """
    if df.empty:
        return []

    # Load feature schema to map frontend keys to model keys
    schema = load_feature_schema(schema_path)
    schema_reverse = {v: k for k, v in schema.items()}  # model_key -> frontend_key

    # Check if we need to rename columns (if df has frontend keys, rename to model keys)
    df_renamed = df.copy()
    needs_rename = any(col in schema for col in df.columns if col != "parcel_id")

    if needs_rename:
        # Rename frontend keys to model keys
        rename_map = {k: v for k, v in schema.items() if k in df.columns}
        df_renamed = df_renamed.rename(columns=rename_map)

    # Extract parcel_ids before dropping
    parcel_ids = df_renamed["parcel_id"].tolist() if "parcel_id" in df_renamed.columns else None

    # Prepare features (drop parcel_id if present)
    feature_cols = [col for col in df_renamed.columns if col != "parcel_id"]
    X = df_renamed[feature_cols]

    # Load or use provided model
    if model is None:
        if model_path and model_path.exists():
            logging.info(f"Loading model from {model_path}")
            with model_path.open("rb") as f:
                model = pickle.load(f)
        else:
            raise FileNotFoundError(
                f"No model provided and model_path not found: {model_path}. "
                "Model is required for predictions."
            )

    # Predict
    if model is None:
        raise ValueError("Model is required but not provided or loaded.")
    
    try:
        predictions = model.predict(X)
        # Ensure predictions are in [0, 1] range (clip if needed)
        predictions = np.clip(predictions, 0.0, 1.0)
        # C4: Normalize each row to sum to 1 (makes scores interpretable as probabilities)
        predictions = normalize_suitability_scores(predictions, axis=1)

        return predictions.tolist()
    except Exception as e:
        logging.error(f"Prediction failed: {e}")
        raise RuntimeError(f"Prediction failed: {e}") from e


def format_predictions_for_backend(
    parcel_ids: List[str], scores: List[List[float]]
) -> List[Dict[str, Any]]:
    """
    Format multi-output predictions into backend-compatible format.

    Parameters
    ----------
    parcel_ids : List[str]
        List of parcel IDs corresponding to each prediction
    scores : List[List[float]]
        List of score vectors from predict_suitability

    Returns
    -------
    List[Dict[str, Any]]
        List of prediction dicts with parcel_id and individual scores:
        [
            {"parcel_id": "p1", "residential": 0.5, "commercial": 0.2, "industrial": 0.1, "green": 0.2},
            ...
        ]
    """
    if len(parcel_ids) != len(scores):
        raise ValueError(
            f"parcel_ids length ({len(parcel_ids)}) must match scores length ({len(scores)})"
        )

    predictions = []
    for pid, score_vec in zip(parcel_ids, scores):
        if len(score_vec) != len(SUITABILITY_TARGETS):
            raise ValueError(
                f"Score vector length ({len(score_vec)}) must match targets ({len(SUITABILITY_TARGETS)})"
            )

        pred_dict = {"parcel_id": pid}
        for target, score in zip(SUITABILITY_TARGETS, score_vec):
            pred_dict[target] = float(score)

        predictions.append(pred_dict)

    return predictions

