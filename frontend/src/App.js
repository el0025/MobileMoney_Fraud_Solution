// frontend/src/App.js
import React, { useState, useEffect } from "react";
import { Routes, Route, useNavigate, Navigate } from "react-router-dom";
import LoginPage from "./LoginPage";
import AdminPage from "./AdminPage";
import MetricsPage from "./MetricsPage";
import HomePage from "./HomePage";
import UserDashboard from "./UserDashboard";
import authService from "./authService";
import apiClient from "./apiClient";

function App() {
  const [, setUser] = useState(null);
  const [role, setRole] = useState(null);
  const [error, setError] = useState("");
  const [sessionChecking, setSessionChecking] = useState(true);

  const navigate = useNavigate();

  // Check whether a valid session already exists, or renew it once if possible.
  useEffect(() => {
    let isMounted = true;

    const applyCurrentSession = (session = {}) => {
      if (!isMounted) {
        return;
      }

      setUser(session.email || authService.getCurrentUser());
      setRole(session.role || authService.getCurrentRole());
    };

    const initializeSession = async () => {
      try {
        if (authService.isAuthenticated()) {
          applyCurrentSession();
          return;
        }

        if (authService.getRefreshToken()) {
          const session = await authService.refreshAccessToken();
          applyCurrentSession(session);
          return;
        }

        if (isMounted) {
          setUser(null);
          setRole(null);
        }
      } catch (sessionError) {
        if (isMounted) {
          setUser(null);
          setRole(null);
        }
      } finally {
        if (isMounted) {
          setSessionChecking(false);
        }
      }
    };

    initializeSession();

    return () => {
      isMounted = false;
    };
  }, []);

  // Authenticate with the backend and redirect based on the returned role.
  const handleLogin = async (email, password) => {
    try {
      const session = await authService.login(email, password);
      const nextUser = session.email || authService.getCurrentUser();
      const nextRole = session.role || authService.getCurrentRole();

      setUser(nextUser);
      setRole(nextRole);
      setError("");

      if (nextRole === "admin") {
        navigate("/admin");
      } else {
        navigate("/dashboard");
      }

      return true;
    } catch (loginError) {
      console.error("Erreur lors de la connexion :", loginError);
      setError(loginError.response?.data?.error || "Identifiants invalides !");
      return false;
    }
  };

  // Notify the backend logout endpoint before clearing local state.
  const handleLogout = async () => {
    try {
      await authService.logout();
    } catch (logoutError) {
      console.error("Erreur lors de la déconnexion :", logoutError);
    } finally {
      setUser(null);
      setRole(null);
      navigate("/");
    }
  };

  // Download the transactions report.
  const handleDownloadReport = async () => {
    try {
      const response = await apiClient.get("/download-report", {
        responseType: "blob",
      });
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", "transactions_report.csv");
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    } catch (error) {
      console.error("Erreur lors du téléchargement du rapport :", error);
      alert("Erreur lors du téléchargement du rapport.");
    }
  };

  const getDefaultRoute = (currentRole) => {
    if (currentRole === "admin") {
      return "/admin";
    }

    if (currentRole === "user") {
      return "/dashboard";
    }

    return "/login";
  };

  const PublicRoute = ({ children }) => {
    if (sessionChecking) {
      return null;
    }

    if (!authService.isAuthenticated()) {
      return children;
    }

    const currentRole = role || authService.getCurrentRole();

    if (currentRole === "admin" || currentRole === "user") {
      return <Navigate to={getDefaultRoute(currentRole)} replace />;
    }

    return children;
  };

  const ProtectedRoute = ({ allowedRoles, children }) => {
    if (sessionChecking) {
      return null;
    }

    if (!authService.isAuthenticated()) {
      return <Navigate to="/login" replace />;
    }

    const currentRole = role || authService.getCurrentRole();

    if (!allowedRoles.includes(currentRole)) {
      return <Navigate to={getDefaultRoute(currentRole)} replace />;
    }

    return children;
  };

  if (sessionChecking) {
    return null;
  }

  return (
    <Routes>
      {/* Page d'accueil */}
      <Route path="/" element={<HomePage />} />

      {/* Page de connexion */}
      <Route
        path="/login"
        element={
          <PublicRoute>
            <LoginPage onLogin={handleLogin} error={error} />
          </PublicRoute>
        }
      />

      {/* Dashboard utilisateur */}
      <Route
        path="/dashboard"
        element={
          <ProtectedRoute allowedRoles={["user"]}>
            <UserDashboard
              handleLogout={handleLogout}
              handleDownloadReport={handleDownloadReport}
            />
          </ProtectedRoute>
        }
      />

      {/* Page admin */}
      <Route
        path="/admin"
        element={
          <ProtectedRoute allowedRoles={["admin"]}>
            <AdminPage onLogout={handleLogout} />
          </ProtectedRoute>
        }
      />

      {/* Metriques */}
      <Route
        path="/metrics"
        element={
          <ProtectedRoute allowedRoles={["admin"]}>
            <MetricsPage />
          </ProtectedRoute>
        }
      />
    </Routes>
  );
}

export default App;
