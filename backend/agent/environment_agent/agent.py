"""
C5 - SuitabilityAgent: Simple class wrapper for model inference API.

This class provides a clean interface for predicting land-use suitability
scores, wrapping all functionality from Tasks C1-C4:
- C1: Multi-output XGBoost model
- C3: Preprocessing pipeline
- C4: Score normalization

Usage:
    agent = SuitabilityAgent(model_path="models/suitability_model.pkl")
    results_df = agent.predict(features_df)
"""
import logging
import pickle
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline

from .normalize import normalize_suitability_scores
from .predictor import (
    SUITABILITY_TARGETS,
    load_feature_schema,
)

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")


class SuitabilityAgent:
    """
    C5 - Inference API for land-use suitability prediction.

    This class wraps the multi-output model, preprocessing pipeline,
    and normalization into a simple interface for backend use.

    Attributes
    ----------
    model : Pipeline
        Trained model pipeline (preprocessing + XGBoost)
    schema : Dict[str, str]
        Feature schema mapping (frontend keys -> model keys)
    """

    def __init__(
        self,
        model_path: Optional[Path] = None,
        preprocessor_path: Optional[Path] = None,
        schema_path: Optional[Path] = None,
    ):
        """
        Initialize the SuitabilityAgent.

        Parameters
        ----------
        model_path : Optional[Path]
            Path to saved model pickle file. Required for predictions.
        preprocessor_path : Optional[Path]
            Path to saved preprocessing pipeline. If None, model pipeline should include it.
        schema_path : Optional[Path]
            Path to feature_schema.json. If None, uses default location.

        Raises
        ------
        FileNotFoundError
            If model_path is provided but file does not exist.
        RuntimeError
            If model fails to load.
        """
        self.model: Optional[Pipeline] = None
        self.schema: Dict[str, str] = {}

        # Load feature schema
        self.schema = load_feature_schema(schema_path)

        # Load model - required, no fallback
        if model_path is None:
            raise ValueError("model_path is required. Cannot initialize agent without a model.")
        
        if not model_path.exists():
            raise FileNotFoundError(f"Model not found at {model_path}")
        
        try:
            logging.info(f"Loading model from {model_path}")
            with model_path.open("rb") as f:
                self.model = pickle.load(f)
            logging.info("Model loaded successfully")
        except Exception as e:
            logging.error(f"Failed to load model from {model_path}: {e}")
            raise RuntimeError(f"Failed to load model: {e}") from e

    def predict(self, features_df: pd.DataFrame) -> pd.DataFrame:
        """
        Predict suitability scores for given features.

        Parameters
        ----------
        features_df : pd.DataFrame
            Input features DataFrame. Should have columns matching the feature schema.
            Can use either frontend keys (lon, lat, soil_sand_pct, ...) or
            model keys (Longitude, Latitude, SandContent, ...).
            Must include "parcel_id" column.

        Returns
        -------
        pd.DataFrame
            DataFrame with columns:
            - parcel_id: Parcel identifier
            - residential: Suitability score for residential (0-1)
            - commercial: Suitability score for commercial (0-1)
            - industrial: Suitability score for industrial (0-1)
            - green: Suitability score for green space (0-1)
            All scores are normalized so each row sums to 1.0.

        Examples
        --------
        >>> agent = SuitabilityAgent(model_path="models/model.pkl")
        >>> features = pd.DataFrame({
        ...     "parcel_id": ["p1", "p2"],
        ...     "lon": [73.05, 73.10],
        ...     "lat": [31.42, 31.45],
        ...     "soil_sand_pct": [50, 60],
        ...     "soil_clay_pct": [20, 15],
        ...     "aqi_mean": [80, 90],
        ...     "impervious_mean": [0.5, 0.6]
        ... })
        >>> results = agent.predict(features)
        >>> # Returns DataFrame with parcel_id and 4 suitability scores
        """
        if features_df.empty:
            return pd.DataFrame(
                columns=["parcel_id"] + SUITABILITY_TARGETS
            )

        # Extract parcel_ids
        if "parcel_id" not in features_df.columns:
            raise ValueError("features_df must contain 'parcel_id' column")

        parcel_ids = features_df["parcel_id"].tolist()

        # Check what columns the model's preprocessor expects
        # The model was trained with frontend keys (lon, lat, etc.), not model keys
        # So we should NOT rename - use features as-is
        df_renamed = features_df.copy()
        
        # Get the expected feature names from the model's preprocessor
        if hasattr(self.model, 'named_steps') and 'preprocess' in self.model.named_steps:
            preprocessor = self.model.named_steps['preprocess']
            if hasattr(preprocessor, 'feature_names_in_'):
                expected_cols = set(preprocessor.feature_names_in_)
                actual_cols = set([col for col in df_renamed.columns if col != "parcel_id"])
                
                # Only rename if model expects model keys but we have frontend keys
                if expected_cols == set(self.schema.values()) and actual_cols == set(self.schema.keys()):
                    # Model expects model keys (Longitude, Latitude, etc.), rename needed
                    rename_map = {
                        k: v for k, v in self.schema.items() if k in df_renamed.columns
                    }
                    df_renamed = df_renamed.rename(columns=rename_map)
                    logging.info(f"Renamed frontend keys to model keys: {rename_map}")
                elif expected_cols != actual_cols:
                    # Log a warning if there's a mismatch (but don't rename if model expects frontend keys)
                    missing = expected_cols - actual_cols
                    extra = actual_cols - expected_cols
                    if missing or extra:
                        logging.warning(
                            f"Column mismatch - Model expects: {expected_cols}, "
                            f"Got: {actual_cols}, Missing: {missing}, Extra: {extra}"
                        )
                    # If columns match, no rename needed (model was trained with frontend keys)

        # Prepare features (drop parcel_id)
        feature_cols = [col for col in df_renamed.columns if col != "parcel_id"]
        X = df_renamed[feature_cols]

        # Predict - model must be loaded (enforced in __init__)
        if self.model is None:
            raise RuntimeError("Model not loaded. Cannot make predictions.")
        
        try:
            predictions = self.model.predict(X)
            # Clip to [0, 1] range
            predictions = np.clip(predictions, 0.0, 1.0)
        except Exception as e:
            logging.error(f"Model prediction failed: {e}")
            raise RuntimeError(f"Prediction failed: {e}") from e

        # C4: Normalize scores so each row sums to 1
        predictions = normalize_suitability_scores(predictions, axis=1)

        # Build result DataFrame
        results_df = pd.DataFrame(
            {
                "parcel_id": parcel_ids,
                **{
                    target: predictions[:, i]
                    for i, target in enumerate(SUITABILITY_TARGETS)
                },
            }
        )

        return results_df

    def is_ready(self) -> bool:
        """
        Check if the agent has a loaded model.

        Returns
        -------
        bool
            True if model is loaded and ready for predictions
        """
        return self.model is not None

