"""
C2 - Create training dataset for multi-output model with rule-based labels.

This module generates training labels for land-use suitability prediction
using rule-based logic derived from environmental constraints.

The labels are suitability scores (0-1) for:
- residential_label: Suitability for residential development
- commercial_label: Suitability for commercial development
- industrial_label: Suitability for industrial development
- green_label: Suitability for green/open space preservation

Approach: Rule-based labels (Option B)
- Uses environmental constraints to derive realistic suitability scores
- Based on AQI, soil characteristics, impervious surface, and location
"""
import logging
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")


def generate_rule_based_labels(
    features_df: pd.DataFrame,
    aqi_col: str = "Median AQI",
    soil_sand_col: str = "sand_pct",
    soil_clay_col: str = "clay_pct",
    impervious_col: str = "impervious_mean",
    lon_col: str = "Lon",
    lat_col: str = "Lat",
) -> pd.DataFrame:
    """
    Parameters
    ----------
    features_df : pd.DataFrame
        DataFrame with environmental features. Should include:
        - AQI metrics (e.g., "Median AQI", "Max AQI")
        - Soil characteristics (sand_pct, clay_pct, etc.)
        - Impervious surface (impervious_mean)
        - Location (Lon, Lat)
    aqi_col : str
        Column name for AQI metric to use
    soil_sand_col : str
        Column name for sand percentage
    soil_clay_col : str
        Column name for clay percentage
    impervious_col : str
        Column name for impervious surface percentage
    lon_col : str
        Column name for longitude
    lat_col : str
        Column name for latitude

    Returns
    -------
    pd.DataFrame
        Original features_df with added columns:
        - residential_label: Suitability for residential (0-1)
        - commercial_label: Suitability for commercial (0-1)
        - industrial_label: Suitability for industrial (0-1)
        - green_label: Suitability for green space (0-1)

    Rules
    -----
    Residential:
    - Prefers low AQI (< 50: high, 50-100: medium, > 100: low)
    - Prefers moderate soil (balanced sand/clay)
    - Prefers low-medium impervious (0-0.5)
    - Avoids highly urbanized areas

    Commercial:
    - Tolerates moderate AQI (50-150: acceptable)
    - Prefers higher impervious (0.3-0.8)
    - Benefits from urban location
    - Less sensitive to soil quality

    Industrial:
    - Tolerates higher AQI (can operate in 100-200 range)
    - Prefers high impervious (0.5-1.0)
    - Less sensitive to environmental quality
    - Prefers areas with existing infrastructure

    Green:
    - Prefers low AQI (< 75)
    - Prefers low impervious (< 0.3)
    - Prefers natural soil conditions
    - Higher in rural/less developed areas
    """
    df = features_df.copy()

    # Extract features (handle missing values)
    aqi = df.get(aqi_col, pd.Series([50.0] * len(df)))  # Default to moderate AQI
    soil_sand = df.get(soil_sand_col, pd.Series([40.0] * len(df)))  # Default 40% sand
    soil_clay = df.get(soil_clay_col, pd.Series([20.0] * len(df)))  # Default 20% clay
    impervious = df.get(impervious_col, pd.Series([0.3] * len(df)))  # Default 30% impervious
    lon = df.get(lon_col, pd.Series([0.0] * len(df)))
    lat = df.get(lat_col, pd.Series([0.0] * len(df)))

    # Fill NaN values with defaults
    aqi = aqi.fillna(50.0)
    soil_sand = soil_sand.fillna(40.0)
    soil_clay = soil_clay.fillna(20.0)
    impervious = impervious.fillna(0.3)

    # Normalize impervious to 0-1 range if it's in percentage (0-100)
    if impervious.max() > 1.0:
        impervious = impervious / 100.0
    impervious = impervious.clip(0.0, 1.0)

    # Calculate soil balance (how well-balanced sand/clay ratio is)
    # Ideal residential soil: 40-60% sand, 15-30% clay
    soil_balance = 1.0 - np.abs(soil_sand - 50.0) / 50.0  # Closer to 50% sand = better
    soil_balance = soil_balance.clip(0.0, 1.0)

    # Urbanization index (based on impervious surface and location)
    urbanization = impervious * 0.7 + (1.0 - np.abs(lon) / 180.0) * 0.3  # Simplified
    urbanization = urbanization.clip(0.0, 1.0)

    # === RESIDENTIAL LABEL ===
    # Prefers: Low AQI, balanced soil, low-medium impervious
    aqi_residential = np.where(
        aqi < 50, 1.0, np.where(aqi < 100, 0.7, np.where(aqi < 150, 0.4, 0.2))
    )
    soil_residential = soil_balance * 0.8 + (1.0 - np.abs(soil_clay - 22.5) / 22.5) * 0.2
    impervious_residential = np.where(
        impervious < 0.3, 1.0, np.where(impervious < 0.5, 0.8, np.where(impervious < 0.7, 0.5, 0.2))
    )
    residential_label = (
        aqi_residential * 0.4 + soil_residential * 0.3 + impervious_residential * 0.3
    )
    residential_label = np.clip(residential_label, 0.0, 1.0)

    # === COMMERCIAL LABEL ===
    # Prefers: Moderate AQI acceptable, higher impervious, urban location
    aqi_commercial = np.where(
        aqi < 100, 1.0, np.where(aqi < 150, 0.8, np.where(aqi < 200, 0.6, 0.3))
    )
    impervious_commercial = np.where(
        impervious < 0.3, 0.3, np.where(impervious < 0.6, 0.9, np.where(impervious < 0.8, 1.0, 0.8))
    )
    commercial_label = (
        aqi_commercial * 0.3 + impervious_commercial * 0.5 + urbanization * 0.2
    )
    commercial_label = np.clip(commercial_label, 0.0, 1.0)

    # === INDUSTRIAL LABEL ===
    # Prefers: Can tolerate higher AQI, high impervious, existing infrastructure
    aqi_industrial = np.where(
        aqi < 100, 0.7, np.where(aqi < 150, 0.9, np.where(aqi < 200, 1.0, 0.8))
    )
    impervious_industrial = np.where(
        impervious < 0.5, 0.4, np.where(impervious < 0.7, 0.8, 1.0)
    )
    industrial_label = (
        aqi_industrial * 0.2 + impervious_industrial * 0.6 + urbanization * 0.2
    )
    industrial_label = np.clip(industrial_label, 0.0, 1.0)

    # === GREEN LABEL ===
    # Prefers: Low AQI, low impervious, natural conditions
    aqi_green = np.where(
        aqi < 50, 1.0, np.where(aqi < 75, 0.8, np.where(aqi < 100, 0.5, 0.2))
    )
    impervious_green = np.where(
        impervious < 0.1, 1.0, np.where(impervious < 0.3, 0.8, np.where(impervious < 0.5, 0.4, 0.1))
    )
    soil_green = (1.0 - np.abs(soil_sand - 35.0) / 35.0) * 0.5 + 0.5  # Prefer natural soil
    green_label = (
        aqi_green * 0.4 + impervious_green * 0.4 + soil_green * 0.2
    )
    green_label = np.clip(green_label, 0.0, 1.0)

    # Add labels to DataFrame
    df["residential_label"] = residential_label
    df["commercial_label"] = commercial_label
    df["industrial_label"] = industrial_label
    df["green_label"] = green_label

    logging.info(
        f"Generated labels for {len(df)} samples. "
        f"Mean scores: residential={residential_label.mean():.3f}, "
        f"commercial={commercial_label.mean():.3f}, "
        f"industrial={industrial_label.mean():.3f}, "
        f"green={green_label.mean():.3f}"
    )

    return df


def create_training_dataset_from_environmental_agent(
    base_dir: Optional[Path] = None,
    aqi_csv: Optional[Path] = None,
    soil_html: Optional[Path] = None,
    landcover_zip: Optional[Path] = None,
    output_csv: Optional[Path] = None,
) -> pd.DataFrame:
    """
    Create training dataset by loading environmental agent data and generating labels.

    This function:
    1. Loads data using the environmental agent's data loading functions
    2. Builds the feature frame
    3. Generates rule-based labels
    4. Returns/saves the training dataset

    Parameters
    ----------
    base_dir : Optional[Path]
        Base directory for data files (default: agent/environment_agent)
    aqi_csv : Optional[Path]
        Path to AQI CSV file
    soil_html : Optional[Path]
        Path to soil HTML file
    landcover_zip : Optional[Path]
        Path to landcover ZIP archive
    output_csv : Optional[Path]
        Path to save the training dataset CSV

    Returns
    -------
    pd.DataFrame
        Training dataset with features and labels
    """
    if base_dir is None:
        base_dir = Path(__file__).resolve().parent

    # Import data loading functions from model_pipeline
    from model_pipeline import (
        load_aqi_data,
        load_soil_profiles,
        load_landcover_features,
        align_static_features,
        align_landcover_with_years,
        build_feature_frame,
        resolve_path,
    )

    # Load data
    if aqi_csv is None:
        aqi_csv = base_dir / "data" / "AQI By State 1980-2022.csv"
    if soil_html is None:
        soil_html = base_dir / "data" / "QueryResults.aspx.html"
    if landcover_zip is None:
        landcover_zip = base_dir / "data" / "NLCD_miethh8p2zwoy1.zip"

    logging.info("Loading environmental data...")
    aqi = load_aqi_data(resolve_path(base_dir, aqi_csv))
    years = sorted(aqi["Year"].unique())
    soil = align_static_features(
        load_soil_profiles(resolve_path(base_dir, soil_html)), years
    )
    cover = align_landcover_with_years(
        load_landcover_features(resolve_path(base_dir, landcover_zip)), years
    )

    # Build feature frame
    logging.info("Building feature frame...")
    features_df = build_feature_frame(aqi, soil, cover)

    # Generate labels
    logging.info("Generating rule-based labels...")
    training_df = generate_rule_based_labels(features_df)

    # Save if output path provided
    if output_csv:
        output_csv.parent.mkdir(parents=True, exist_ok=True)
        training_df.to_csv(output_csv, index=False)
        logging.info(f"Training dataset saved to {output_csv}")

    return training_df


def create_synthetic_training_dataset(
    n_samples: int = 1000,
    random_state: int = 42,
    output_csv: Optional[Path] = None,
) -> pd.DataFrame:
    """
    Create a synthetic training dataset for quick testing/demo.

    Generates random features and applies rule-based labels.

    Parameters
    ----------
    n_samples : int
        Number of samples to generate
    random_state : int
        Random seed
    output_csv : Optional[Path]
        Path to save the dataset

    Returns
    -------
    pd.DataFrame
        Synthetic training dataset with features and labels
    """
    np.random.seed(random_state)

    # Generate synthetic features matching the feature schema
    df = pd.DataFrame(
        {
            "parcel_id": [f"p{i}" for i in range(n_samples)],
            "lon": np.random.uniform(-180, 180, n_samples),
            "lat": np.random.uniform(-90, 90, n_samples),
            "soil_sand_pct": np.random.uniform(10, 80, n_samples),
            "soil_clay_pct": np.random.uniform(5, 40, n_samples),
            "aqi_mean": np.random.uniform(20, 200, n_samples),
            "impervious_mean": np.random.uniform(0, 1, n_samples),
        }
    )

    # Map to environmental agent feature names for label generation
    features_df = df.rename(
        columns={
            "lon": "Lon",
            "lat": "Lat",
            "soil_sand_pct": "sand_pct",
            "soil_clay_pct": "clay_pct",
            "aqi_mean": "Median AQI",
            "impervious_mean": "impervious_mean",
        }
    )

    # Generate labels
    training_df = generate_rule_based_labels(features_df)

    # Rename back to frontend schema names for consistency
    training_df = training_df.rename(
        columns={
            "Lon": "lon",
            "Lat": "lat",
            "sand_pct": "soil_sand_pct",
            "clay_pct": "soil_clay_pct",
            "Median AQI": "aqi_mean",
        }
    )

    if output_csv:
        output_csv.parent.mkdir(parents=True, exist_ok=True)
        training_df.to_csv(output_csv, index=False)
        logging.info(f"Synthetic training dataset saved to {output_csv}")

    return training_df

