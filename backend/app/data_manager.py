import os
import pandas as pd
import numpy as np
import pickle
from typing import List, Dict, Any, Tuple
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import requests
import logging
logging.getLogger("faiss.loader").setLevel(logging.ERROR)
import faiss

# Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(os.path.dirname(BASE_DIR), "data")
CACHE_PATH = os.path.join(BASE_DIR, "embeddings_cache.pkl")

# Global state
students_data: List[Dict[str, Any]] = []
student_descriptions: List[str] = []
student_ids: List[str] = []

# TF-IDF
tfidf_vectorizer = TfidfVectorizer(stop_words='english')
tfidf_matrix = None

# Gemini embeddings cache
embeddings_cache: Dict[str, List[float]] = {}
faiss_index = None
EMBEDDING_DIM = 768

def get_api_key() -> str:
    """Helper to check env for api key."""
    # check os.environ or .env
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        # try reading from backend/.env if it exists
        env_path = os.path.join(BASE_DIR, ".env")
        if os.path.exists(env_path):
            with open(env_path, "r") as f:
                for line in f:
                    if line.startswith("GEMINI_API_KEY="):
                        key = line.split("=", 1)[1].strip()
                        os.environ["GEMINI_API_KEY"] = key
                        break
    return key

def generate_description(s: Dict[str, Any]) -> str:
    course_name = "Mathematics" if s.get('course', 'math') == 'math' else "Portuguese Language"
    school_name = "Gabriel Pereira" if s.get('school', 'GP') == 'GP' else "Mousinho da Silveira"
    sex_str = "female" if s.get('sex', 'F') == 'F' else "male"
    
    edu_levels = ["none", "primary education (4th grade)", "5th to 9th grade", "secondary education", "higher education"]
    medu = edu_levels[min(max(s.get('Medu', 0), 0), 4)]
    fedu = edu_levels[min(max(s.get('Fedu', 0), 0), 4)]
    
    travel = ["less than 15 minutes", "15 to 30 minutes", "30 minutes to 1 hour", "more than 1 hour"]
    traveltime = travel[min(max(s.get('traveltime', 1) - 1, 0), 3)]
    
    study = ["less than 2 hours", "2 to 5 hours", "5 to 10 hours", "more than 10 hours"]
    studytime = study[min(max(s.get('studytime', 1) - 1, 0), 3)]
    
    failures = s.get('failures', 0)
    
    sup = []
    if s.get('schoolsup') == 'yes': sup.append("extra educational support from school")
    if s.get('famsup') == 'yes': sup.append("educational support from family")
    if s.get('paid') == 'yes': sup.append("extra paid classes")
    if s.get('activities') == 'yes': sup.append("extra-curricular activities")
    support_str = ", ".join(sup) if sup else "no special support"
    
    internet = "has internet access" if s.get('internet') == 'yes' else "does not have internet access"
    
    health_states = ["very bad", "bad", "fair", "good", "very good"]
    health = health_states[min(max(s.get('health', 3) - 1, 0), 4)]
    
    absences = s.get('absences', 0)
    if absences == 0: abs_qual = "excellent attendance"
    elif absences <= 4: abs_qual = "very few absences"
    elif absences <= 10: abs_qual = "moderate absences"
    elif absences <= 15: abs_qual = "high absences"
    else: abs_qual = "severe chronic absenteeism"
    
    desc = (
        f"Student Case: A {s.get('age', 15)}-year old {sex_str} studying {course_name} at {school_name} high school. "
        f"Mother's education level: {medu}. Father's education level: {fedu}. "
        f"School travel time is {traveltime}, and weekly study time is {studytime} hours. "
        f"The student has {failures} past class failures. "
        f"Academic support details: {support_str}. "
        f"The student {internet} at home. "
        f"Current health status is {health}, with {abs_qual} ({absences} absences). "
        f"First period grade (G1): {s.get('G1', 0)}/20, second period grade (G2): {s.get('G2', 0)}/20, final grade (G3): {s.get('G3', 0)}/20."
    )
    return desc

def _init_faiss():
    global faiss_index, embeddings_cache
    if not embeddings_cache:
        return
    valid_embs = []
    valid_ids = []
    for i, s_id in enumerate(student_ids):
        if s_id in embeddings_cache:
            valid_embs.append(embeddings_cache[s_id])
            valid_ids.append(i)
    if valid_embs:
        embs_arr = np.array(valid_embs, dtype='float32')
        faiss.normalize_L2(embs_arr)
        index = faiss.IndexFlatIP(EMBEDDING_DIM)
        index_id = faiss.IndexIDMap(index)
        index_id.add_with_ids(embs_arr, np.array(valid_ids, dtype='int64'))
        faiss_index = index_id

def load_data():
    global students_data, student_descriptions, student_ids, tfidf_matrix, embeddings_cache, faiss_index
    
    # Check data files
    mat_path = os.path.join(DATA_DIR, "student-mat.csv")
    por_path = os.path.join(DATA_DIR, "student-por.csv")
    
    if not os.path.exists(mat_path) or not os.path.exists(por_path):
        raise FileNotFoundError(f"Dataset files missing in data directory. Checked {mat_path} and {por_path}")
        
    df_mat = pd.read_csv(mat_path, sep=';')
    df_mat['course'] = 'math'
    
    df_por = pd.read_csv(por_path, sep=';')
    df_por['course'] = 'portuguese'
    
    students_data = []
    student_descriptions = []
    student_ids = []
    
    # Ingest Math
    for idx, row in df_mat.iterrows():
        s_dict = row.to_dict()
        for key in ['address', 'famsize', 'Pstatus', 'Mjob', 'Fjob', 'reason', 'guardian', 'romantic']:
            s_dict.pop(key, None)
        s_dict['student_id'] = f"STU_MAT_{idx}"
        students_data.append(s_dict)
        desc = generate_description(s_dict)
        student_descriptions.append(desc)
        student_ids.append(s_dict['student_id'])
        
    # Ingest Portuguese
    for idx, row in df_por.iterrows():
        s_dict = row.to_dict()
        for key in ['address', 'famsize', 'Pstatus', 'Mjob', 'Fjob', 'reason', 'guardian', 'romantic']:
            s_dict.pop(key, None)
        s_dict['student_id'] = f"STU_POR_{idx}"
        students_data.append(s_dict)
        desc = generate_description(s_dict)
        student_descriptions.append(desc)
        student_ids.append(s_dict['student_id'])
        
    # Build TF-IDF indices
    tfidf_matrix = tfidf_vectorizer.fit_transform(student_descriptions)
    
    # Load Gemini embeddings cache if exists
    if os.path.exists(CACHE_PATH):
        try:
            with open(CACHE_PATH, "rb") as f:
                embeddings_cache = pickle.load(f)
        except Exception as e:
            print("Error loading embeddings cache:", e)
            embeddings_cache = {}
            
    _init_faiss()

def build_gemini_embeddings():
    """Generates embeddings using Gemini for all records and caches them."""
    key = get_api_key()
    if not key:
        return False
        
    global embeddings_cache
    from google import genai
    client = genai.Client(api_key=key)
    
    updated = False
    for i, s_id in enumerate(student_ids):
        if s_id not in embeddings_cache:
            desc = student_descriptions[i]
            try:
                # Generate embedding
                response = client.models.embed_content(
                    model='text-embedding-004',
                    contents=desc
                )
                embeddings_cache[s_id] = response.embeddings[0].values
                updated = True
            except Exception as e:
                print(f"Error generating embedding for {s_id}:", e)
                break  # stop on error to avoid API spamming
                
    if updated:
        try:
            with open(CACHE_PATH, "wb") as f:
                pickle.dump(embeddings_cache, f)
        except Exception as e:
            print("Failed to save embeddings cache:", e)
            
    if updated or faiss_index is None:
        _init_faiss()
            
    return True

def get_gemini_embedding(text: str) -> List[float]:
    key = get_api_key()
    if not key:
        return None
    from google import genai
    client = genai.Client(api_key=key)
    try:
        response = client.models.embed_content(
            model='text-embedding-004',
            contents=text
        )
        return response.embeddings[0].values
    except Exception as e:
        print("Error generating embedding:", e)
        return None

def search_students(
    query: str,
    course: str = None,
    min_grade: int = None,
    max_grade: int = None,
    max_absences: int = None,
    limit: int = 5
) -> Tuple[List[Dict[str, Any]], bool]:
    """
    Metadata-filtered hybrid search.
    If API Key is missing or embed fails, falls back 100% to TF-IDF.
    """
    key = get_api_key()
    use_semantic = False
    query_emb = None
    
    # Try fetching embedding
    if key:
        query_emb = get_gemini_embedding(query)
        if query_emb is not None:
            use_semantic = True
            # Build cache for new data if needed
            build_gemini_embeddings()
            
    # Calculate initial scores
    # Keyword/TF-IDF Scores
    query_tfidf = tfidf_vectorizer.transform([query])
    tfidf_sims = cosine_similarity(query_tfidf, tfidf_matrix).flatten()
    
    # Semantic Scores
    semantic_sims = np.zeros(len(student_ids))
    if use_semantic and faiss_index is not None:
        q_emb = np.array([query_emb], dtype='float32')
        faiss.normalize_L2(q_emb)
        k = faiss_index.ntotal
        if k > 0:
            distances, indices = faiss_index.search(q_emb, k)
            for dist, idx in zip(distances[0], indices[0]):
                if idx != -1:
                    semantic_sims[idx] = dist
                
    # Hybrid Score combination
    if use_semantic:
        hybrid_scores = 0.3 * tfidf_sims + 0.7 * semantic_sims
    else:
        hybrid_scores = tfidf_sims
        
    # Apply pre-filtering based on metadata
    results = []
    for idx, student in enumerate(students_data):
        # Course filter
        if course and student['course'] != course:
            continue
            
        # Grade filter (G3 is final grade)
        if min_grade is not None and student['G3'] < min_grade:
            continue
        if max_grade is not None and student['G3'] > max_grade:
            continue
            
        # Absences filter
        if max_absences is not None and student['absences'] > max_absences:
            continue
            
        results.append({
            "student": student,
            "similarity_score": float(hybrid_scores[idx]),
            "description": student_descriptions[idx],
            "idx": idx
        })
        
    # Sort results by similarity score descending
    results.sort(key=lambda x: x['similarity_score'], reverse=True)
    
    # Return top K
    return results[:limit], not use_semantic
