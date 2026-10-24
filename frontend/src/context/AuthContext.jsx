import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import {
  loginUser as apiLoginUser,
  logoutUser as apiLogoutUser,
  fetchCurrentUser,
  getAuthToken,
  setAuthToken,
} from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => getAuthToken());
  const [user, setUser] = useState(null);
  const [laboratory, setLaboratory] = useState(null);
  const [loading, setLoading] = useState(true);

  // Synchronize authenticated user profile from /api/auth/me
  const syncUser = useCallback(async () => {
    const currentToken = getAuthToken();
    if (!currentToken) {
      setUser(null);
      setLaboratory(null);
      setLoading(false);
      return;
    }

    try {
      const data = await fetchCurrentUser();
      if (data && data.user) {
        setUser(data.user);
        if (data.laboratory) setLaboratory(data.laboratory);
      } else {
        setUser(null);
        setLaboratory(null);
      }
    } catch (err) {
      if (err.response?.status === 401 || err.response?.status === 403) {
        setAuthToken(null);
        setToken(null);
        setUser(null);
        setLaboratory(null);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    syncUser();
  }, [syncUser]);

  const login = useCallback(async (usernameOrEmail, password) => {
    setLoading(true);
    try {
      const data = await apiLoginUser(usernameOrEmail, password);
      if (data?.access_token) {
        setToken(data.access_token);
      }
      if (data?.user) {
        setUser(data.user);
      }
      if (data?.laboratory) {
        setLaboratory(data.laboratory);
      }
      return data;
    } finally {
      setLoading(false);
    }
  }, []);

  const logout = useCallback(async () => {
    setLoading(true);
    try {
      await apiLogoutUser();
    } finally {
      setToken(null);
      setUser(null);
      setLaboratory(null);
      setLoading(false);
    }
  }, []);

  const value = {
    token,
    user,
    laboratory,
    isAuthenticated: Boolean(user),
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
