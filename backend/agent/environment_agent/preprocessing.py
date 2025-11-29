"""
C3 - Preprocessing pipeline + ColumnTransformer cleanup for multi-target regression.

This module provides a reusable preprocessing pipeline that can be saved
as a pickle file and reused across training and inference.

The preprocessing pipeline:
1. Handles numeric features (imputation + scaling)
2. Handles categorical features (imputation + one-hot encoding)
3. Uses the shared feature schema for consistency
4. Supports multi-target regression (no target-specific preprocessing needed)
"""
import json
import logging
import pickle
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")


def load_feature_schema(schema_path: Optional[Path] = None) -> Dict[str, str]:
    """
    Load the shared feature schema from backend/data/feature_schema.json.

    This ensures preprocessing uses the same feature names as the model.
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


def build_preprocessing_pipeline(
    X: pd.DataFrame,
    schema_path: Optional[Path] = None,
    numeric_imputation_strategy: str = "median",
    categorical_imputation_strategy: str = "most_frequent",
) -> ColumnTransformer:
    """
    C3 - Build a reusable preprocessing pipeline for multi-target regression.

    Parameters
    ----------
    X : pd.DataFrame
        Training features DataFrame. Column names should match the model schema
        (e.g., "Longitude", "Latitude", "SandContent", etc.) after renaming.
    schema_path : Optional[Path]
        Path to feature_schema.json. Used to validate feature names.
    numeric_imputation_strategy : str
        Strategy for numeric imputation (default: "median")
    categorical_imputation_strategy : str
        Strategy for categorical imputation (default: "most_frequent")

    Returns
    -------
    ColumnTransformer
        Fitted preprocessing pipeline that can be saved and reused.

    Notes
    -----
    The pipeline handles:
    - Numeric features: imputation → standardization
    - Categorical features: imputation → one-hot encoding
    - Unknown categories: handled gracefully during inference
    """
    # Identify numeric and categorical columns
    numeric_cols = X.select_dtypes(include=[np.number]).columns.tolist()
    categorical_cols = [c for c in X.columns if c not in numeric_cols]

    logging.info(f"Preprocessing pipeline: {len(numeric_cols)} numeric, {len(categorical_cols)} categorical features")

    # Build ColumnTransformer
    transformers = []

    if numeric_cols:
        transformers.append(
            (
                "num",
                Pipeline(
                    [
                        ("imputer", SimpleImputer(strategy=numeric_imputation_strategy)),
                        ("scaler", StandardScaler()),
                    ]
                ),
                numeric_cols,
            )
        )

    if categorical_cols:
        transformers.append(
            (
                "cat",
                Pipeline(
                    [
                        ("imputer", SimpleImputer(strategy=categorical_imputation_strategy)),
                        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse=False)),
                    ]
                ),
                categorical_cols,
            )
        )

    if not transformers:
        raise ValueError("No features found to preprocess. Check input DataFrame.")

    preprocessor = ColumnTransformer(
        transformers=transformers,
        remainder="drop",  # Drop any columns not explicitly handled
        sparse_threshold=0,  # Always return dense arrays
    )

    # Fit the preprocessor on the training data
    preprocessor.fit(X)

    return preprocessor


def save_preprocessing_pipeline(
    preprocessor: ColumnTransformer, output_path: Path
) -> None:
    """
    Save the preprocessing pipeline to a pickle file.

    Parameters
    ----------
    preprocessor : ColumnTransformer
        Fitted preprocessing pipeline
    output_path : Path
        Path where to save the pickle file (e.g., "models/preprocess.pkl")
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("wb") as f:
        pickle.dump(preprocessor, f)

    logging.info(f"Preprocessing pipeline saved to {output_path}")


def load_preprocessing_pipeline(preprocessor_path: Path) -> ColumnTransformer:
    """
    Load a saved preprocessing pipeline from a pickle file.

    Parameters
    ----------
    preprocessor_path : Path
        Path to the saved pickle file

    Returns
    -------
    ColumnTransformer
        Loaded preprocessing pipeline
    """
    if not preprocessor_path.exists():
        raise FileNotFoundError(
            f"Preprocessing pipeline not found at {preprocessor_path}"
        )

    with preprocessor_path.open("rb") as f:
        preprocessor = pickle.load(f)

    logging.info(f"Preprocessing pipeline loaded from {preprocessor_path}")
    return preprocessor


def transform_features(
    X: pd.DataFrame, preprocessor: ColumnTransformer
) -> np.ndarray:
    """
    Transform features using the preprocessing pipeline.

    Parameters
    ----------
    X : pd.DataFrame
        Input features (should match the columns the preprocessor was trained on)
    preprocessor : ColumnTransformer
        Fitted preprocessing pipeline

    Returns
    -------
    np.ndarray
        Transformed features ready for model input
    """
    return preprocessor.transform(X)


def get_feature_names_after_preprocessing(
    preprocessor: ColumnTransformer, X: pd.DataFrame
) -> List[str]:
    """
    Get the feature names after preprocessing (useful for debugging/interpretation).

    Parameters
    ----------
    preprocessor : ColumnTransformer
        Fitted preprocessing pipeline
    X : pd.DataFrame
        Original feature DataFrame (for reference)

    Returns
    -------
    List[str]
        List of feature names after preprocessing (includes one-hot encoded categories)
    """
    feature_names = []

    for name, transformer, columns in preprocessor.transformers_:
        if name == "num":
            # Numeric features keep their names
            feature_names.extend(columns)
        elif name == "cat":
            # Categorical features are one-hot encoded
            # Get the one-hot encoder from the pipeline
            onehot = transformer.named_steps["onehot"]
            # Get category names for each original column
            for i, col in enumerate(columns):
                categories = onehot.categories_[i]
                for cat in categories:
                    feature_names.append(f"{col}_{cat}")

    return feature_names

