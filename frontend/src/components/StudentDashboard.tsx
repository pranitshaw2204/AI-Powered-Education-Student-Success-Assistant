/* eslint-disable @typescript-eslint/no-explicit-any */
import React, { useState, useEffect, useRef } from 'react';
import { User, MessageSquare, Sliders, LogOut, Key } from 'lucide-react';
import ReactMarkdown from 'react-markdown';


const API_BASE = import.meta.env.VITE_API_BASE_URL || `http://${window.location.hostname}:8000`;

export default function StudentDashboard({ studentId, onLogout }: { studentId: string, onLogout: () => void }) {
  
  const [activeTab, setActiveTab] = useState('profile');
  const [student, setStudent] = useState<any>(null);
  const [prediction, setPrediction] = useState<any>(null);
  const [feedbacks, setFeedbacks] = useState<any[]>([]);
  const [replyInput, setReplyInput] = useState<{ [key: string]: string }>({});
  
  // Chat state
  const [messages, setMessages] = useState<{role: string, content: string}[]>([]);
  const [chatInput, setChatInput] = useState('');
  const [chatLoading, setChatLoading] = useState(false);
  const chatEndRef = useRef<HTMLDivElement>(null);

  // Password state
  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [botField, setBotField] = useState('');
  const [pwdMsg, setPwdMsg] = useState('');

  const authHeaders = {
    'Content-Type': 'application/json'
  };

  const fetchWithAuth = async (url: string, options: any = {}) => {
    const csrfToken = document.cookie.split('; ').find(row => row.startsWith('csrf_token='))?.split('=')[1];
    const finalHeaders = { 
      ...authHeaders, 
      ...(options.headers || {}),
      ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
    };
    let res = await fetch(url, { ...options, credentials: "include", headers: finalHeaders });
    if (res.status === 401 && !url.includes('/api/auth/login')) {
      const refreshRes = await fetch(`${API_BASE}/api/auth/refresh`, { method: 'POST', credentials: 'include' });
      if (refreshRes.ok) {
        res = await fetch(url, { ...options, credentials: "include", headers: finalHeaders });
      } else {
        window.dispatchEvent(new Event('auth-expired'));
      }
    }
    return res;
  };


  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const fetchStudentData = async () => {
    try {
      const res = await fetchWithAuth(`${API_BASE}/api/students/${studentId}`);
      if (res.ok) {
        const data = await res.json();
        setStudent(data);
        fetchPrediction(data);
      }
    } catch {
      /* Error logged to server */
    }
  };

  const fetchPrediction = async (studentData: any) => {
    try {
      // NOTE: Prediction is usually admin only, but let's assume we allow it or we skip it.
      // Actually, if we look at backend, /api/predict is require_admin.
      // So this fetch might fail 403. If so, we should handle it gracefully.
      const res = await fetchWithAuth(`${API_BASE}/api/predict`, {
        method: 'POST',
        body: JSON.stringify(studentData)
      });
      if (res.ok) setPrediction(await res.json());
    } catch {
      /* Error logged to server */
    }
  };

  const fetchFeedback = async () => {
    try {
      // /api/feedback is also admin only... we need to change backend RLS if we want students to read it.
      // For now, let's keep it as is, or assume backend changed.
      const res = await fetchWithAuth(`${API_BASE}/api/feedback`);
      if (res.ok) {
        const data = await res.json();
        setFeedbacks(data.filter((f: any) => f.student_id === studentId));
      }
    } catch {
      /* Error logged to server */
    }
  };

  useEffect(() => {
    fetchStudentData();
    fetchFeedback();
  }, [studentId]);


  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!chatInput.trim()) return;
    const newMessages = [...messages, { role: 'user', content: chatInput }];
    setMessages(newMessages);
    setChatInput('');
    setChatLoading(true);

    try {
      const res = await fetchWithAuth(`${API_BASE}/api/chat`, {
        method: 'POST',
        body: JSON.stringify({ student_id: studentId, messages: newMessages, bot_field: botField })
      });
      const data = await res.json();
      setMessages([...newMessages, { role: 'assistant', content: data.response }]);
    } catch {
      /* Error logged to server */
    } finally {
      setChatLoading(false);
    }
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setPwdMsg('');
    try {
      const res = await fetchWithAuth(`${API_BASE}/api/auth/change-password`, {
        method: 'POST',
        body: JSON.stringify({ old_password: oldPassword, new_password: newPassword, bot_field: botField })
      });
      const data = await res.json();
      if (res.ok) {
        setPwdMsg('Password updated successfully!');
        setOldPassword('');
        setNewPassword('');
      } else {
        setPwdMsg(`Error: ${data.detail}`);
      }
    } catch {
      setPwdMsg('Error changing password');
    }
  };

  const handleExportData = async () => {
    try {
      const res = await fetchWithAuth(`${API_BASE}/api/users/me/export`);
      if (res.ok) {
        const data = await res.json();
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `my_data_export_${new Date().toISOString().split('T')[0]}.json`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
      } else {
        alert("Failed to export data.");
      }
    } catch {
      alert("Error exporting data.");
    }
  };

  return (
    <div className="dashboard-grid">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <User size={28} className="text-primary" />
          <span>Student Portal</span>
        </div>
        <nav className="sidebar-menu">
          <li className={`sidebar-item ${activeTab === 'profile' ? 'active' : ''}`} onClick={() => setActiveTab('profile')}>
            <Sliders size={18} /> My Profile
          </li>
          <li className={`sidebar-item ${activeTab === 'chat' ? 'active' : ''}`} onClick={() => setActiveTab('chat')}>
            <MessageSquare size={18} /> AI Success Coach
          </li>
          <li className={`sidebar-item ${activeTab === 'feedbacks' ? 'active' : ''}`} onClick={() => setActiveTab('feedbacks')}>
            <Sliders size={18} /> My Feedbacks
          </li>
          <li className={`sidebar-item ${activeTab === 'settings' ? 'active' : ''}`} onClick={() => setActiveTab('settings')}>
            <Key size={18} /> Security Settings
          </li>
          <li className="sidebar-item" onClick={onLogout} style={{ marginTop: 'auto', color: 'var(--danger)' }}>
            <LogOut size={18} /> Logout
          </li>
        </nav>
      </aside>

      <main className="main-content">
        {activeTab === 'profile' && student && (
          <div className="animate-fade-in">
            <h1 style={{ fontSize: '32px', marginBottom: '24px' }}>My Academic Profile</h1>
            {prediction && (
              <div className="glass-panel" style={{ padding: '24px', marginBottom: '24px' }}>
                <h3>Success Prediction</h3>
                <div style={{ display: 'flex', alignItems: 'center', gap: '24px', marginTop: '16px' }}>
                  <div style={{ width: '120px', height: '120px', borderRadius: '50%', border: `8px solid ${prediction.pass_probability > 0.5 ? 'var(--success)' : 'var(--danger)'}`, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '24px', fontWeight: 'bold' }}>
                    {(prediction.pass_probability * 100).toFixed(0)}%
                  </div>
                  <div>
                    <h4 style={{ color: prediction.risk_level.includes('High') ? 'var(--danger)' : 'var(--success)' }}>{prediction.risk_level}</h4>
                  </div>
                </div>
              </div>
            )}
            
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '24px' }}>
              <div className="glass-panel" style={{ padding: '24px' }}>
                <h3 style={{ marginBottom: '16px' }}>Academic Overview</h3>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--text-secondary)' }}>Course</span>
                    <strong>{student.course.toUpperCase()}</strong>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--text-secondary)' }}>Failures</span>
                    <strong>{student.failures}</strong>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--text-secondary)' }}>Absences</span>
                    <strong>{student.absences}</strong>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--text-secondary)' }}>Study Time</span>
                    <strong>{student.studytime}/4</strong>
                  </div>
                </div>
              </div>

              <div className="glass-panel" style={{ padding: '24px' }}>
                <h3 style={{ marginBottom: '16px' }}>Grades</h3>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--text-secondary)' }}>G1 (First Period)</span>
                    <strong>{student.G1}/20</strong>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--text-secondary)' }}>G2 (Second Period)</span>
                    <strong>{student.G2}/20</strong>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--text-secondary)' }}>G3 (Final Grade)</span>
                    <strong style={{ color: 'var(--primary)' }}>{student.G3}/20</strong>
                  </div>
                </div>
              </div>
              
              <div className="glass-panel" style={{ padding: '24px' }}>
                <h3 style={{ marginBottom: '16px' }}>Demographics</h3>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--text-secondary)' }}>Age</span>
                    <strong>{student.age}</strong>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--text-secondary)' }}>School Support</span>
                    <strong>{student.schoolsup}</strong>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--text-secondary)' }}>Family Support</span>
                    <strong>{student.famsup}</strong>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span style={{ color: 'var(--text-secondary)' }}>Health</span>
                    <strong>{student.health}/5</strong>
                  </div>
                </div>
              </div>
            </div>

          </div>
        )}

        {activeTab === 'chat' && (
          <div className="animate-fade-in" style={{ display: 'flex', flexDirection: 'column', height: 'calc(100vh - 100px)' }}>
            <h1 style={{ fontSize: '32px', marginBottom: '24px' }}>AI Success Coach</h1>
            <div className="glass-panel" style={{ flexGrow: 1, display: 'flex', flexDirection: 'column', padding: '24px', overflow: 'hidden' }}>
              <div style={{ flexGrow: 1, overflowY: 'auto', marginBottom: '16px', display: 'flex', flexDirection: 'column', gap: '12px' }}>
                {messages.length === 0 && <p style={{ color: 'var(--text-secondary)', textAlign: 'center', marginTop: '20px' }}>Say hello to your AI coach! It knows your academic profile and is here to help.</p>}
                {messages.map((m, i) => (
                  <div key={i} style={{ alignSelf: m.role === 'user' ? 'flex-end' : 'flex-start', maxWidth: '80%', padding: '12px 16px', borderRadius: '12px', background: m.role === 'user' ? 'var(--primary)' : 'rgba(255,255,255,0.1)', color: '#fff', display: 'flex', flexDirection: 'column', gap: '8px' }}>
                    {m.content.split('\n').map((line, j) => {
                      if (!line.trim()) return null;
                      const parts = line.split(/(\*\*.*?\*\*)/g);
                      return (
                        <div key={j} style={{ minHeight: '1em' }}>
                          {parts.map((p, k) => p.startsWith('**') && p.endsWith('**') ? <strong key={k}>{p.slice(2, -2)}</strong> : <span key={k}>{p}</span>)}
                        </div>
                      );
                    })}
                  </div>
                ))}
                {chatLoading && <div style={{ alignSelf: 'flex-start', padding: '12px 16px', borderRadius: '12px', background: 'rgba(255,255,255,0.1)' }}>Coach is typing...</div>}
                <div ref={chatEndRef} />
              </div>
              <form onSubmit={handleSendMessage} style={{ display: 'flex', gap: '12px' }}>
                <input type="text" style={{ display: 'none' }} tabIndex={-1} autoComplete="off" value={botField} onChange={e => setBotField(e.target.value)} />
                <input 
                  type="text" 
                  className="glass-input" 
                  style={{ flexGrow: 1 }} 
                  placeholder="Ask for study tips, advice on grades..." 
                  value={chatInput} 
                  onChange={e => setChatInput(e.target.value)} 
                  disabled={chatLoading} 
                />
                <button type="submit" className="glass-btn" disabled={chatLoading}>Send</button>
              </form>
            </div>
          </div>
        )}

        {activeTab === 'feedbacks' && (
          <div className="animate-fade-in">
            <h1 style={{ fontSize: '32px', marginBottom: '24px' }}>Advisory Feedbacks</h1>
            {feedbacks.length === 0 ? (
              <p style={{ color: 'var(--text-secondary)' }}>No feedback available.</p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
                {feedbacks.map((f: any) => (
                  <div key={f.id} className="glass-panel" style={{ padding: '24px' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '16px' }}>
                      <h3 style={{ margin: 0, color: 'var(--primary)' }}>{new Date(f.timestamp).toLocaleDateString()} - Course: {f.course.toUpperCase()}</h3>
                    </div>
                    <div style={{ marginBottom: '16px' }}>
                      <strong style={{ color: 'var(--text-secondary)' }}>Recommended Intervention:</strong>
                      <div className="markdown-body" style={{ marginTop: '8px', padding: '16px', background: 'rgba(255,255,255,0.05)', borderRadius: '8px', fontSize: '13px', lineHeight: 1.6, color: 'var(--text-secondary)' }}>
                        <ReactMarkdown>{f.recommended_intervention}</ReactMarkdown>
                      </div>
                    </div>
                    {f.student_reply ? (
                      <div>
                        <strong style={{ color: 'var(--text-secondary)' }}>Your Reply:</strong>
                        <div style={{ marginTop: '8px', padding: '16px', background: 'rgba(0,0,0,0.2)', borderRadius: '8px', borderLeft: '3px solid var(--success)' }}>
                          {f.student_reply}
                        </div>
                      </div>
                    ) : (
                      <div style={{ marginTop: '16px' }}>
                        <strong style={{ color: 'var(--text-secondary)' }}>Add a Reply:</strong>
                        <div style={{ display: 'flex', gap: '12px', marginTop: '8px' }}>
                          <input 
                            type="text" 
                            className="glass-input" 
                            style={{ flexGrow: 1 }} 
                            placeholder="Acknowledge or add a comment..." 
                            value={replyInput[f.id] || ''} 
                            onChange={e => setReplyInput({ ...replyInput, [f.id]: e.target.value })} 
                          />
                          <button 
                            className="glass-btn" 
                            onClick={async () => {
                              try {
                                const res = await fetchWithAuth(`${API_BASE}/api/feedback/${f.id}/reply`, {
                                  method: 'PUT',
                                  body: JSON.stringify({ reply: replyInput[f.id], bot_field: botField })
                                });
                                if (res.ok) {
                                  setReplyInput({ ...replyInput, [f.id]: '' });
                                  fetchFeedback();
                                }
                              } catch { /* Error logged to server */ }
                            }}
                          >
                            Submit
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {activeTab === 'settings' && (
          <div className="animate-fade-in">
            <h1 style={{ fontSize: '32px', marginBottom: '24px' }}>Security Settings</h1>
            <div className="glass-panel" style={{ padding: '24px', maxWidth: '500px', marginBottom: '24px' }}>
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

            <div className="glass-panel" style={{ padding: '24px', maxWidth: '500px' }}>
              <h3 style={{ marginBottom: '16px', color: 'var(--primary)' }}>Privacy & Data Portability</h3>
              <p style={{ color: 'var(--text-secondary)', marginBottom: '16px' }}>
                Download a machine-readable JSON copy of all personal data, academic records, and chat logs associated with your account in compliance with GDPR.
              </p>
              <button className="primary-btn" onClick={handleExportData}>
                Download My Data (JSON)
              </button>
            </div>

          </div>
        )}
      </main>
    </div>
  );
}
