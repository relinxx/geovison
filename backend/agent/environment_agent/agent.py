import json
import logging
from pathlib import Path

import pandas as pd


class SuitabilityAgent:
    """
    Agent that serves pre-computed environmental risk scores from GeoJSON.
    """

    def __init__(self, model_path: Path = None):
        """
        Initialize the agent.
        
        Parameters
        ----------
        model_path : Path, optional
            Path to the model or output file. 
            Here we expect it to point to the 'parcels_env_risk_clipped.geojson'.
        """
        self.risk_data = pd.DataFrame()
        
        # If model_path is not provided, try to find the default output file
        if model_path is None:
            base_dir = Path(__file__).resolve().parent
            model_path = base_dir / "data" / "outputs" / "parcels_env_risk_clipped.geojson"
        
        self.load_data(model_path)

    def load_data(self, path: Path):
        if not path.exists():
            logging.warning(f"Risk data not found at {path}")
            return

        logging.info(f"Loading risk data from {path}")
        try:
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)

            records = []
            features = data.get("features", [])
            for feature in features:
                props = feature.get("properties", {}) or {}
                apn = props.get("APN") or props.get("apn")
                if apn is None:
                    continue
                apn_str = str(apn).strip()
                if not apn_str:
                    continue

                risk_score = props.get("xgb_risk_score")
                if risk_score is None:
                    risk_score = props.get("rule_risk_score")

                if risk_score is None:
                    continue

                records.append({"APN": apn_str, "xgb_risk_score": risk_score})

            if not records:
                logging.warning("No valid APN/risk records found in risk data")
                return

            df = pd.DataFrame.from_records(records)
            df["APN"] = df["APN"].astype(str)
            df.set_index("APN", inplace=True)
            self.risk_data = df

        except Exception as e:
            logging.error(f"Failed to load risk data: {e}")

    def predict(self, parcels_df: pd.DataFrame) -> pd.DataFrame:
        """
        Look up risk scores for the given parcels.
        
        Parameters
        ----------
        parcels_df : pd.DataFrame
            DataFrame with 'parcel_id' column.
            
        Returns
        -------
        pd.DataFrame
            DataFrame with 'residential', 'commercial', 'industrial', 'green', 'environmental_risk'.
        """
        results = []
        
        for _, row in parcels_df.iterrows():
            pid = str(row.get("parcel_id", ""))
            
            # Default scores
            scores = {
                "parcel_id": pid,
                "residential": 0.5,
                "commercial": 0.5,
                "industrial": 0.5,
                "green": 0.5,
                "environmental_risk": 0.0
            }
            
            # Look up in risk data
            if pid in self.risk_data.index:
                match = self.risk_data.loc[pid]
                # Handle duplicate APNs if any (take first)
                if isinstance(match, pd.DataFrame):
                    match = match.iloc[0]
                
                # Get risk score (0-100)
                risk_score = match.get("xgb_risk_score", 0.0)
                
                # Normalize to 0-1
                risk_norm = float(risk_score) / 100.0
                scores["environmental_risk"] = risk_norm
                
                # Adjust suitability based on risk
                # High risk = Low suitability for residential/commercial
                scores["residential"] = max(0.0, 0.8 - risk_norm)
                scores["commercial"] = max(0.0, 0.7 - risk_norm * 0.8)
                scores["industrial"] = max(0.0, 0.6 - risk_norm * 0.5) # Industrial tolerates more risk
                scores["green"] = min(1.0, 0.2 + risk_norm) # High risk areas good for green space
                
            results.append(scores)
            
        return pd.DataFrame(results)
