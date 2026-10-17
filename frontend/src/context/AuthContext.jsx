import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import {
  loginUser as apiLoginUser,
  logoutUser as apiLogoutUser,
  fetchCurrentUser,
  isAuthenticated as checkIsAuthenticated,
} from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem('genomeai_token'));
  const [user, setUser] = useState(null);
  const [laboratory, setLaboratory] = useState(null);
  const [loading, setLoading] = useState(true);

  // Synchronize authenticated user profile from /api/auth/me
  const syncUser = useCallback(async () => {
    const currentToken = localStorage.getItem('genomeai_token');
    if (!currentToken) {
      setToken(null);
      setUser(null);
      setLaboratory(null);
      setLoading(false);
      return null;
    }

    try {
      const data = await fetchCurrentUser();
      if (data && data.user) {
        setToken(currentToken);
        setUser(data.user);
        setLaboratory(data.laboratory || null);
        return data.user;
      } else {
        setUser(null);
        setLaboratory(null);
        return null;
      }
    } catch (err) {
      // If token is invalid or expired, clear local storage
      if (err.response?.status === 401) {
        apiLogoutUser();
        setToken(null);
        setUser(null);
        setLaboratory(null);
      }
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    syncUser();
  }, [syncUser]);

  const login = useCallback(async (email, password) => {
    setLoading(true);
    try {
      const data = await apiLoginUser(email, password);
      if (data.access_token) {
        setToken(data.access_token);
        if (data.user) setUser(data.user);
        if (data.laboratory) setLaboratory(data.laboratory);
        // Refresh full profile in background
        syncUser();
      }
      return data;
    } finally {
      setLoading(false);
    }
  }, [syncUser]);

  const logout = useCallback(() => {
    apiLogoutUser();
    setToken(null);
    setUser(null);
    setLaboratory(null);
  }, []);

  const value = {
    token,
    user,
    laboratory,
    isAuthenticated: Boolean(token && user),
    loading,
    login,
    logout,
    refreshUser: syncUser,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

export default AuthContext;
