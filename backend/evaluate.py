import os
import sys
# Ensure app is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from deepeval.metrics import AnswerRelevancyMetric
from deepeval.test_case import LLMTestCase
from app.data_manager import load_data, get_api_key, search_students
from app.agents import generate_recommendation_hf, classify_student_risk

def main():
    if not get_api_key():
        print("Please set GEMINI_API_KEY environment variable to run evaluations.")
        return

    print("Loading data...")
    load_data()

    query = "Student with low study time and high absences"
    
    print("Simulating Retrieval...")
    results, fallback = search_students(query=query, limit=3)
    
    if fallback:
        print("Warning: Semantic search fallback to TF-IDF. Make sure Gemini embeddings are cached.")
    
    retrieved_contexts = [r['description'] for r in results]
    
    print("Simulating Generation...")
    student = results[0]['student']
    risk_level = classify_student_risk(student)
    
    similar_cases_dicts = [
        {"student": item["student"], "similarity_score": item["similarity_score"]} 
        for item in results
    ]
    
    recommendation = generate_recommendation_hf(student, similar_cases_dicts, risk_level)
    
    print("Setting up DeepEval...")
    test_case = LLMTestCase(
        input=f"Recommend an intervention for this student. Context: {query}",
        actual_output=recommendation,
        retrieval_context=retrieved_contexts
    )
    
    print("Running evaluation metrics...")
    
    try:
        # Note: By default DeepEval uses OpenAI models for evaluation.
        # Since we use Gemini, if OPENAI_API_KEY is not set this might fail.
        # If it fails, we output the generated data for manual inspection.
        answer_relevancy_metric = AnswerRelevancyMetric(threshold=0.5)
        answer_relevancy_metric.measure(test_case)
        print(f"Answer Relevancy Score: {answer_relevancy_metric.score}")
        print(f"Reason: {answer_relevancy_metric.reason}")
        print(f"Success: {answer_relevancy_metric.is_successful()}")
        
    except Exception as e:
        print("Error during automated evaluation (e.g., missing OPENAI_API_KEY for DeepEval):", e)
        print("\n--- Fallback to manual evaluation criteria structure ---\n")
        print("Retrieved Contexts Quality (Top 3):")
        for i, ctx in enumerate(retrieved_contexts):
            print(f"[{i+1}] {ctx}")
            
        print("\nGenerated Recommendation:")
        print(recommendation)
        
        print("\nMetrics Validation Check (Manual):")
        print("- Context properly retrieved matching query?")
        print("- Recommendation actionable and grounded in retrieved context?")

if __name__ == "__main__":
    main()
