/* eslint-disable @typescript-eslint/no-explicit-any */
import React, { useState, useEffect } from 'react';
import { useAuth } from './AuthContext';
import { 
  GraduationCap, Search, Sliders, Brain, MessageSquare, Settings, 
  ThumbsUp, ThumbsDown, ShieldAlert, Award, FileText, CheckCircle, AlertTriangle, RefreshCw, LogOut, Key, UserPlus
} from 'lucide-react';
import ReactMarkdown from 'react-markdown';

const API_BASE = import.meta.env.VITE_API_BASE_URL || `http://${window.location.hostname}:8000`;

// Type definitions matching backend models
interface Student {
  student_id: string;
  course: string;
  school: string;
  sex: string;
  age: number;
  Medu: number;
  Fedu: number;
  traveltime: number;
  studytime: number;
  failures: number;
  schoolsup: string;
  famsup: string;
  paid: string;
  activities: string;
  nursery: string;
  higher: string;
  internet: string;
  famrel: number;
  freetime: number;
  goout: number;
  health: number;
  absences: number;
  G1: number;
  G2: number;
  G3: number;
}

interface SearchResultItem {
  student: Student;
  similarity_score: number;
  description: string;
}

interface FeatureExplanation {
  feature: string;
  value: any;
  importance: number;
  direction: 'risky' | 'protective' | string;
  description: string;
}

interface PredictionResponse {
  pass_probability: number;
  risk_level: string;
  explanations: FeatureExplanation[];
}

interface JudgeReport {
  safety_pass: boolean;
  actionability_score: number;
  clarity_score: number;
  feedback: string;
}

interface RecommendResponse {
  intervention: string;
  risk_level: string;
  judge_report: JudgeReport;
  using_fallback: boolean;
}

interface FeedbackLog {
  id: number;
  student_id: string;
  course: string;
  risk_level: string;
  recommended_intervention: string;
  rating: string;
  comments: string;
  student_reply: string;
  timestamp: string;
}

export default function AdminDashboard({ onLogout }: { onLogout: () => void }) {
  const { user: tokenUser } = useAuth();
  const authHeaders = { "Content-Type": "application/json" };
  const fetchWithAuth = async (url: string, options: any = {}) => {
    const csrfToken = document.cookie.split('; ').find(row => row.startsWith('csrf_token='))?.split('=')[1];
    const finalHeaders = { 
      ...authHeaders, 
      ...(options.headers || {}),
      ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
    };
    let res = await fetch(url, { ...options, credentials: "include", headers: finalHeaders });
    if (res.status === 401 && !url.includes('/api/auth/login')) {
      const API_BASE = import.meta.env.VITE_API_BASE_URL || `http://${window.location.hostname}:8000`;
      const refreshRes = await fetch(`${API_BASE}/api/auth/refresh`, { method: 'POST', credentials: 'include' });
      if (refreshRes.ok) {
        res = await fetch(url, { ...options, credentials: "include", headers: finalHeaders });
      } else {
        window.dispatchEvent(new Event('auth-expired'));
      }
    }
    return res;
  };
  const [activeTab, setActiveTab] = useState<string>('overview');
  const [students, setStudents] = useState<any[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [botField, setBotField] = useState<string>('');
  const [stats, setStats] = useState<any>({ total: 0, math: 0, por: 0, highRisk: 0 });
  const [systemStatus, setSystemStatus] = useState<any>({ gemini_api_active: false, models_ready: false });
  
  // Search state
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [searchCourse, setSearchCourse] = useState<string>('');
  const [searchMinGrade, setSearchMinGrade] = useState<number | ''>('');
  const [searchMaxAbsences, setSearchMaxAbsences] = useState<number | ''>('');
  const [searchResults, setSearchResults] = useState<SearchResultItem[]>([]);
  const [usingFallbackSearch, setUsingFallbackSearch] = useState<boolean>(false);
  // Security and Users State
  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [pwdMsg, setPwdMsg] = useState('');
  
  const [usersList, setUsersList] = useState<any[]>([]);
  const [newUsername, setNewUsername] = useState('');
  const [newUserPassword, setNewUserPassword] = useState('');
  const [newUserRole, setNewUserRole] = useState('student');
  const [userMsg, setUserMsg] = useState('');
  
  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setPwdMsg('');
    try {
      const res = await fetchWithAuth(`${API_BASE}/api/auth/change-password`, {
        method: "POST",
        body: JSON.stringify({ old_password: oldPassword, new_password: newPassword, bot_field: botField })
      });
      const data = await res.json();
      if (res.ok) {
        setPwdMsg("Password updated successfully!");
        setOldPassword('');
        setNewPassword('');
      } else {
        setPwdMsg(`Error: ${data.detail}`);
      }
    } catch {
      setPwdMsg("Error changing password");
    }
  };

  const fetchUsers = async () => {
    try {
      const res = await fetchWithAuth(`${API_BASE}/api/users`);
      if (res.ok) {
        setUsersList(await res.json());
      }
    } catch {
      /* Error logged to server */
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setUserMsg('');
    try {
      const res = await fetchWithAuth(`${API_BASE}/api/users`, {
        method: "POST",
        body: JSON.stringify({ username: newUsername, password: newUserPassword, role: newUserRole, bot_field: botField })
      });
      const data = await res.json();
      if (res.ok) {
        setUserMsg("User created successfully!");
        setNewUsername('');
        setNewUserPassword('');
        fetchUsers();
      } else {
        setUserMsg(`Error: ${data.detail}`);
      }
    } catch {
      setUserMsg("Error creating user");
    }
  };

  const handleDeleteUser = async (username: string) => {
    if (!window.confirm(`Are you sure you want to delete user ${username}?`)) return;
    try {
      const res = await fetchWithAuth(`${API_BASE}/api/users/${username}`, { method: "DELETE" });
      if (res.ok) fetchUsers();
    } catch {
      /* Error logged to server */
    }
  };

  
  // Predictor state
  const [predProfile, setPredProfile] = useState<any>({
    course: 'math', school: 'GP', sex: 'F', age: 16,
    Medu: 4, Fedu: 3,
    traveltime: 1, studytime: 2, failures: 0, schoolsup: 'no', famsup: 'yes', paid: 'no',
    activities: 'yes', nursery: 'yes', higher: 'yes', internet: 'yes',
    famrel: 4, freetime: 3, goout: 2, health: 4, absences: 2, G1: 12, G2: 12
  });
  const [prediction, setPrediction] = useState<PredictionResponse | null>(null);
  
  // Agents Workbench state
  const [workbenchStudent, setWorkbenchStudent] = useState<Student | null>(null);
  const [workbenchSimilar, setWorkbenchSimilar] = useState<SearchResultItem[]>([]);
  const [recommendation, setRecommendation] = useState<RecommendResponse | null>(null);
  const [rating, setRating] = useState<'thumbs_up' | 'thumbs_down' | null>(null);
  const [feedbackComments, setFeedbackComments] = useState<string>('');
  const [feedbackStatus, setFeedbackStatus] = useState<string>('');

  // Settings State
  const [geminiKey, setGeminiKey] = useState<string>('');
  const [settingsMessage, setSettingsMessage] = useState<{ text: string; type: 'success' | 'error' | '' }>({ text: '', type: '' });
  
  // Feedback Log State
  const [feedbackLogs, setFeedbackLogs] = useState<FeedbackLog[]>([]);
  const [editingFeedbackId, setEditingFeedbackId] = useState<number | null>(null);
  const [editingComments, setEditingComments] = useState<string>('');
  const fetchSystemStatus = async () => {
    try {
      const res = await fetchWithAuth(`${API_BASE}/`);
      const data = await res.json();
      setSystemStatus(data);
    } catch {
      /* Error logged to server */
    }
  };

  const fetchStudents = async () => {
    setLoading(true);
    try {
      // Get a slice of students
      const res = await fetchWithAuth(`${API_BASE}/api/students?limit=50`);
      const data = await res.json();
      setStudents(data.data);
      
      // Fetch stats summary from api
      const totalRes = await fetchWithAuth(`${API_BASE}/api/students?limit=1200`);
      const totalData = await totalRes.json();
      const all: Student[] = totalData.data;
      
      let mathCount = 0;
      let porCount = 0;
      let hrCount = 0;
      
      all.forEach((s) => {
        if (s.course === 'math') mathCount++;
        else porCount++;
        
        // Count high risk based on rule
        const score = (s.G3 < 10 ? 3 : 0) + (s.failures >= 2 ? 3 : 0) + (s.absences > 15 ? 2 : 0);
        if (score >= 4) hrCount++;
      });
      
      setStats({
        total: all.length,
        math: mathCount,
        por: porCount,
        highRisk: hrCount
      });
    } catch {
      /* Error logged to server */
    } finally {
      setLoading(false);
    }
  };

  const fetchFeedbackLogs = async () => {
    try {
      const res = await fetchWithAuth(`${API_BASE}/api/feedback`);
      const data = await res.json();
      setFeedbackLogs(data);
    } catch {
      /* Error logged to server */
    }
  };


  // Fetch init stats and configuration status
  useEffect(() => {
    fetchSystemStatus();
    fetchStudents();
    fetchFeedbackLogs();
  }, []);

  const handleDeleteFeedback = async (id: string) => {
    if (!window.confirm('Are you sure you want to delete this feedback?')) return;
    setLoading(true);
    try {
      await fetchWithAuth(`${API_BASE}/api/feedback/${id}`, { method: 'DELETE' });
      fetchFeedbackLogs();
    } catch {
      /* Error logged to server */
    } finally {
      setLoading(false);
    }
  };

  const handleUpdateFeedback = async (id: string) => {
    setLoading(true);
    try {
      await fetchWithAuth(`${API_BASE}/api/feedback/${id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ comments: editingComments, bot_field: botField })
      });
      setEditingFeedbackId(null);
      fetchFeedbackLogs();
    } catch {
      /* Error logged to server */
    } finally {
      setLoading(false);
    }
  };

  const handleSearch = async (e?: React.FormEvent, overrideParams?: any) => {
    if (e) e.preventDefault();
    setLoading(true);
    try {
      const q = overrideParams?.query !== undefined ? overrideParams.query : (searchQuery || "student needing support");
      const c = overrideParams?.course !== undefined ? overrideParams.course : (searchCourse || null);
      const mg = overrideParams?.min_grade !== undefined ? overrideParams.min_grade : (searchMinGrade !== '' ? Number(searchMinGrade) : null);
      const ma = overrideParams?.max_absences !== undefined ? overrideParams.max_absences : (searchMaxAbsences !== '' ? Number(searchMaxAbsences) : null);

      const res = await fetchWithAuth(`${API_BASE}/api/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: q,
          course: c,
          min_grade: mg,
          max_absences: ma,
          limit: 6,
          bot_field: botField
        })
      });
      const data = await res.json();
      setSearchResults(data.results);
      setUsingFallbackSearch(data.using_fallback);
    } catch {
      /* Error logged to server */
    } finally {
      setLoading(false);
    }
  };

  const handlePredict = async () => {
    setLoading(true);
    try {
      // Trigger Prediction (securely sending only student_id)
      const res = await fetchWithAuth(`${API_BASE}/api/predict`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ student_id: predProfile.student_id })
      });
      const data = await res.json();
      setPrediction(data);
    } catch {
      /* Error logged to server */
    } finally {
      setLoading(false);
    }
  };

  const loadStudentToPredict = (student: Student) => {
    setPredProfile({ ...student });
    setActiveTab('predict');
    setPrediction(null);
  };

  const loadStudentToWorkbench = async (student: Student) => {
    setLoading(true);
    setRecommendation(null);
    setRating(null);
    setFeedbackComments('');
    setFeedbackStatus('');
    setWorkbenchStudent(student);
    setActiveTab('agents');
    
    // First retrieve similar cases for RAG context
    try {
      const searchRes = await fetchWithAuth(`${API_BASE}/api/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: `Student with age ${student.age}, failures ${student.failures}, absences ${student.absences}, course ${student.course}`,
          course: student.course,
          limit: 3
        })
      });
      const searchData = await searchRes.json();
      setWorkbenchSimilar(searchData.results);
      
      // Trigger Agents advisory workflow
      const recommendRes = await fetchWithAuth(`${API_BASE}/api/recommend`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          student_id: student.student_id,
          similar_cases: searchData.results
        })
      });
      if (!recommendRes.ok) {
        throw new Error(`Backend returned error ${recommendRes.status}`);
      }
      const recommendData = await recommendRes.json();
      setRecommendation(recommendData);
    } catch {
      /* Error logged to server */
      // Safe fallback
      setRecommendation({
        intervention: "An error occurred while generating the recommendation. Please try again or check backend logs.",
        risk_level: "Unknown",
        judge_report: { safety_pass: false, actionability_score: 0, clarity_score: 0, feedback: "Error during pipeline execution." },
        using_fallback: true
      });
    } finally {
      setLoading(false);
    }
  };

  const submitAdvisorFeedback = async () => {
    if (!workbenchStudent || !recommendation) return;
    if (!rating) {
      setFeedbackStatus('Error: Please select a rating (Thumbs Up or Down).');
      return;
    }
    setLoading(true);
    try {
      const res = await fetchWithAuth(`${API_BASE}/api/feedback`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          student_id: workbenchStudent.student_id,
          course: workbenchStudent.course,
          risk_level: recommendation.risk_level,
          recommended_intervention: recommendation.intervention,
          rating: rating,
          comments: feedbackComments
        })
      });
      const data = await res.json();
      if (res.ok && data.status === 'success') {
        setFeedbackStatus('Feedback submitted successfully!');
        fetchFeedbackLogs();
      } else {
        const errorDetail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
        setFeedbackStatus(`Error: ${errorDetail}`);
      }
    } catch (err: any) {
      setFeedbackStatus(`Error: ${err.message || err}`);
    } finally {
      setLoading(false);
    }
  };

  const saveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!geminiKey) return;
    setLoading(true);
    setSettingsMessage({ text: '', type: '' });
    try {
      const res = await fetchWithAuth(`${API_BASE}/api/settings`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ gemini_key: geminiKey, bot_field: botField })
      });
      const data = await res.json();
      if (res.ok) {
        setSettingsMessage({ text: data.message, type: 'success' });
        setGeminiKey('');
        fetchSystemStatus();
      } else {
        setSettingsMessage({ text: data.detail || 'Validation failed', type: 'error' });
      }
    } catch {
      setSettingsMessage({ text: 'Failed to update settings. Make sure backend is running.', type: 'error' });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="dashboard-grid">
      {/* Sidebar Navigation */}
      <aside className="sidebar">
        <div className="sidebar-brand">
          <GraduationCap size={28} className="text-primary" />
          <span>Success Assistant</span>
        </div>
        
        <nav className="sidebar-menu">
          <li 
            className={`sidebar-item ${activeTab === 'overview' ? 'active' : ''}`}
            onClick={() => setActiveTab('overview')}
          >
            <Award size={18} />
            Overview
          </li>
          <li 
            className={`sidebar-item ${activeTab === 'search' ? 'active' : ''}`}
            onClick={() => { setActiveTab('search'); }}
          >
            <Search size={18} />
            Search & RAG
          </li>
          <li 
            className={`sidebar-item ${activeTab === 'predict' ? 'active' : ''}`}
            onClick={() => { setActiveTab('predict'); setPrediction(null); }}
          >
            <Sliders size={18} />
            Risk Predictor
          </li>
          <li 
            className={`sidebar-item ${activeTab === 'agents' ? 'active' : ''}`}
            onClick={() => setActiveTab('agents')}
          >
            <Brain size={18} />
            Advisor Workbench
          </li>
          <li 
            className={`sidebar-item ${activeTab === 'feedback' ? 'active' : ''}`}
            onClick={() => { setActiveTab('feedback'); fetchFeedbackLogs(); }}
          >
            <MessageSquare size={18} />
            Feedback Hub
          </li>
          <li 
            className={`sidebar-item ${activeTab === 'users' ? 'active' : ''}`}
            onClick={() => { setActiveTab('users'); fetchUsers(); }}
          >
            <UserPlus size={18} />
            User Management
          </li>
          <li 
            className={`sidebar-item ${activeTab === 'security' ? 'active' : ''}`}
            onClick={() => setActiveTab('security')}
          >
            <Key size={18} />
            Security Settings
          </li>
          <li className="sidebar-item" onClick={onLogout} style={{ marginTop: 'auto', color: 'var(--danger)' }}>
            <LogOut size={18} /> Logout
          </li>
        </nav>
      </aside>

      {/* Main Content Area */}
      <main className="main-content">
        
        {/* Banner for local fallback warnings */}
        {!systemStatus.gemini_api_active && (
          <div className="glass-panel animate-fade-in" style={{ padding: '16px 24px', borderLeft: '4px solid var(--warning)', marginBottom: '24px', display: 'flex', alignItems: 'center', gap: '16px' }}>
            <AlertTriangle className="text-warning" size={24} style={{ flexShrink: 0 }} />
            <div>
              <h4 style={{ color: 'var(--warning)', margin: 0, fontSize: '14px' }}>Local Fallback Active</h4>
              <p style={{ color: 'var(--text-secondary)', margin: 0, fontSize: '13px' }}>
                Gemini API key is not configured. The system is operating in offline mode using local TF-IDF matching and template interventions. 
                Insert your key in the <strong>Settings</strong> tab to unlock full RAG, LLM classification, and Explainable AI.
              </p>
            </div>
          </div>
        )}

        {/* LOADING INDICATOR OVERLAY */}
        {loading && (
          <div style={{ position: 'fixed', top: '24px', right: '24px', zIndex: 1000 }} className="glass-panel">
            <div style={{ padding: '12px 18px', display: 'flex', alignItems: 'center', gap: '10px' }}>
              <RefreshCw className="animate-spin text-primary" size={18} />
              <span style={{ fontSize: '13px', fontWeight: 500 }}>Processing Request...</span>
            </div>
          </div>
        )}

        {/* OVERVIEW TAB */}
        {activeTab === 'overview' && (
          <div className="animate-fade-in">
            <header style={{ marginBottom: '36px' }}>
              <h1 style={{ fontSize: '32px', marginBottom: '8px' }}>Dashboard Overview</h1>
              <p style={{ color: 'var(--text-secondary)' }}>Academic advising success rates and case prioritization metrics.</p>
            </header>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '20px', marginBottom: '40px' }}>
              <div className="glass-panel" style={{ padding: '24px' }}>
                <span style={{ color: 'var(--text-secondary)', fontSize: '14px', fontWeight: 500 }}>Total Students Enrolled</span>
                <h2 style={{ fontSize: '36px', marginTop: '8px', color: '#fff' }}>{stats.total}</h2>
                <div style={{ marginTop: '12px', display: 'flex', gap: '10px' }}>
                  <span className="badge badge-math">Math: {stats.math}</span>
                  <span className="badge badge-por">Por: {stats.por}</span>
                </div>
              </div>
              <div className="glass-panel" style={{ padding: '24px' }}>
                <span style={{ color: 'var(--text-secondary)', fontSize: '14px', fontWeight: 500 }}>High-Risk Priority Cases</span>
                <h2 style={{ fontSize: '36px', marginTop: '8px', color: 'var(--danger)' }}>{stats.highRisk}</h2>
                <p style={{ color: 'var(--text-muted)', fontSize: '12px', marginTop: '12px' }}>Based on fail records & failures</p>
              </div>
              <div className="glass-panel" style={{ padding: '24px' }}>
                <span style={{ color: 'var(--text-secondary)', fontSize: '14px', fontWeight: 500 }}>Advisor Feedbacks Registered</span>
                <h2 style={{ fontSize: '36px', marginTop: '8px', color: 'var(--success)' }}>{feedbackLogs.length}</h2>
                <p style={{ color: 'var(--text-muted)', fontSize: '12px', marginTop: '12px' }}>Used for continuous loop learning</p>
              </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '3fr 2fr', gap: '24px' }}>
              <div className="glass-panel" style={{ padding: '24px' }}>
                <h3 style={{ marginBottom: '20px' }}>Urgent Academic Intervention List</h3>
                <div style={{ overflowX: 'auto' }}>
                  <table className="glass-table">
                    <thead>
                      <tr>
                        <th>ID</th>
                        <th>Course</th>
                        <th>Absences</th>
                        <th>Failures</th>
                        <th>G3 Grade</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {students.map(s => ({
                        ...s,
                        riskScore: (s.G3 < 10 ? 3 : 0) + (s.failures >= 2 ? 3 : 0) + (s.absences > 15 ? 2 : 0)
                      }))
                      .filter(s => s.riskScore >= 4)
                      .sort((a, b) => b.riskScore - a.riskScore)
                      .slice(0, 8).map((s) => {
                        const isHighRisk = true;
                        return (
                          <tr key={s.student_id}>
                            <td>
                              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                                <span style={{ width: '8px', height: '8px', borderRadius: '50%', background: isHighRisk ? 'var(--danger)' : 'var(--success)' }} />
                                <code style={{ color: 'var(--primary)' }}>{s.student_id}</code>
                              </div>
                            </td>
                            <td>
                              <span className={`badge ${s.course === 'math' ? 'badge-math' : 'badge-por'}`}>
                                {s.course.toUpperCase()}
                              </span>
                            </td>
                            <td>{s.absences}</td>
                            <td>{s.failures}</td>
                            <td style={{ fontWeight: 600 }}>{s.G3}/20</td>
                            <td>
                              <button 
                                className="glass-btn glass-btn-secondary" 
                                style={{ padding: '6px 12px', fontSize: '12px' }}
                                onClick={() => loadStudentToWorkbench(s)}
                              >
                                Advise
                              </button>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="glass-panel" style={{ padding: '24px' }}>
                <h3 style={{ marginBottom: '20px' }}>Risk Priority Quick Checklist</h3>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                  <div 
                    className="glass-card" 
                    style={{ display: 'flex', alignItems: 'flex-start', gap: '14px', cursor: 'pointer' }}
                    onClick={() => {
                      const q = 'student with failing grades needs learning plan';
                      setSearchQuery(q);
                      setSearchMinGrade('');
                      setSearchMaxAbsences('');
                      setSearchCourse('');
                      setActiveTab('search');
                      handleSearch(undefined, { query: q, min_grade: null, max_absences: null, course: null });
                    }}
                  >
                    <ShieldAlert className="text-danger" size={24} style={{ flexShrink: 0, marginTop: '2px' }} />
                    <div>
                      <h4 style={{ fontSize: '15px', marginBottom: '4px' }}>Failing Grade Interventions</h4>
                      <p style={{ color: 'var(--text-secondary)', fontSize: '13px' }}>
                        Provide learning plans to students with G3 final scores under 10.
                      </p>
                    </div>
                  </div>
                  <div 
                    className="glass-card" 
                    style={{ display: 'flex', alignItems: 'flex-start', gap: '14px', cursor: 'pointer' }}
                    onClick={() => {
                      const q = 'student with high chronic absenteeism';
                      setSearchQuery(q);
                      setSearchMinGrade('');
                      setSearchMaxAbsences('');
                      setSearchCourse('');
                      setActiveTab('search');
                      handleSearch(undefined, { query: q, min_grade: null, max_absences: null, course: null });
                    }}
                  >
                    <AlertTriangle className="text-warning" size={24} style={{ flexShrink: 0, marginTop: '2px' }} />
                    <div>
                      <h4 style={{ fontSize: '15px', marginBottom: '4px' }}>Chronic Absenteeism Tracker</h4>
                      <p style={{ color: 'var(--text-secondary)', fontSize: '13px' }}>
                        Identify students with school absences exceeding 12 classes to deploy attendance support contract.
                      </p>
                    </div>
                  </div>
                  <div 
                    className="glass-card" 
                    style={{ display: 'flex', alignItems: 'flex-start', gap: '14px', cursor: 'pointer' }}
                    onClick={() => {
                      setActiveTab('feedback');
                      fetchFeedbackLogs();
                    }}
                  >
                    <Brain className="text-primary" size={24} style={{ flexShrink: 0, marginTop: '2px' }} />
                    <div>
                      <h4 style={{ fontSize: '15px', marginBottom: '4px' }}>Advisory Feedback Alignment</h4>
                      <p style={{ color: 'var(--text-secondary)', fontSize: '13px' }}>
                        Ensure all recommended intervention reviews are finalized with LLM-as-Judge validation criteria.
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* SEARCH & RAG TAB */}
        {activeTab === 'search' && (
          <div className="animate-fade-in">
            <header style={{ marginBottom: '36px' }}>
              <h1 style={{ fontSize: '32px', marginBottom: '8px' }}>Student Search & Case Matching</h1>
              <p style={{ color: 'var(--text-secondary)' }}>Semantic RAG matching to find historical student cases and interventions.</p>
            </header>

            <form onSubmit={handleSearch} className="glass-panel" style={{ padding: '24px', marginBottom: '32px' }}>
              <input type="text" style={{ display: 'none' }} tabIndex={-1} autoComplete="off" value={botField} onChange={e => setBotField(e.target.value)} />
              <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr 1fr 120px', gap: '16px', alignItems: 'end' }}>
                <div>
                  <label style={{ display: 'block', fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '8px' }}>Semantic search query</label>
                  <input 
                    type="text" 
                    placeholder="e.g. high failures, low study time, needs tutoring support"
                    className="glass-input"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                  />
                </div>
                <div>
                  <label style={{ display: 'block', fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '8px' }}>Course filter</label>
                  <select 
                    className="glass-input glass-select"
                    value={searchCourse}
                    onChange={(e) => setSearchCourse(e.target.value)}
                  >
                    <option value="">All Subjects</option>
                    <option value="math">Math</option>
                    <option value="portuguese">Portuguese</option>
                  </select>
                </div>
                <div>
                  <label style={{ display: 'block', fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '8px' }}>Min Grade (G3)</label>
                  <input 
                    type="number" 
                    placeholder="0"
                    className="glass-input"
                    value={searchMinGrade}
                    onChange={(e) => setSearchMinGrade(e.target.value !== '' ? Number(e.target.value) : '')}
                  />
                </div>
                <div>
                  <label style={{ display: 'block', fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '8px' }}>Max Absences</label>
                  <input 
                    type="number" 
                    placeholder="e.g. 10"
                    className="glass-input"
                    value={searchMaxAbsences}
                    onChange={(e) => setSearchMaxAbsences(e.target.value !== '' ? Number(e.target.value) : '')}
                  />
                </div>
                <button type="submit" className="glass-btn" style={{ height: '46px' }}>
                  <Search size={16} /> Search
                </button>
              </div>
            </form>

            {/* Results Grid */}
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
                <h3>Matching Historical Profiles</h3>
                {searchResults.length > 0 && (
                  <span style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>
                    Mode: {usingFallbackSearch ? 'Keyword Match' : 'Semantic RAG Search'}
                  </span>
                )}
              </div>

              {searchResults.length === 0 ? (
                <div className="glass-panel" style={{ padding: '60px', textAlign: 'center' }}>
                  <FileText size={48} className="text-muted" style={{ marginBottom: '16px' }} />
                  <p style={{ color: 'var(--text-secondary)' }}>Execute a search query above to retrieve matching student cases.</p>
                </div>
              ) : (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))', gap: '24px' }}>
                  {searchResults.map((item) => (
                    <div key={item.student.student_id} className="glass-panel" style={{ padding: '24px', display: 'flex', flexDirection: 'column' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '14px' }}>
                        <div>
                          <span className={`badge ${item.student.course === 'math' ? 'badge-math' : 'badge-por'}`} style={{ marginRight: '8px' }}>
                            {item.student.course.toUpperCase()}
                          </span>
                          <span className="badge" style={{ background: 'rgba(255,255,255,0.05)', color: '#fff' }}>Age {item.student.age}</span>
                        </div>
                        <span style={{ fontSize: '13px', fontWeight: 600, color: 'var(--primary)' }}>
                          {(item.similarity_score * 100).toFixed(0)}% match
                        </span>
                      </div>
                      
                      <h4 style={{ color: '#fff', fontSize: '16px', marginBottom: '8px' }}>Student Case {item.student.student_id}</h4>
                      <p style={{ color: 'var(--text-secondary)', fontSize: '13px', lineHeight: 1.4, flexGrow: 1, marginBottom: '20px' }}>
                        {item.description.slice(0, 160)}...
                      </p>

                      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '10px', padding: '10px 0', borderTop: '1px solid rgba(255,255,255,0.05)', borderBottom: '1px solid rgba(255,255,255,0.05)', marginBottom: '20px', fontSize: '12px', color: 'var(--text-secondary)' }}>
                        <div>
                          <strong>Failures:</strong> {item.student.failures}
                        </div>
                        <div>
                          <strong>Absences:</strong> {item.student.absences}
                        </div>
                        <div>
                          <strong>Final G3:</strong> {item.student.G3}/20
                        </div>
                      </div>

                      <div style={{ display: 'flex', gap: '10px' }}>
                        <button 
                          className="glass-btn glass-btn-secondary" 
                          style={{ flexGrow: 1, padding: '8px' }}
                          onClick={() => loadStudentToPredict(item.student)}
                        >
                          Predict Risk
                        </button>
                        <button 
                          className="glass-btn" 
                          style={{ flexGrow: 1, padding: '8px' }}
                          onClick={() => loadStudentToWorkbench(item.student)}
                        >
                          Advisory Agents
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* RISK PREDICTOR & EXPLAINABLE AI */}
        {activeTab === 'predict' && (
          <div className="animate-fade-in">
            <header style={{ marginBottom: '36px' }}>
              <h1 style={{ fontSize: '32px', marginBottom: '8px' }}>Academic Risk Predictor (Explainable AI)</h1>
              <p style={{ color: 'var(--text-secondary)' }}>Predict success using Random Forest classifier and view local feature contributions.</p>
            </header>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '32px' }}>
              {/* Form Inputs */}
              <div className="glass-panel" style={{ padding: '28px' }}>
                <h3 style={{ marginBottom: '20px', borderBottom: '1px solid var(--panel-border)', paddingBottom: '12px' }}>Student Profile Factors</h3>
                
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px', marginBottom: '16px' }}>
                  <div>
                    <label style={{ display: 'block', fontSize: '11px', color: 'var(--text-secondary)', marginBottom: '6px' }}>Course</label>
                    <select className="glass-input glass-select" value={predProfile.course} onChange={(e) => setPredProfile({...predProfile, course: e.target.value})}>
                      <option value="math">Math</option>
                      <option value="portuguese">Portuguese</option>
                    </select>
                  </div>
                  <div>
                    <label style={{ display: 'block', fontSize: '11px', color: 'var(--text-secondary)', marginBottom: '6px' }}>School</label>
                    <select className="glass-input glass-select" value={predProfile.school} onChange={(e) => setPredProfile({...predProfile, school: e.target.value})}>
                      <option value="GP">Gabriel Pereira</option>
                      <option value="MS">Mousinho da Silveira</option>
                    </select>
                  </div>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '16px', marginBottom: '16px' }}>
                  <div>
                    <label style={{ display: 'block', fontSize: '11px', color: 'var(--text-secondary)', marginBottom: '6px' }}>Sex</label>
                    <select className="glass-input glass-select" value={predProfile.sex} onChange={(e) => setPredProfile({...predProfile, sex: e.target.value})}>
                      <option value="F">Female</option>
                      <option value="M">Male</option>
                    </select>
                  </div>
                  <div>
                    <label style={{ display: 'block', fontSize: '11px', color: 'var(--text-secondary)', marginBottom: '6px' }}>Age</label>
                    <input type="number" min="15" max="22" className="glass-input" value={predProfile.age} onChange={(e) => setPredProfile({...predProfile, age: Number(e.target.value)})} />
                  </div>
                </div>

                <h4 style={{ fontSize: '14px', margin: '24px 0 12px 0', color: 'var(--primary)' }}>Academic Performance & Behavior</h4>

                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '16px', marginBottom: '16px' }}>
                  <div>
                    <label style={{ display: 'block', fontSize: '11px', color: 'var(--text-secondary)', marginBottom: '6px' }}>Past Failures</label>
                    <input type="number" min="0" max="4" className="glass-input" value={predProfile.failures} onChange={(e) => setPredProfile({...predProfile, failures: Number(e.target.value)})} />
                  </div>
                  <div>
                    <label style={{ display: 'block', fontSize: '11px', color: 'var(--text-secondary)', marginBottom: '6px' }}>Absences</label>
                    <input type="number" min="0" max="93" className="glass-input" value={predProfile.absences} onChange={(e) => setPredProfile({...predProfile, absences: Number(e.target.value)})} />
                  </div>
                  <div>
                    <label style={{ display: 'block', fontSize: '11px', color: 'var(--text-secondary)', marginBottom: '6px' }}>Study Time</label>
                    <select className="glass-input glass-select" value={predProfile.studytime} onChange={(e) => setPredProfile({...predProfile, studytime: Number(e.target.value)})}>
                      <option value={1}>&lt;2 hours</option>
                      <option value={2}>2-5 hours</option>
                      <option value={3}>5-10 hours</option>
                      <option value={4}>&gt;10 hours</option>
                    </select>
                  </div>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px', marginBottom: '16px' }}>
                  <div>
                    <label style={{ display: 'block', fontSize: '11px', color: 'var(--text-secondary)', marginBottom: '6px' }}>G1 Midterm</label>
                    <input type="number" min="0" max="20" placeholder="e.g. 10" className="glass-input" value={predProfile.G1} onChange={(e) => {
                      let val = e.target.value !== '' ? Number(e.target.value) : undefined;
                      if (val !== undefined) { val = Math.max(0, Math.min(20, val)); }
                      setPredProfile({...predProfile, G1: val});
                    }} />
                  </div>
                  <div>
                    <label style={{ display: 'block', fontSize: '11px', color: 'var(--text-secondary)', marginBottom: '6px' }}>G2 Midterm</label>
                    <input type="number" min="0" max="20" placeholder="e.g. 10" className="glass-input" value={predProfile.G2} onChange={(e) => {
                      let val = e.target.value !== '' ? Number(e.target.value) : undefined;
                      if (val !== undefined) { val = Math.max(0, Math.min(20, val)); }
                      setPredProfile({...predProfile, G2: val});
                    }} />
                  </div>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px', marginBottom: '24px' }}>
                  <div>
                    <label style={{ display: 'block', fontSize: '11px', color: 'var(--text-secondary)', marginBottom: '6px' }}>Health Status</label>
                    <select className="glass-input glass-select" value={predProfile.health} onChange={(e) => setPredProfile({...predProfile, health: Number(e.target.value)})}>
                      <option value={1}>Very Bad</option>
                      <option value={2}>Bad</option>
                      <option value={3}>Fair</option>
                      <option value={4}>Good</option>
                      <option value={5}>Very Good</option>
                    </select>
                  </div>
                  <div>
                    <label style={{ display: 'block', fontSize: '11px', color: 'var(--text-secondary)', marginBottom: '6px' }}>Higher Ed Ambition</label>
                    <select className="glass-input glass-select" value={predProfile.higher} onChange={(e) => setPredProfile({...predProfile, higher: e.target.value})}>
                      <option value="yes">Yes</option>
                      <option value="no">No</option>
                    </select>
                  </div>
                </div>

                <button className="glass-btn" style={{ width: '100%' }} onClick={handlePredict}>
                  Calculate Risk Metrics
                </button>
              </div>

              {/* Prediction Display */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
                {prediction ? (
                  <div className="glass-panel animate-fade-in" style={{ padding: '28px', flexGrow: 1 }}>
                    <h3 style={{ marginBottom: '24px' }}>Prediction Report</h3>
                    
                    {/* Ring Chart Metric */}
                    <div style={{ display: 'flex', alignItems: 'center', gap: '24px', marginBottom: '32px' }}>
                      <div style={{ position: 'relative', width: '100px', height: '100px', borderRadius: '50%', background: `conic-gradient(var(--primary) ${prediction.pass_probability * 360}deg, rgba(255,255,255,0.05) 0deg)`, display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
                        <div style={{ position: 'absolute', width: '82px', height: '82px', borderRadius: '50%', background: '#111425', display: 'flex', alignItems: 'center', justifyContent: 'center', flexDirection: 'column' }}>
                          <span style={{ fontSize: '20px', fontWeight: 800 }}>{(prediction.pass_probability * 100).toFixed(0)}%</span>
                          <span style={{ fontSize: '9px', color: 'var(--text-secondary)', fontWeight: 600 }}>PASS PROB</span>
                        </div>
                      </div>
                      <div>
                        <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
                          <span className={`badge ${prediction.risk_level === 'High Risk' ? 'badge-high' : (prediction.risk_level === 'Medium Risk' ? 'badge-medium' : 'badge-low')}`}>
                            {prediction.risk_level}
                          </span>
                        </div>
                      </div>
                    </div>

                    {/* Local Explanations */}
                    <h4 style={{ fontSize: '14px', marginBottom: '16px' }}>Feature Contributions (Explainable AI)</h4>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                      {prediction.explanations.map((exp) => (
                        <div 
                          key={exp.feature} 
                          className="glass-card" 
                          style={{ 
                            display: 'flex', 
                            gap: '12px', 
                            padding: '12px 16px',
                            borderLeft: `3px solid ${exp.direction === 'risky' ? 'var(--danger)' : 'var(--success)'}`
                          }}
                        >
                          <div style={{ flexGrow: 1 }}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '4px' }}>
                              <strong style={{ fontSize: '13px', textTransform: 'capitalize' }}>
                                {exp.feature}
                              </strong>
                              <span style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>
                                Impact: {(exp.importance * 100).toFixed(1)}%
                              </span>
                            </div>
                            <p style={{ color: 'var(--text-secondary)', fontSize: '12px', margin: 0 }}>
                              {exp.description}
                            </p>
                          </div>
                        </div>
                      ))}
                    </div>

                    <div style={{ marginTop: '24px' }}>
                      <button 
                        className="glass-btn glass-btn-secondary" 
                        style={{ width: '100%' }}
                        onClick={() => {
                          const mockStudent: Student = { 
                            ...predProfile, 
                            student_id: 'SIMULATED'
                          };
                          loadStudentToWorkbench(mockStudent);
                        }}
                      >
                        Send to Advisor Workbench
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="glass-panel" style={{ padding: '60px', textAlign: 'center', flexGrow: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: 'center' }}>
                    <Sliders size={48} className="text-muted" style={{ marginBottom: '16px' }} />
                    <h3>Awaiting Calculations</h3>
                    <p style={{ color: 'var(--text-secondary)', maxWidth: '300px', marginTop: '8px' }}>
                      Adjust the student parameters in the left panel and click "Calculate Risk Metrics" to analyze predictions.
                    </p>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* ADVISOR WORKBENCH (MULTI-AGENT PIPELINE) */}
        {activeTab === 'agents' && (
          <div className="animate-fade-in">
            <header style={{ marginBottom: '36px' }}>
              <h1 style={{ fontSize: '32px', marginBottom: '8px' }}>Advisory Agents Workbench</h1>
              <p style={{ color: 'var(--text-secondary)' }}>Multi-agent workflow comprising Classification, RAG Context Recommendation, and LLM Judge Validation.</p>
            </header>

            {workbenchStudent ? (
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '32px' }}>
                
                {/* Student Profile Snapshot & similar cases */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
                  <div className="glass-panel" style={{ padding: '24px' }}>
                    <h3 style={{ marginBottom: '16px' }}>Target Student Profile</h3>
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '14px', fontSize: '13px' }}>
                      <div><strong style={{ color: 'var(--text-secondary)' }}>Student ID:</strong><br />{workbenchStudent.student_id}</div>
                      <div><strong style={{ color: 'var(--text-secondary)' }}>Course:</strong><br />{workbenchStudent.course.toUpperCase()}</div>
                      <div><strong style={{ color: 'var(--text-secondary)' }}>Age/Gender:</strong><br />{workbenchStudent.age} {workbenchStudent.sex}</div>
                      <div><strong style={{ color: 'var(--text-secondary)' }}>Failures:</strong><br />{workbenchStudent.failures}</div>
                      <div><strong style={{ color: 'var(--text-secondary)' }}>Absences:</strong><br />{workbenchStudent.absences}</div>
                      <div><strong style={{ color: 'var(--text-secondary)' }}>Study Time:</strong><br />{workbenchStudent.studytime}/4</div>
                      <div><strong style={{ color: 'var(--text-secondary)' }}>Support:</strong><br />S:{workbenchStudent.schoolsup} / F:{workbenchStudent.famsup}</div>
                      <div><strong style={{ color: 'var(--text-secondary)' }}>Health:</strong><br />{workbenchStudent.health}/5</div>
                      <div><strong style={{ color: 'var(--text-secondary)' }}>Grades (G1-G3):</strong><br />{workbenchStudent.G1} / {workbenchStudent.G2} / {workbenchStudent.G3}</div>
                    </div>
                  </div>

                  <div className="glass-panel" style={{ padding: '24px' }}>
                    <h3 style={{ marginBottom: '16px' }}>RAG Context: Matching Historical Cases</h3>
                    {workbenchSimilar.length === 0 ? (
                      <p style={{ color: 'var(--text-muted)', fontSize: '13px' }}>No similar case loaded.</p>
                    ) : (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                        {workbenchSimilar.map((item, idx) => (
                          <div 
                            key={idx} 
                            className="glass-card" 
                            style={{ padding: '12px 16px', fontSize: '13px', cursor: 'pointer', transition: 'all 0.2s', border: '1px solid transparent' }}
                            onMouseEnter={(e) => e.currentTarget.style.borderColor = 'var(--primary)'}
                            onMouseLeave={(e) => e.currentTarget.style.borderColor = 'transparent'}
                            onClick={() => {
                              loadStudentToWorkbench(item.student);
                            }}
                          >
                            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '4px' }}>
                              <strong style={{ cursor: 'pointer', textDecoration: 'underline' }} onClick={(e) => {
                                e.stopPropagation();
                                loadStudentToWorkbench(item.student);
                              }}>Case {item.student.student_id}</strong>
                              <span style={{ color: 'var(--primary)', fontWeight: 600 }}>G3 Final: {item.student.G3}/20</span>
                            </div>
                            <p style={{ color: 'var(--text-secondary)', fontSize: '12px' }}>
                              {item.description.slice(0, 130)}...
                            </p>
                            <div style={{ fontSize: '11px', color: 'var(--primary)', marginTop: '8px', textAlign: 'right' }}>
                              Click to view details →
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>

                {/* Agents outputs & feedback */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
                  {recommendation ? (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }} className="animate-fade-in">
                      
                      {/* Risk Assessment & Recommendation */}
                      <div className="glass-panel" style={{ padding: '24px' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
                          <h3 style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                            <Brain className="text-primary" size={20} />
                            Advisory Recommendation
                          </h3>
                          <span className={`badge ${recommendation.risk_level === 'High Risk' ? 'badge-high' : (recommendation.risk_level === 'Medium Risk' ? 'badge-medium' : 'badge-low')}`}>
                            {recommendation.risk_level}
                          </span>
                        </div>
                        <div 
                          className="markdown-body"
                          style={{ 
                            fontSize: '13px', 
                            lineHeight: 1.6, 
                            color: 'var(--text-secondary)', 
                            maxHeight: '260px', 
                            overflowY: 'auto', 
                            paddingRight: '8px' 
                          }}
                        >
                          <ReactMarkdown>{recommendation.intervention}</ReactMarkdown>
                        </div>
                      </div>

                      {/* LLM-as-Judge Card */}
                      <div className="glass-panel" style={{ padding: '24px' }}>
                        <h3 style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '16px', color: 'var(--success)' }}>
                          <CheckCircle size={20} />
                          LLM-as-Judge Evaluation Report
                        </h3>
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '10px', marginBottom: '16px', textAlign: 'center' }}>
                          <div className="glass-card" style={{ padding: '10px' }}>
                            <span style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>Safety Check</span>
                            <div style={{ fontSize: '14px', fontWeight: 700, color: recommendation.judge_report.safety_pass ? 'var(--success)' : 'var(--danger)', marginTop: '4px' }}>
                              {recommendation.judge_report.safety_pass ? 'PASS' : 'FAIL'}
                            </div>
                          </div>
                          <div className="glass-card" style={{ padding: '10px' }}>
                            <span style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>Actionability</span>
                            <div style={{ fontSize: '14px', fontWeight: 700, color: 'var(--primary)', marginTop: '4px' }}>
                              {recommendation.judge_report.actionability_score}/5
                            </div>
                          </div>
                          <div className="glass-card" style={{ padding: '10px' }}>
                            <span style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>Accuracy & Alignment</span>
                            <div style={{ fontSize: '14px', fontWeight: 700, color: 'var(--primary)', marginTop: '4px' }}>
                              {recommendation.judge_report.clarity_score}/5
                            </div>
                          </div>
                        </div>
                        <p style={{ fontSize: '12px', color: 'var(--text-secondary)', margin: 0, fontStyle: 'italic', background: 'rgba(0,0,0,0.1)', padding: '10px', borderRadius: '8px' }}>
                          <strong>Feedback:</strong> {recommendation.judge_report.feedback}
                        </p>
                      </div>

                      {/* Advisor Feedback Input */}
                      <div className="glass-panel" style={{ padding: '24px' }}>
                        <h3 style={{ marginBottom: '16px' }}>Advisor Verification & Learning Loop</h3>
                        
                        <div style={{ display: 'flex', gap: '16px', marginBottom: '16px' }}>
                          <button 
                            className={`glass-btn glass-btn-secondary ${rating === 'thumbs_up' ? 'active' : ''}`}
                            style={{ flexGrow: 1, gap: '10px', borderColor: rating === 'thumbs_up' ? 'var(--success)' : undefined }}
                            onClick={() => setRating('thumbs_up')}
                          >
                            <ThumbsUp size={16} className={rating === 'thumbs_up' ? 'text-success' : ''} /> Good Intervention
                          </button>
                          <button 
                            className={`glass-btn glass-btn-secondary ${rating === 'thumbs_down' ? 'active' : ''}`}
                            style={{ flexGrow: 1, gap: '10px', borderColor: rating === 'thumbs_down' ? 'var(--danger)' : undefined }}
                            onClick={() => setRating('thumbs_down')}
                          >
                            <ThumbsDown size={16} className={rating === 'thumbs_down' ? 'text-danger' : ''} /> Needs Adjustment
                          </button>
                        </div>

                        <div style={{ marginBottom: '16px' }}>
                          <textarea 
                            className="glass-input" 
                            placeholder="Add your comments or adjustments for this student's case..." 
                            rows={3}
                            value={feedbackComments}
                            onChange={(e) => setFeedbackComments(e.target.value)}
                          />
                        </div>

                        <button 
                          className="glass-btn" 
                          style={{ width: '100%' }}
                          disabled={!rating}
                          onClick={submitAdvisorFeedback}
                        >
                          Log Feedback to Database
                        </button>
                        
                        {feedbackStatus && (
                          <div style={{ marginTop: '12px', fontSize: '13px', color: 'var(--success)', fontWeight: 600, textAlign: 'center' }}>
                            {feedbackStatus}
                          </div>
                        )}
                      </div>

                    </div>
                  ) : (
                    <div className="glass-panel" style={{ padding: '60px', textAlign: 'center', flexGrow: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: 'center' }}>
                      <Brain size={48} className="text-muted" style={{ marginBottom: '16px' }} />
                      <h3>Pipeline Processing</h3>
                      <p style={{ color: 'var(--text-secondary)', marginTop: '8px' }}>
                        Running multi-agent analysis for Case {workbenchStudent.student_id}...
                      </p>
                    </div>
                  )}
                </div>

              </div>
            ) : (
              <div className="glass-panel" style={{ padding: '80px', textAlign: 'center' }}>
                <Brain size={48} className="text-muted" style={{ marginBottom: '16px' }} />
                <h3>No Student Selected</h3>
                <p style={{ color: 'var(--text-secondary)', maxWidth: '400px', margin: '12px auto' }}>
                  Please select a student record from the <strong>Overview</strong> list or <strong>Search & RAG</strong> panel and click "Advisory Agents" to load their profile here.
                </p>
              </div>
            )}
          </div>
        )}

        {/* FEEDBACK LOGS HUB */}
        {activeTab === 'feedback' && (
          <div className="animate-fade-in">
            <header style={{ marginBottom: '36px' }}>
              <h1 style={{ fontSize: '32px', marginBottom: '8px' }}>Feedback & Loop Learning Logs</h1>
              <p style={{ color: 'var(--text-secondary)' }}>Advisor annotations, corrections, and satisfaction ratings saved in local SQLite.</p>
            </header>

            <div className="glass-panel" style={{ padding: '24px' }}>
              {feedbackLogs.length === 0 ? (
                <div style={{ padding: '60px', textAlign: 'center' }}>
                  <MessageSquare size={48} className="text-muted" style={{ marginBottom: '16px' }} />
                  <p style={{ color: 'var(--text-secondary)' }}>No advisor feedbacks logged in database yet.</p>
                </div>
              ) : (
                <div style={{ overflowX: 'auto' }}>
                  <table className="glass-table">
                    <thead>
                      <tr>
                        <th>Date</th>
                        <th>Student ID</th>
                        <th>Course</th>
                        <th>Risk Assessment</th>
                        <th>Rating</th>
                        <th>Advisor Remarks</th>
                        <th>Student Reply</th>
                        <th>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {feedbackLogs.map((log) => (
                        <tr key={log.id}>
                          <td style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
                            {new Date(log.timestamp).toLocaleDateString()}
                          </td>
                          <td><code style={{ color: 'var(--primary)' }}>{log.student_id}</code></td>
                          <td>
                            <span className={`badge ${log.course === 'math' ? 'badge-math' : 'badge-por'}`}>
                              {log.course.toUpperCase()}
                            </span>
                          </td>
                          <td>
                            <span className={`badge ${log.risk_level === 'High Risk' ? 'badge-high' : (log.risk_level === 'Medium Risk' ? 'badge-medium' : 'badge-low')}`}>
                              {log.risk_level}
                            </span>
                          </td>
                          <td>
                            {log.rating === 'thumbs_up' ? (
                              <span style={{ display: 'flex', alignItems: 'center', gap: '6px', color: 'var(--success)', fontSize: '13px', fontWeight: 600 }}>
                                <ThumbsUp size={14} /> Good
                              </span>
                            ) : (
                              <span style={{ display: 'flex', alignItems: 'center', gap: '6px', color: 'var(--danger)', fontSize: '13px', fontWeight: 600 }}>
                                <ThumbsDown size={14} /> Adjust
                              </span>
                            )}
                          </td>
                          <td style={{ fontSize: '13px', color: 'var(--text-secondary)', maxWidth: '240px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={log.comments || ''}>
                            <span>
                              {log.comments || <em style={{ color: 'var(--text-muted)' }}>None</em>}
                            </span>
                          </td>
                          <td style={{ fontSize: '13px', color: 'var(--text-secondary)', maxWidth: '240px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={log.student_reply || ''}>
                            {log.student_reply || <em style={{ color: 'var(--text-muted)' }}>None</em>}
                          </td>
                          <td>
                            <div style={{ display: 'flex', gap: '8px' }}>
                              <button className="glass-btn glass-btn-secondary" style={{ padding: '4px 8px', fontSize: '11px' }} onClick={() => alert(`Comments: ${log.comments || 'None'}\n\nStudent Reply: ${log.student_reply || 'None'}`)}>View</button>
                              <button className="glass-btn" style={{ padding: '4px 8px', fontSize: '11px', background: 'rgba(239, 68, 68, 0.2)', borderColor: 'rgba(239, 68, 68, 0.4)', color: '#fff' }} onClick={() => handleDeleteFeedback(log.id)}>Delete</button>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        )}




        {activeTab === 'security' && (
          <div className="animate-fade-in">
            <h1 style={{ fontSize: '32px', marginBottom: '24px' }}>Security Settings</h1>
            <div className="glass-panel" style={{ padding: '24px', maxWidth: '500px' }}>
              <h3>Change Password</h3>
              <form onSubmit={handleChangePassword} style={{ marginTop: '20px' }}>
                <input type="text" style={{ display: 'none' }} tabIndex={-1} autoComplete="off" value={botField} onChange={e => setBotField(e.target.value)} />
                {pwdMsg && <div style={{ marginBottom: '16px', color: pwdMsg.includes('Error') ? 'var(--danger)' : 'var(--success)' }}>{pwdMsg}</div>}
                <div style={{ marginBottom: '16px' }}>
                  <label style={{ display: 'block', fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '8px' }}>Old Password</label>
                  <input type="password" minLength={8} required className="glass-input" value={oldPassword} onChange={(e) => setOldPassword(e.target.value)} />
                </div>
                <div style={{ marginBottom: '24px' }}>
                  <label style={{ display: 'block', fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '8px' }}>New Password</label>
                  <input type="password" minLength={8} required className="glass-input" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
                </div>
                <button type="submit" className="glass-btn" style={{ marginRight: '16px' }}>Update Password</button>
                <button type="button" className="glass-btn" style={{ background: 'var(--danger)' }} onClick={async () => {
                  try {
                    await fetchWithAuth(`${import.meta.env.VITE_API_BASE_URL || `http://${window.location.hostname}:8000`}/api/auth/logout-everywhere`, { method: 'POST' });
                    window.dispatchEvent(new Event('auth-expired'));
                  } catch { /* ignore */ }
                }}>Log Out Everywhere</button>
              </form>
            </div>
            <div className="glass-panel" style={{ padding: '24px', maxWidth: '500px', marginTop: '24px' }}>
              <h3>Gemini API Configuration</h3>
              <form onSubmit={saveSettings} style={{ marginTop: '20px' }}>
                <input type="text" style={{ display: 'none' }} tabIndex={-1} autoComplete="off" value={botField} onChange={e => setBotField(e.target.value)} />
                {settingsMessage.text && <div style={{ marginBottom: '16px', color: settingsMessage.type === 'error' ? 'var(--danger)' : 'var(--success)' }}>{settingsMessage.text}</div>}
                <div style={{ marginBottom: '24px' }}>
                  <label style={{ display: 'block', fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '8px' }}>Google Gemini API Key</label>
                  <input type="password" required className="glass-input" value={geminiKey} onChange={(e) => setGeminiKey(e.target.value)} placeholder="AIzaSy..." />
                  <p style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '8px' }}>This key will be validated and securely stored in the backend environment variables.</p>
                </div>
                <button type="submit" className="glass-btn">Save API Key</button>
              </form>
            </div>

          </div>
        )}

        {activeTab === 'users' && (
          <div className="animate-fade-in">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '24px' }}>
              <h1 style={{ fontSize: '32px' }}>User Management</h1>
              <button 
                className="glass-btn" 
                onClick={async () => {
                  if (!window.confirm("This will import all dataset students as users. Proceed?")) return;
                  try {
                    const res = await fetchWithAuth(`${API_BASE}/api/users/import-students`, { method: 'POST' });
                    if (res.ok) fetchUsers();
                  } catch { /* Error logged to server */ }
                }}
              >
                Import Students from Dataset
              </button>
            </div>
            <div style={{ display: 'flex', gap: '24px', alignItems: 'flex-start' }}>
              <div className="glass-panel" style={{ padding: '24px', flex: 1, position: 'sticky', top: '24px' }}>
                <h3>Add New User</h3>
                <form onSubmit={handleCreateUser} style={{ marginTop: '20px' }}>
                <input type="text" style={{ display: 'none' }} tabIndex={-1} autoComplete="off" value={botField} onChange={e => setBotField(e.target.value)} />
                  {userMsg && <div style={{ marginBottom: '16px', color: userMsg.includes('Error') ? 'var(--danger)' : 'var(--success)' }}>{userMsg}</div>}
                  <div style={{ marginBottom: '16px' }}>
                    <label style={{ display: 'block', fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '8px' }}>Username (Student ID or Admin Name)</label>
                    <input type="text" required className="glass-input" value={newUsername} onChange={(e) => setNewUsername(e.target.value)} />
                  </div>
                  <div style={{ marginBottom: '16px' }}>
                    <label style={{ display: 'block', fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '8px' }}>Password</label>
                    <input type="password" minLength={8} required className="glass-input" value={newUserPassword} onChange={(e) => setNewUserPassword(e.target.value)} />
                  </div>
                  <div style={{ marginBottom: '24px' }}>
                    <label style={{ display: 'block', fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '8px' }}>Role</label>
                    <select className="glass-input" value={newUserRole} onChange={(e) => setNewUserRole(e.target.value)}>
                      <option value="student">Student</option>
                      <option value="admin">Admin</option>
                    </select>
                  </div>
                  <button type="submit" className="glass-btn">Create User</button>
                </form>
              </div>

              <div style={{ flex: 1.5, display: 'flex', flexDirection: 'column', gap: '24px' }}>
                <div className="glass-panel" style={{ padding: '24px' }}>
                  <h3>Admins</h3>
                  <table className="glass-table" style={{ marginTop: '20px' }}>
                    <thead>
                      <tr>
                        <th>Username</th>
                        <th>Role</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {usersList.filter(u => u.role === 'admin').map((u, i) => (
                        <tr key={i}>
                          <td>{u.username}</td>
                          <td><span className="badge badge-por">Admin</span></td>
                          <td>
                            {u.username !== 'admin' && u.username !== tokenUser?.id && (
                              <button className="glass-btn" style={{ padding: '4px 8px', fontSize: '11px', background: 'rgba(239, 68, 68, 0.2)', borderColor: 'rgba(239, 68, 68, 0.4)', color: '#fff' }} onClick={() => handleDeleteUser(u.username)}>Delete</button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="glass-panel" style={{ padding: '24px' }}>
                  <h3>Students</h3>
                  <div style={{ maxHeight: '400px', overflowY: 'auto' }}>
                    <table className="glass-table" style={{ marginTop: '20px' }}>
                      <thead style={{ position: 'sticky', top: 0, background: 'var(--bg-dark)' }}>
                        <tr>
                          <th>Username</th>
                          <th>Role</th>
                          <th>Action</th>
                        </tr>
                      </thead>
                      <tbody>
                        {usersList.filter(u => u.role === 'student').map((u, i) => (
                          <tr key={i}>
                            <td>
                              <span style={{ cursor: 'pointer', textDecoration: 'underline' }} onClick={() => {
                                const st = students.find(s => s.student_id === u.username);
                                if (st) loadStudentToWorkbench(st);
                              }}>
                                {u.username}
                              </span>
                            </td>
                            <td><span className="badge">Student</span></td>
                            <td>
                              <button className="glass-btn" style={{ padding: '4px 8px', fontSize: '11px', background: 'rgba(239, 68, 68, 0.2)', borderColor: 'rgba(239, 68, 68, 0.4)', color: '#fff' }} onClick={() => handleDeleteUser(u.username)}>Delete</button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

      </main>
    </div>
  );
}
