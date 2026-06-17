import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate, useNavigate } from 'react-router-dom';
import AdminDashboard from './components/AdminDashboard';
import StudentDashboard from './components/StudentDashboard';
import Login from './components/Login';
import { AuthProvider, useAuth } from './components/AuthContext';
import { ProtectedRoute } from './components/ProtectedRoute';

const AuthRouter = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  return (
    <Routes>
      <Route path="/" element={user ? (user.role === 'admin' ? <Navigate to="/admin" /> : <Navigate to={`/student/${user.id}`} />) : <Login />} />
      
      <Route element={<ProtectedRoute allowedRoles={['admin']} />}>
        <Route path="/admin" element={<AdminDashboard onLogout={() => { logout(); navigate('/'); }} />} />
      </Route>

      <Route element={<ProtectedRoute allowedRoles={['student']} />}>
        {/* Pass user.id or read from params */}
        <Route path="/student/:id" element={<StudentDashboardWrapper />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
};

const StudentDashboardWrapper = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  return <StudentDashboard studentId={user?.id || ''} onLogout={() => { logout(); navigate('/'); }} />;
}

export default function App() {
  return (
    <AuthProvider>
      <Router>
        <AuthRouter />
      </Router>
    </AuthProvider>
  );
}
