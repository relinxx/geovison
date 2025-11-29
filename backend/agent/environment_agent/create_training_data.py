"""
Script to create training dataset for multi-output model.

Usage:
    python create_training_data.py --mode synthetic --output data/training_dataset.csv
    python create_training_data.py --mode environmental --output data/training_dataset.csv
"""
import argparse
from pathlib import Path

from training_data import (
    create_synthetic_training_dataset,
    create_training_dataset_from_environmental_agent,
)


def main():
    parser = argparse.ArgumentParser(
        description="Create training dataset for multi-output suitability model"
    )
    parser.add_argument(
        "--mode",
        choices=["synthetic", "environmental"],
        default="synthetic",
        help="Dataset generation mode: synthetic (quick demo) or environmental (real data)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/training_dataset.csv"),
        help="Output CSV path for training dataset",
    )
    parser.add_argument(
        "--n-samples",
        type=int,
        default=1000,
        help="Number of samples for synthetic dataset",
    )
    parser.add_argument(
        "--random-state",
        type=int,
        default=42,
        help="Random seed for reproducibility",
    )
    parser.add_argument(
        "--aqi-csv",
        type=Path,
        help="Path to AQI CSV (for environmental mode)",
    )
    parser.add_argument(
        "--soil-html",
        type=Path,
        help="Path to soil HTML (for environmental mode)",
    )
    parser.add_argument(
        "--landcover-zip",
        type=Path,
        help="Path to landcover ZIP (for environmental mode)",
    )

    args = parser.parse_args()

    if args.mode == "synthetic":
        print(f"Creating synthetic training dataset with {args.n_samples} samples...")
        df = create_synthetic_training_dataset(
            n_samples=args.n_samples,
            random_state=args.random_state,
            output_csv=args.output,
        )
    else:
        print("Creating training dataset from environmental agent data...")
        df = create_training_dataset_from_environmental_agent(
            aqi_csv=args.aqi_csv,
            soil_html=args.soil_html,
            landcover_zip=args.landcover_zip,
            output_csv=args.output,
        )

    print(f"\nTraining dataset created: {len(df)} samples")
    print(f"Columns: {list(df.columns)}")
    print(f"\nLabel statistics:")
    print(f"  Residential: mean={df['residential_label'].mean():.3f}, std={df['residential_label'].std():.3f}")
    print(f"  Commercial: mean={df['commercial_label'].mean():.3f}, std={df['commercial_label'].std():.3f}")
    print(f"  Industrial: mean={df['industrial_label'].mean():.3f}, std={df['industrial_label'].std():.3f}")
    print(f"  Green: mean={df['green_label'].mean():.3f}, std={df['green_label'].std():.3f}")


if __name__ == "__main__":
    main()

