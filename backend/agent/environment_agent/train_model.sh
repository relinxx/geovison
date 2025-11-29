#!/bin/bash
# Training script for XGBoost suitability model
# This script will:
# 1. Create synthetic training data
# 2. Train the XGBoost model
# 3. Save the model to models/suitability_model.pkl

set -e  # Exit on error

cd "$(dirname "$0")"

echo "========================================="
echo "Training XGBoost Suitability Model"
echo "========================================="

# Step 1: Create training dataset
echo ""
echo "Step 1: Creating synthetic training dataset..."
python3 create_training_data.py \
    --mode synthetic \
    --n-samples 1000 \
    --output data/training_dataset.csv

if [ ! -f "data/training_dataset.csv" ]; then
    echo "ERROR: Training dataset was not created!"
    exit 1
fi

echo "✓ Training dataset created: data/training_dataset.csv"

# Step 2: Train the model
echo ""
echo "Step 2: Training XGBoost model..."
python3 train_with_preprocessing.py \
    --data-csv data/training_dataset.csv \
    --model-output models/suitability_model.pkl \
    --preprocessor-output models/preprocess.pkl

# Step 3: Verify model was created
echo ""
echo "Step 3: Verifying model file..."
if [ -f "models/suitability_model.pkl" ]; then
    echo "✓ Model successfully saved to: models/suitability_model.pkl"
    ls -lh models/suitability_model.pkl
    echo ""
    echo "========================================="
    echo "Training Complete!"
    echo "========================================="
    echo "The backend will now use this model for predictions."
    echo "Model location: backend/agent/environment_agent/models/suitability_model.pkl"
else
    echo "ERROR: Model file was not created!"
    exit 1
fi

