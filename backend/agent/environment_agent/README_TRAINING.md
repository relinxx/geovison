# Training the XGBoost Suitability Model

## Prerequisites

You need to install Python dependencies first:

```bash
# Option 1: Using pip (if available)
pip install pandas numpy scikit-learn xgboost

# Option 2: Using apt (Ubuntu/Debian)
sudo apt-get install python3-pip
pip3 install pandas numpy scikit-learn xgboost

# Option 3: Using Poetry (if installed)
poetry install
```

## Quick Training

Run the automated training script:

```bash
cd backend/agent/environment_agent
./train_model.sh
```

## Manual Training Steps

### Step 1: Create Training Dataset

**Option A: Synthetic Data (Quick)**
```bash
python3 create_training_data.py \
    --mode synthetic \
    --n-samples 1000 \
    --output data/training_dataset.csv
```

**Option B: Real Environmental Data**
```bash
python3 create_training_data.py \
    --mode environmental \
    --output data/training_dataset.csv
```

### Step 2: Train the Model

```bash
python3 train_with_preprocessing.py \
    --data-csv data/training_dataset.csv \
    --model-output models/suitability_model.pkl \
    --preprocessor-output models/preprocess.pkl
```

## Expected Output

After training, you should have:
- `models/suitability_model.pkl` - The trained XGBoost model
- `models/preprocess.pkl` - The preprocessing pipeline
- `data/training_dataset.csv` - The training dataset

## Model Location

The backend expects the model at:
```
backend/agent/environment_agent/models/suitability_model.pkl
```

Once this file exists, the backend will automatically load it and use real predictions instead of mock data.

## Verification

Check if the model was created:
```bash
ls -lh models/suitability_model.pkl
```

The file should be several MB in size (typically 1-5 MB for a trained XGBoost model).

