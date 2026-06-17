from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Literal

class StudentProfile(BaseModel):
    student_id: Optional[str] = None
    course: Literal["math", "portuguese"]
    school: Literal["GP", "MS"]
    sex: Literal["F", "M"]
    age: int = Field(..., ge=13, le=22)
    Medu: int = Field(..., ge=0, le=4)
    Fedu: int = Field(..., ge=0, le=4)
    traveltime: int = Field(..., ge=1, le=4)
    studytime: int = Field(..., ge=1, le=4)
    failures: int = Field(..., ge=0, le=4)
    schoolsup: Literal["yes", "no"]
    famsup: Literal["yes", "no"]
    paid: Literal["yes", "no"]
    activities: Literal["yes", "no"]
    nursery: Literal["yes", "no"]
    higher: Literal["yes", "no"]
    internet: Literal["yes", "no"]
    famrel: int = Field(..., ge=1, le=5)
    freetime: int = Field(..., ge=1, le=5)
    goout: int = Field(..., ge=1, le=5)
    health: int = Field(..., ge=1, le=5)
    absences: int = Field(..., ge=0, le=100)
    G1: int = Field(..., ge=0, le=20)
    G2: int = Field(..., ge=0, le=20)
    G3: int = Field(..., ge=0, le=20)

class StudentListResponse(BaseModel):
    student_id: str
    course: str
    age: int
    sex: str
    failures: int
    absences: int
    G1: int
    G2: int
    G3: int
    studytime: int
    schoolsup: str
    famsup: str
    health: int

class SearchQuery(BaseModel):
    bot_field: Optional[str] = Field(None)
    query: str = Field(..., max_length=2000)
    course: Optional[str] = None
    min_grade: Optional[int] = None
    max_grade: Optional[int] = None
    max_absences: Optional[int] = None
    limit: Optional[int] = Field(5, le=50)

class SearchResultItem(BaseModel):
    student: StudentListResponse
    similarity_score: float
    description: str

class SearchResponse(BaseModel):
    results: List[SearchResultItem]
    using_fallback: bool

class PredictionInput(BaseModel):
    bot_field: Optional[str] = Field(None)
    student_id: str = Field(..., max_length=255)

class FeatureExplanation(BaseModel):
    feature: str
    value: Any
    importance: float
    direction: str  # "risky" (increases risk) or "protective" (reduces risk)
    description: str

class PredictionResponse(BaseModel):
    pass_probability: float
    risk_level: str  # "High Risk", "Medium Risk", "Low Risk"
    explanations: List[FeatureExplanation]

class RecommendRequest(BaseModel):
    student_id: str = Field(..., max_length=255)
    similar_cases: List[SearchResultItem]

class JudgeReport(BaseModel):
    safety_pass: bool
    actionability_score: int  # 1-5
    clarity_score: int  # 1-5
    feedback: str

class RecommendResponse(BaseModel):
    intervention: str
    risk_level: str
    judge_report: JudgeReport
    using_fallback: bool

class FeedbackInput(BaseModel):
    bot_field: Optional[str] = Field(None)
    student_id: str = Field(..., max_length=255)
    course: Literal["math", "portuguese"]
    risk_level: Literal["Low Risk", "Medium Risk", "High Risk", "Unknown"]
    recommended_intervention: str = Field(..., max_length=5000)
    rating: Literal["thumbs_up", "thumbs_down"]
    comments: Optional[str] = Field(None, max_length=5000)

class SettingsInput(BaseModel):
    gemini_key: str = Field(..., max_length=255)

class FeedbackUpdate(BaseModel):
    bot_field: Optional[str] = Field(None)
    comments: str = Field(..., max_length=5000)

class FeedbackReplyUpdate(BaseModel):
    bot_field: Optional[str] = Field(None)
    reply: str = Field(..., max_length=5000)

class LoginRequest(BaseModel):
    bot_field: Optional[str] = Field(None)
    username: str = Field(..., max_length=255)
    password: str = Field(..., min_length=8, max_length=255)

class ChangePasswordRequest(BaseModel):
    bot_field: Optional[str] = Field(None)
    old_password: str = Field(..., max_length=255)
    new_password: str = Field(..., min_length=8, max_length=255)

class UserCreate(BaseModel):
    bot_field: Optional[str] = Field(None)
    username: str = Field(..., max_length=255)
    password: str = Field(..., min_length=8, max_length=255)
    role: Literal["admin", "student"]

class UserResponse(BaseModel):
    username: str
    role: str

class ChatMessage(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str = Field(..., max_length=10000)

class ChatRequest(BaseModel):
    bot_field: Optional[str] = Field(None)
    student_id: str = Field(..., max_length=255)
    messages: List[ChatMessage]

class ChatResponse(BaseModel):
    response: str
