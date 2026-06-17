import { createContext, useContext, useState, useEffect, type ReactNode } from 'react';

interface AuthContextType {
  user: { id: string; role: 'admin' | 'student' } | null;
  login: (role: 'admin' | 'student', id: string) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<{ id: string; role: 'admin' | 'student' } | null>(() => {
    const saved = localStorage.getItem('user');
    return saved ? JSON.parse(saved) : null;
  });


  useEffect(() => {
    const handleAuthExpired = () => {
      setUser(null);
      localStorage.removeItem('user');
    };
    window.addEventListener('auth-expired', handleAuthExpired);
    return () => window.removeEventListener('auth-expired', handleAuthExpired);
  }, []);

  const login = (role: 'admin' | 'student', id: string) => {
    setUser({ role, id });
    localStorage.setItem('user', JSON.stringify({ role, id }));
  };

  const logout = async () => {
    try {
      await fetch(`${import.meta.env.VITE_API_BASE_URL || `http://${window.location.hostname}:8000`}/api/auth/logout`, {
        method: 'POST',
        credentials: 'include'
      });
    } catch {}
    setUser(null);
    localStorage.removeItem('user');
  };

  return (
    <AuthContext.Provider value={{ user, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) throw new Error('useAuth must be used within an AuthProvider');
  return context;
}
