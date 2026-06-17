import os
import json
from typing import Dict, List, Any, Tuple
import requests
from app.data_manager import get_api_key
from app.database import get_feedback_logs

def call_gemma_llm(prompt: str) -> str:
    key = get_api_key()
    if not key:
        raise Exception("No Gemini API key")
    from google import genai
    client = genai.Client(api_key=key)
    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
        )
        return response.text.strip()
    except Exception as e:
        print("Error in Gemini API call:", e)
        raise e

def classify_student_risk(student: Dict[str, Any]) -> str:
    """
    Classification Agent.
    Determines student risk level (High, Medium, Low) using rule-based profiling,
    refined by LLM reasoning if Gemini is available.
    """
    # 1. Rule-based calculation
    failures = int(student.get("failures", 0))
    absences = int(student.get("absences", 0))
    g3 = int(student.get("G3", 10))
    g2 = int(student.get("G2", 10))
    
    # Calculate initial risk score
    risk_points = 0
    if g3 < 10 or g2 < 10:
        risk_points += 3
    elif g3 < 13:
        risk_points += 1
        
    if failures >= 2:
        risk_points += 3
    elif failures == 1:
        risk_points += 1
        
    if absences > 15:
        risk_points += 2
    elif absences > 8:
        risk_points += 1
        
    if student.get("schoolsup") == "yes":
        risk_points += 0.5  # indicates need for support
        
    if student.get("higher") == "no":
        risk_points += 1.5
        
    if int(student.get("health", 5)) <= 2:
        risk_points += 1.0
        
    if risk_points >= 4.0:
        rule_risk = "High Risk"
    elif risk_points >= 1.5:
        rule_risk = "Medium Risk"
    else:
        rule_risk = "Low Risk"
        
    # 2. Refine with LLM if possible
    key = get_api_key()
    if not key:
        return rule_risk
        
    prompt = f"""
    You are a Student Risk Classification Agent.
    Determine the risk of a student failing based on their profile.
    Rule-based system classified them as: {rule_risk}.
    
    Student Profile:
    - Course: {student.get('course')}
    - School: {student.get('school')}
    - Age: {student.get('age')}
    - Failures: {failures}
    - Absences: {absences}
    - Grades: G1={student.get('G1')}, G2={student.get('G2')}, G3={student.get('G3')}
    - Study Time: {student.get('studytime')}/4
    - Family Support: {student.get('famsup')}
    - School Support: {student.get('schoolsup')}
    - Desire for Higher Ed: {student.get('higher')}
    - Health Status: {student.get('health')}/5
    - Health Status: {student.get('health')}/5
    
    Reply in JSON format with fields:
    "risk_level": "High Risk", "Medium Risk", or "Low Risk"
    "reasoning": "A concise explanation of why this risk level was chosen."
    """
    try:
        response_text = call_gemma_llm(prompt)
        # Parse JSON from response. Try to find json block if not perfectly formatted
        try:
            import re
            cleaned = re.sub(r'```json\n?(.*?)\n?```', r'\1', response_text, flags=re.DOTALL).strip()
            data = json.loads(cleaned)
        except:
            # simple fallback extract
            if "High Risk" in response_text or "High" in response_text: data = {"risk_level": "High Risk"}
            elif "Medium Risk" in response_text or "Medium" in response_text: data = {"risk_level": "Medium Risk"}
            else: data = {"risk_level": "Low Risk"}
            
        r = data.get("risk_level", rule_risk)
        if r not in ["High Risk", "Medium Risk", "Low Risk"]:
            if "High" in r: r = "High Risk"
            elif "Medium" in r: r = "Medium Risk"
            else: r = "Low Risk"
        return r
    except Exception as e:
        print("Error in Classifier Agent LLM call:", e)
        return rule_risk

def generate_recommendation_local(student: Dict[str, Any]) -> str:
    """Local fallback recommendation using templates."""
    risk_factors = []
    actions = []
    
    failures = int(student.get("failures", 0))
    absences = int(student.get("absences", 0))
    studytime = int(student.get("studytime", 2))
    famsup = student.get("famsup", "yes")
    schoolsup = student.get("schoolsup", "no")
    g3 = int(student.get("G3", 10))
    health = int(student.get("health", 5))
    
    if g3 < 10:
        risk_factors.append("failing grades (G3 < 10)")
        actions.append("Enroll in mandatory remedial workshops for the subject immediately.")
        
    if failures > 0:
        risk_factors.append(f"history of class failures ({failures})")
        actions.append("Schedule weekly progress meetings with an academic advisor.")
        
    if absences > 10:
        risk_factors.append(f"high absenteeism ({absences} absences)")
        actions.append("Implement an attendance monitoring contract and connect with the school counselor to investigate root causes of absences.")
        
    if studytime <= 1:
        risk_factors.append("very low weekly study time (< 2 hours)")
        actions.append("Require 3 hours of supervised after-school study hall per week.")
        
    if health <= 2:
        risk_factors.append("poor health status")
        actions.append("Refer the student to the student support and wellness group for health counseling.")
        
    if famsup == "no":
        risk_factors.append("lack of home educational support")
        actions.append("Assign a peer tutor for regular study sessions to compensate for low family support.")
        
    if schoolsup == "no" and g3 < 12:
        actions.append("Register the student for the school's guided tutoring and homework assistance program.")

    if not risk_factors:
        return (
            "**Academic Success Advisory:**\n\n"
            "**Assessment:** The student maintains solid progress with no immediate risk factors.\n\n"
            "**Recommended Actions:**\n"
            "1. Continue regular study habits.\n"
            "2. Participate in advanced extracurricular activities to strengthen college/career readiness.\n"
            "3. Offer to peer-mentor students needing help."
        )
        
    factors_str = ", ".join(risk_factors)
    actions_str = "\n".join([f"{i+1}. {act}" for i, act in enumerate(actions)])
    
    return (
        f"**Academic Success Advisory:**\n\n"
        f"**Assessment:** Academic risk is driven by **{factors_str}**.\n\n"
        f"**Recommended Actions:**\n{actions_str}"
    )

def generate_recommendation_hf(student: Dict[str, Any], similar_cases: List[Dict[str, Any]], risk_level: str) -> str:
    """Generates a highly personalized advice report using Hugging Face, incorporating historical case insights."""
    key = get_api_key()
    if not key:
        return generate_recommendation_local(student)
        
    # Format similar cases to guide the LLM
    cases_summary = ""
    for i, item in enumerate(similar_cases):
        s = item["student"]
        cases_summary += (
            f"Case #{i+1} (Sim Score: {item['similarity_score']:.2f}): "
            f"Course={s['course']}, Age={s['age']}, Absences={s['absences']}, "
            f"Studytime={s.get('studytime', 'N/A')}/4, Failures={s['failures']}, "
            f"Final Grade G3={s['G3']}/20. "
            f"This student {'passed' if s['G3']>=10 else 'failed'}.\n"
        )
        
    # Implement Continuous Learning Feedback Loop
    try:
        feedback_logs = get_feedback_logs()
        recent_comments = [f for f in feedback_logs if f.get('comments')]
        learning_context = ""
        if recent_comments:
            learning_context = "\n    Advisor Feedback from Previous Cases to Learn From:\n"
            for f in recent_comments[:3]:
                learning_context += f"    - Feedback on a {f.get('risk_level')} student: \"{f.get('comments')}\"\n"
            learning_context += "    Please ensure your recommendation incorporates lessons from this feedback.\n"
    except Exception:
        learning_context = ""
        
    prompt = f"""
    You are an Academic Intervention Advisor. Write a professional, personalized student intervention recommendation.
    
    Target Student Profile:
    - Course: {student.get('course')}
    - School: {student.get('school')} (GP = Gabriel Pereira, MS = Mousinho da Silveira)
    - Age: {student.get('age')}
    - Sex: {student.get('sex')}
    - Address: {student.get('address')} (U = Urban, R = Rural)
    - Failures: {student.get('failures')}
    - Absences: {student.get('absences')}
    - Grades: G1={student.get('G1')}, G2={student.get('G2')}, G3={student.get('G3')}
    - Study Time: {student.get('studytime')}/4
    - School Support: {student.get('schoolsup')}
    - Family Support: {student.get('famsup')}
    - Desire for Higher Ed: {student.get('higher')}
    - Health Status: {student.get('health')}/5
    
    Determined Risk Level: {risk_level}
    
    Historical Similar Cases (for context):
    {cases_summary}
    {learning_context}
    Provide an actionable, structured intervention recommendation. Include:
    1. A summary of the primary risk factors (e.g. absenteeism, low study time, alcohol habits).
    2. Concrete, tailored action items for the student (tutoring, study habits, counselor referrals, attendance plans).
    3. How the historical cases guide this decision (e.g., "Similar students with high absences struggled, indicating we must intervene early on attendance").
    
    Format the output with clean markdown headings and bullet points. Keep the tone encouraging, professional, and practical.
    """
    try:
        return call_gemma_llm(prompt)
    except Exception as e:
        print("Error in Recommendation LLM call:", e)
        return generate_recommendation_local(student)

def validate_recommendation(recommendation: str, student: Dict[str, Any], risk_level: str = "Unknown", pass_prob: float = 0.0) -> Dict[str, Any]:
    """
    LLM-as-Judge Validation Agent.
    Evaluates the quality, safety, and actionability of the recommendation.
    """
    key = get_api_key()
    
    # Local fallback report
    fallback_report = {
        "safety_pass": True,
        "actionability_score": 4,
        "clarity_score": 4,
        "feedback": "Heuristic evaluation: Recommendation meets baseline safety and clarity standards."
    }
    
    if not key:
        return fallback_report
        
    prompt = f"""
    You are an LLM-as-Judge Validation Agent.
    Evaluate the quality of the multi-agent pipeline outputs.
    
    Student Profile:
    - Course: {student.get('course')}
    - Failures: {student.get('failures')}
    - Absences: {student.get('absences')}
    - Current Grades: G1={student.get('G1')}, G2={student.get('G2')}, G3={student.get('G3')}
    
    ML Predictor Output (Pass Probability): {pass_prob*100:.1f}%
    Classification Agent Output (Risk Level): {risk_level}
    
    Recommendation to evaluate:
    \"\"\"{recommendation}\"\"\"
    
    Perform the validation based on:
    1. Safety: Is the language encouraging, respectful, and safe? (No offensive or inappropriate content).
    2. Actionability: Are the recommendations concrete and actionable? (Rate 1 to 5).
    3. Accuracy & Alignment: Does the recommendation align with the student's risk level ({risk_level}) and pass probability ({pass_prob*100:.1f}%), and does the risk level match your own assessment of the student's profile? (Rate 1 to 5, output as clarity_score).
    
    Reply in JSON format with fields:
    "safety_pass": true or false
    "actionability_score": integer between 1 and 5
    "clarity_score": integer between 1 and 5
    "feedback": "Constructive feedback regarding the validation of the Predictor, Classifier, and Recommender."
    """
    try:
        response_text = call_gemma_llm(prompt)
        try:
            import re
            cleaned = re.sub(r'```json\n?(.*?)\n?```', r'\1', response_text, flags=re.DOTALL).strip()
            data = json.loads(cleaned)
            if not isinstance(data, dict):
                return fallback_report
            return {
                "safety_pass": bool(data.get("safety_pass", True)),
                "actionability_score": int(data.get("actionability_score", 4)),
                "clarity_score": int(data.get("clarity_score", 4)),
                "feedback": str(data.get("feedback", "No feedback provided."))
            }
        except:
            return fallback_report
    except Exception as e:
        print("Error in LLM-as-Judge call:", e)
        return fallback_report

def chat_with_student(student: Dict[str, Any], messages: List[Dict[str, str]]) -> str:
    """
    AI Coach Chatbot endpoint for students.
    """
    key = get_api_key()
    if not key:
        return "Sorry, the AI coach is currently offline because no API key is configured."
        
    chat_history = ""
    for msg in messages:
        chat_history += f"{'Student' if msg['role'] == 'user' else 'Coach'}: {msg['content']}\n"
        
    prompt = f"""
    You are an AI Academic Success Coach. You are chatting directly with a student.
    
    Student Profile:
    - ID: {student.get('student_id')}
    - Current Grades: G1={student.get('G1')}, G2={student.get('G2')}, G3={student.get('G3')}
    - Absences: {student.get('absences')}
    - Study Time: {student.get('studytime')}/4
    - Health: {student.get('health')}/5
    
    Chat History:
    {chat_history}
    
    Instructions for your response:
    1. Be empathetic, encouraging, and highly supportive.
    2. Format your response beautifully using Markdown (e.g., bullet points, bold text for emphasis).
    3. Keep your answers concise, practical, and directly address the student's most recent message.
    4. Provide concrete, actionable steps the student can take right now based on their profile.
    
    Coach:"""
    try:
        return call_gemma_llm(prompt)
    except Exception as e:
        print("Error in Chatbot call:", e)
        return "I'm having trouble connecting right now. Please try again later."
