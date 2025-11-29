"""
Example script showing how to use the preprocessing pipeline for training.

This demonstrates:
1. Building the preprocessing pipeline
2. Saving it as preprocess.pkl
3. Using it in the model training pipeline
"""
import argparse
from pathlib import Path

import pandas as pd

from preprocessing import (
    build_preprocessing_pipeline,
    save_preprocessing_pipeline,
    load_preprocessing_pipeline,
)
from predictor import build_multi_output_model


def main():
    parser = argparse.ArgumentParser(
        description="Train multi-output model with C3 preprocessing pipeline"
    )
    parser.add_argument(
        "--data-csv",
        type=Path,
        required=True,
        help="Path to training data CSV",
    )
    parser.add_argument(
        "--preprocessor-output",
        type=Path,
        default=Path("models/preprocess.pkl"),
        help="Path to save preprocessing pipeline",
    )
    parser.add_argument(
        "--model-output",
        type=Path,
        default=Path("models/suitability_model.pkl"),
        help="Path to save trained model",
    )
    parser.add_argument(
        "--random-state",
        type=int,
        default=42,
        help="Random seed",
    )
    args = parser.parse_args()

    # Load training data
    print(f"Loading training data from {args.data_csv}")
    df = pd.read_csv(args.data_csv)

    # Separate features and targets
    # Assuming columns: parcel_id, lon, lat, soil_sand_pct, ..., residential, commercial, industrial, green
    feature_cols = [
        "lon",
        "lat",
        "soil_sand_pct",
        "soil_clay_pct",
        "aqi_mean",
        "impervious_mean",
    ]
    # Training data has columns with "_label" suffix, so we need to map them
    target_cols = ["residential_label", "commercial_label", "industrial_label", "green_label"]
    # Rename to match expected output names
    if "residential_label" in df.columns:
        df = df.rename(columns={
            "residential_label": "residential",
            "commercial_label": "commercial",
            "industrial_label": "industrial",
            "green_label": "green"
        })
    target_cols = ["residential", "commercial", "industrial", "green"]

    X = df[feature_cols]
    y = df[target_cols]

    # C3: Build and save preprocessing pipeline
    print("Building preprocessing pipeline...")
    preprocessor = build_preprocessing_pipeline(X)
    save_preprocessing_pipeline(preprocessor, args.preprocessor_output)
    print(f"Preprocessing pipeline saved to {args.preprocessor_output}")

    # Build model pipeline (will use the saved preprocessor)
    print("Building model pipeline...")
    model = build_multi_output_model(
        X, preprocessor_path=args.preprocessor_output, random_state=args.random_state
    )

    # Train the model
    print("Training model...")
    model.fit(X, y)

    # Save the full model pipeline
    import pickle

    args.model_output.parent.mkdir(parents=True, exist_ok=True)
    with args.model_output.open("wb") as f:
        pickle.dump(model, f)
    print(f"Model saved to {args.model_output}")

    print("Training complete!")


if __name__ == "__main__":
    main()

