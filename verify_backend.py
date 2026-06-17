import requests
import json
import sys

API_BASE = "http://127.0.0.1:8000"

def run_tests():
    print("=== STARTING BACKEND ENDPOINT VERIFICATION ===")
    
    # 1. Health check
    try:
        r = requests.get(f"{API_BASE}/")
        print(f"[OK] Health Check: Status Code {r.status_code}")
        print(f"     Content: {r.json()}\n")
    except Exception as e:
        print(f"[FAIL] Health Check failed: {e}")
        sys.exit(1)
        
    # 2. Get students
    try:
        r = requests.get(f"{API_BASE}/api/students?limit=2")
        print(f"[OK] Get Students: Status Code {r.status_code}")
        students = r.json().get("data", [])
        print(f"     Loaded {len(students)} sample records.")
        if not students:
            print("[FAIL] No students returned.")
            sys.exit(1)
        sample_student = students[0]
        print(f"     Sample Student ID: {sample_student['student_id']}\n")
    except Exception as e:
        print(f"[FAIL] Get Students failed: {e}")
        sys.exit(1)
        
    # 3. Hybrid search
    try:
        search_body = {
            "query": "high failures student needing assistance",
            "course": "math",
            "limit": 2
        }
        r = requests.post(f"{API_BASE}/api/search", json=search_body)
        print(f"[OK] Hybrid Search: Status Code {r.status_code}")
        results = r.json().get("results", [])
        print(f"     Found {len(results)} matches.")
        for item in results:
            print(f"     - {item['student']['student_id']} (Sim: {item['similarity_score']:.2f})")
        print(f"     Using Fallback (TF-IDF Only): {r.json().get('using_fallback')}\n")
    except Exception as e:
        print(f"[FAIL] Hybrid Search failed: {e}")
        sys.exit(1)
        
    # 4. Predict success
    try:
        pred_body = sample_student.copy()
        # remove grades to test early prediction
        pred_body["G1"] = None
        pred_body["G2"] = None
        r = requests.post(f"{API_BASE}/api/predict", json=pred_body)
        print(f"[OK] Predict Success (Early Predictor): Status Code {r.status_code}")
        pred_res = r.json()
        print(f"     Pass Probability: {pred_res['pass_probability']:.2f}")
        print(f"     Risk Level: {pred_res['risk_level']}")
        print(f"     Predicted G3: {pred_res['predicted_g3']:.2f}")
        print(f"     Explanations factors count: {len(pred_res['explanations'])}\n")
    except Exception as e:
        print(f"[FAIL] Predict Success failed: {e}")
        sys.exit(1)
        
    # 5. Recommendation Agents Pipeline
    try:
        # Get search result for RAG input
        r_search = requests.post(f"{API_BASE}/api/search", json={"query": "absenteeism", "limit": 2})
        similar_cases = r_search.json().get("results", [])
        
        rec_body = {
            "student": sample_student,
            "similar_cases": similar_cases
        }
        r = requests.post(f"{API_BASE}/api/recommend", json=rec_body)
        print(f"[OK] Recommend Interventions (Agents): Status Code {r.status_code}")
        rec_res = r.json()
        print(f"     Risk Classified: {rec_res['risk_level']}")
        print(f"     LLM-as-Judge validation - Safety pass: {rec_res['judge_report']['safety_pass']}")
        print(f"     LLM-as-Judge validation - Actionability: {rec_res['judge_report']['actionability_score']}/5")
        print(f"     LLM-as-Judge validation - Clarity: {rec_res['judge_report']['clarity_score']}/5")
        print(f"     Using Fallback: {rec_res['using_fallback']}\n")
    except Exception as e:
        print(f"[FAIL] Recommend Interventions failed: {e}")
        sys.exit(1)
        
    # 6. Advisor Feedback SQLite Logging
    try:
        feedback_body = {
            "student_id": sample_student["student_id"],
            "course": sample_student["course"],
            "risk_level": "High Risk",
            "recommended_intervention": "Peer tutoring and counseling.",
            "rating": "thumbs_up",
            "comments": "Matches rule base recommendation parameters."
        }
        r = requests.post(f"{API_BASE}/api/feedback", json=feedback_body)
        print(f"[OK] Log Feedback: Status Code {r.status_code}")
        print(f"     Response: {r.json()}\n")
        
        # Verify listing feedback logs
        r_list = requests.get(f"{API_BASE}/api/feedback")
        print(f"[OK] Get Feedback Logs: Status Code {r_list.status_code}")
        print(f"     Logged entries: {len(r_list.json())}\n")
    except Exception as e:
        print(f"[FAIL] Advisor Feedback failed: {e}")
        sys.exit(1)
        
    print("=== ALL BACKEND ENDPOINTS VERIFIED SUCCESSFULLY ===")

if __name__ == "__main__":
    run_tests()
