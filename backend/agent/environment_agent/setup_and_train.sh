#!/bin/bash
# Complete setup and training script for XGBoost suitability model
# This script will:
# 1. Install dependencies (if needed)
# 2. Create synthetic training data
# 3. Train the XGBoost model
# 4. Save the model to models/suitability_model.pkl

set -e  # Exit on error

cd "$(dirname "$0")"

echo "========================================="
echo "XGBoost Suitability Model Training Setup"
echo "========================================="

# Try to find and use virtual environment
if [ -f "../../../myvenv/bin/python" ]; then
    PYTHON_CMD="../../../myvenv/bin/python"
    echo "✓ Using virtual environment: ../../../myvenv"
elif [ -f "~/myvenv/bin/python" ]; then
    PYTHON_CMD="~/myvenv/bin/python"
    echo "✓ Using virtual environment: ~/myvenv"
else
    PYTHON_CMD="python3"
    echo "Using system Python"
fi

# Check if dependencies are installed
echo ""
echo "Checking dependencies..."
$PYTHON_CMD -c "import pandas, numpy, sklearn, xgboost" 2>/dev/null && {
    echo "✓ All dependencies are installed"
    DEPS_INSTALLED=true
} || {
    echo "✗ Some dependencies are missing"
    DEPS_INSTALLED=false
}

if [ "$DEPS_INSTALLED" = false ]; then
    echo ""
    echo "Please install dependencies first:"
    echo ""
    echo "Option 1: Using pip (recommended)"
    echo "  pip3 install pandas numpy scikit-learn xgboost"
    echo ""
    echo "Option 2: Using apt (Ubuntu/Debian)"
    echo "  sudo apt-get install python3-pip"
    echo "  pip3 install pandas numpy scikit-learn xgboost"
    echo ""
    echo "Option 3: Install to user directory (no sudo)"
    echo "  pip3 install --user pandas numpy scikit-learn xgboost"
    echo ""
    echo "After installing dependencies, run this script again."
    exit 1
fi

# Step 1: Create training dataset
echo ""
echo "Step 1: Creating synthetic training dataset..."
$PYTHON_CMD create_training_data.py \
    --mode synthetic \
    --n-samples 1000 \
    --output data/training_dataset.csv

if [ ! -f "data/training_dataset.csv" ]; then
    echo "ERROR: Training dataset was not created!"
    exit 1
fi

echo "✓ Training dataset created: data/training_dataset.csv"
echo "  Rows: $(wc -l < data/training_dataset.csv)"

# Step 2: Train the model
echo ""
echo "Step 2: Training XGBoost model..."
echo "  This may take a few minutes..."
$PYTHON_CMD train_with_preprocessing.py \
    --data-csv data/training_dataset.csv \
    --model-output models/suitability_model.pkl \
    --preprocessor-output models/preprocess.pkl

# Step 3: Verify model was created
echo ""
echo "Step 3: Verifying model file..."
if [ -f "models/suitability_model.pkl" ]; then
    echo "✓ Model successfully saved!"
    echo "  Location: models/suitability_model.pkl"
    echo "  Size: $(ls -lh models/suitability_model.pkl | awk '{print $5}')"
    echo ""
    echo "========================================="
    echo "Training Complete!"
    echo "========================================="
    echo "The backend will now use this model for predictions."
    echo "Model location: backend/agent/environment_agent/models/suitability_model.pkl"
    echo ""
    echo "Next steps:"
    echo "  1. Restart your backend server"
    echo "  2. Test predictions in the frontend"
else
    echo "ERROR: Model file was not created!"
    exit 1
fi

