import os
import pandas as pd
import numpy as np
from typing import Dict, List, Any, Tuple
from xgboost import XGBClassifier
from sklearn.model_selection import GridSearchCV
from sklearn.preprocessing import LabelEncoder
import pickle

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(os.path.dirname(BASE_DIR), "data")
MODEL_PATH = os.path.join(BASE_DIR, "predictor_models.pkl")

# Categorical columns to encode
CATEGORICAL_COLS = [
    "school", "sex", "schoolsup", "famsup", "paid", "activities", 
    "nursery", "higher", "internet", "course"
]

NUMERIC_COLS = [
    "age", "Medu", "Fedu", "traveltime", "studytime", "failures", 
    "famrel", "freetime", "goout", "health", "absences",
    "support_index", "social_distraction", "academic_engagement"
]

# We will save models and label encoders here
encoders: Dict[str, LabelEncoder] = {}
model_with_grades = None
model_without_grades = None
feature_names_with: List[str] = []
feature_names_without: List[str] = []
population_means: Dict[str, float] = {}

def get_risk_level(prob_fail: float) -> str:
    if prob_fail >= 0.6:
        return "High Risk"
    elif prob_fail >= 0.3:
        return "Medium Risk"
    else:
        return "Low Risk"

def load_and_train():
    global encoders, model_with_grades, model_without_grades, feature_names_with, feature_names_without, population_means
    
    mat_path = os.path.join(DATA_DIR, "student-mat.csv")
    por_path = os.path.join(DATA_DIR, "student-por.csv")
    
    if not os.path.exists(mat_path) or not os.path.exists(por_path):
        return
        
    df_mat = pd.read_csv(mat_path, sep=';')
    df_mat['course'] = 'math'
    
    df_por = pd.read_csv(por_path, sep=';')
    df_por['course'] = 'portuguese'
    
    df = pd.concat([df_mat, df_por], ignore_index=True)
    
    # Feature Engineering
    df['support_index'] = (df['famsup'] == 'yes').astype(int) + (df['schoolsup'] == 'yes').astype(int) + (df['internet'] == 'yes').astype(int) + (df['paid'] == 'yes').astype(int)
    df['social_distraction'] = df['goout'] + df['freetime']
    df['academic_engagement'] = df['studytime'] / (df['absences'] + 1.0)
    
    # Store population averages for explanation baselines
    for col in NUMERIC_COLS + ["G1", "G2", "G3"]:
        population_means[col] = float(df[col].mean())
        
    # Fit label encoders
    encoders = {}
    df_encoded = df.copy()
    for col in CATEGORICAL_COLS:
        le = LabelEncoder()
        df_encoded[col] = le.fit_transform(df[col].astype(str))
        encoders[col] = le
        # Store categorical modes as well
        population_means[col] = df[col].mode()[0]
        
    # Set targets: pass = 1 if G3 >= 10 else 0
    y = (df_encoded['G3'] >= 10).astype(int)
    
    # Features lists
    feature_names_with = CATEGORICAL_COLS + NUMERIC_COLS + ["G1", "G2"]
    feature_names_without = CATEGORICAL_COLS + NUMERIC_COLS
    
    X_with = df_encoded[feature_names_with]
    X_without = df_encoded[feature_names_without]
    
    # Train XGBoost with GridSearchCV
    param_grid = {
        'max_depth': [3, 5],
        'learning_rate': [0.1],
        'n_estimators': [50, 100]
    }
    grid_with = GridSearchCV(XGBClassifier(random_state=42, eval_metric='logloss'), param_grid, cv=3)
    grid_with.fit(X_with, y)
    model_with_grades = grid_with.best_estimator_
    
    grid_without = GridSearchCV(XGBClassifier(random_state=42, eval_metric='logloss'), param_grid, cv=3)
    grid_without.fit(X_without, y)
    model_without_grades = grid_without.best_estimator_
    
    # Save to file
    with open(MODEL_PATH, "wb") as f:
        pickle.dump({
            "encoders": encoders,
            "model_with_grades": model_with_grades,
            "model_without_grades": model_without_grades,
            "feature_names_with": feature_names_with,
            "feature_names_without": feature_names_without,
            "population_means": population_means
        }, f)

def load_models():
    global encoders, model_with_grades, model_without_grades, feature_names_with, feature_names_without, population_means
    
    if os.path.exists(MODEL_PATH):
        try:
            with open(MODEL_PATH, "rb") as f:
                data = pickle.load(f)
                encoders = data["encoders"]
                model_with_grades = data["model_with_grades"]
                model_without_grades = data["model_without_grades"]
                feature_names_with = data["feature_names_with"]
                feature_names_without = data["feature_names_without"]
                population_means = data["population_means"]
            return True
        except Exception as e:
            print("Error loading models:", e)
            
    # Try training if loading failed
    load_and_train()
    return model_with_grades is not None

def predict_success(input_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Predicts student passing probability and details feature explanations.
    """
    if model_with_grades is None or model_without_grades is None:
        load_models()
        
    if model_with_grades is None:
        # Return fallback prediction if training/loading completely failed
        return {
            "pass_probability": 0.5,
            "risk_level": "Medium Risk",
            "explanations": []
        }
        
    # Determine model to use based on G1/G2 availability
    has_grades = ("G1" in input_data and input_data["G1"] is not None and
                  "G2" in input_data and input_data["G2"] is not None)
    
    model = model_with_grades if has_grades else model_without_grades
    features = feature_names_with if has_grades else feature_names_without
    
    # Calculate engineered features for inference
    if "support_index" not in input_data:
        input_data["support_index"] = int(input_data.get("famsup") == "yes") + int(input_data.get("schoolsup") == "yes") + int(input_data.get("internet") == "yes") + int(input_data.get("paid") == "yes")
    if "social_distraction" not in input_data:
        input_data["social_distraction"] = input_data.get("goout", 3) + input_data.get("freetime", 3)
    if "academic_engagement" not in input_data:
        input_data["academic_engagement"] = input_data.get("studytime", 2) / (input_data.get("absences", 0) + 1.0)
    
    # Prepare input vector
    row_dict = {}
    for col in features:
        val = input_data.get(col)
        if val is None or val == "":
            # use population average/mode
            val = population_means.get(col, 0)
            
        if col in encoders:
            try:
                # encode categorical value
                le = encoders[col]
                # handle unseen values safely
                if str(val) in le.classes_:
                    row_dict[col] = le.transform([str(val)])[0]
                else:
                    row_dict[col] = 0
            except:
                row_dict[col] = 0
        else:
            row_dict[col] = float(val)
            
    df_in = pd.DataFrame([row_dict])[features]
    
    # Run Prediction
    # classes: 0 = fail, 1 = pass
    probs = model.predict_proba(df_in)[0]
    pass_prob = float(probs[1])
    fail_prob = float(probs[0])
    risk = get_risk_level(fail_prob)
    
    # Explainable AI computations
    importances = model.feature_importances_
    explanations = []
    
    # Define directional risk thresholds
    # We want to check key features and how they affect the student's risk
    for idx, feature in enumerate(features):
        val = input_data.get(feature)
        if val is None or val == "":
            val = population_means.get(feature)
            
        importance = float(importances[idx])
        
        # Determine risk contribution based on feature values
        direction = "neutral"
        desc = ""
        
        # Risk reasoning heuristics based on known features
        if feature == "failures":
            if int(val) > 0:
                direction = "risky"
                desc = f"History of past class failures ({val}) is a strong indicator of academic risk."
            else:
                direction = "protective"
                desc = "No history of class failures helps safeguard academic standing."
        elif feature == "absences":
            mean_abs = population_means.get("absences", 5.0)
            if int(val) > 10:
                direction = "risky"
                desc = f"High number of school absences ({val}) heavily impacts learning consistency."
            elif int(val) > mean_abs:
                direction = "risky"
                desc = f"Above average school absences ({val}) increases class disconnect."
            else:
                direction = "protective"
                desc = f"Low number of absences ({val}) ensures regular participation."
        elif feature == "studytime":
            if int(val) <= 1:
                direction = "risky"
                desc = "Very low weekly study time (< 2 hours) is insufficient for success."
            elif int(val) >= 3:
                direction = "protective"
                desc = f"High weekly study time ({'5-10' if int(val)==3 else '>10'} hours) reinforces learning."
            else:
                direction = "neutral"
                desc = "Average weekly study time (2-5 hours)."
        elif feature == "G2":
            if int(val) < 10:
                direction = "risky"
                desc = f"Low second period grade ({val}/20) signals immediate academic danger."
            elif int(val) >= 14:
                direction = "protective"
                desc = f"Excellent second period grade ({val}/20) indicates high capability."
            else:
                direction = "neutral"
                desc = f"Moderate second period grade ({val}/20)."
        elif feature == "G1":
            if int(val) < 10:
                direction = "risky"
                desc = f"Low first period grade ({val}/20) establishes a weak foundation."
            elif int(val) >= 14:
                direction = "protective"
                desc = f"Strong first period grade ({val}/20) builds academic momentum."
            else:
                direction = "neutral"
                desc = f"Moderate first period grade ({val}/20)."
        elif feature == "schoolsup":
            if val == "yes":
                direction = "protective"
                desc = "Access to extra educational support from the school offers guidance."
        elif feature == "famsup":
            if val == "no":
                direction = "risky"
                desc = "Lack of educational support from the family increases academic stress."
            else:
                direction = "protective"
                desc = "Family educational support helps maintain progress."
        elif feature == "higher":
            if val == "no":
                direction = "risky"
                desc = "No ambition to pursue higher education reduces academic drive."
            else:
                direction = "protective"
                desc = "Desire to attend higher education keeps the student motivated."
        elif feature == "goout":
            if int(val) >= 4:
                direction = "risky"
                desc = f"Frequent outings with friends (level {val}/5) may reduce study focus."
        elif feature == "health":
            if int(val) <= 2:
                direction = "risky"
                desc = f"Poor current health status (level {val}/5) negatively impacts academic consistency."
            elif int(val) >= 4:
                direction = "protective"
                desc = f"Good health status (level {val}/5) supports reliable performance."
        elif feature == "internet":
            if val == "no":
                direction = "risky"
                desc = "Lack of internet access at home restricts resource availability."
        elif feature == "support_index":
            if float(val) < 2:
                direction = "risky"
                desc = f"Low overall support network ({val}/4) limits academic safety nets."
            elif float(val) >= 3:
                direction = "protective"
                desc = f"Strong support network ({val}/4) provides robust guidance."
        elif feature == "social_distraction":
            if float(val) > 6:
                direction = "risky"
                desc = f"High level of social distractions (score: {val}) reduces focus on studies."
        elif feature == "academic_engagement":
            if float(val) < 0.2:
                direction = "risky"
                desc = "Low academic engagement (high absences vs study time) jeopardizes learning."
            elif float(val) > 1.0:
                direction = "protective"
                desc = "Strong academic engagement indicates dedication and regular learning."
                
        # Only add features that are either risky or protective, and skip minor importances to keep it focused
        if direction != "neutral" and importance > 0.01:
            explanations.append({
                "feature": feature,
                "value": val,
                "importance": importance,
                "direction": direction,
                "description": desc
            })
            
    # Sort explanations by feature importance descending
    explanations.sort(key=lambda x: x['importance'], reverse=True)
    
    return {
        "pass_probability": pass_prob,
        "risk_level": risk,
        "explanations": explanations[:6] # Top 6 impact factors
    }
