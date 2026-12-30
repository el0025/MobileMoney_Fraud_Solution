// frontend/src/App.js
import React, { useState, useEffect } from "react";
import {
  Routes,
  Route,
  useNavigate,
  Navigate,
  useLocation,
} from "react-router-dom";
import LoginPage from "./LoginPage";
import AdminPage from "./AdminPage";
import MetricsPage from "./MetricsPage";
import HomePage from "./HomePage";
import UserDashboard from "./UserDashboard";
import ChangePasswordPage from "./ChangePasswordPage";
import authService from "./authService";
import apiClient from "./apiClient";

function App() {
  const [, setUser] = useState(null);
  const [role, setRole] = useState(null);
  const [mustChangePassword, setMustChangePassword] = useState(false);
  const [error, setError] = useState("");
  const [sessionChecking, setSessionChecking] = useState(true);
  const [oidcEnabled, setOidcEnabled] = useState(false);

  const navigate = useNavigate();
  const location = useLocation();

  // Check whether a valid session already exists, or renew it once if possible.
  useEffect(() => {
    let isMounted = true;

    const applyCurrentSession = (session = {}) => {
      if (!isMounted) {
        return;
      }

      setUser(session.email || authService.getCurrentUser());
      setRole(session.role || authService.getCurrentRole());
      setMustChangePassword(
        Boolean(
          session.mustChangePassword ??
            session.must_change_password ??
            authService.getMustChangePassword()
        )
      );
    };

    const initializeSession = async () => {
      try {
        if (authService.isAuthenticated()) {
          applyCurrentSession();
          return;
        }

        try {
          const session = await authService.refreshAccessToken();
          applyCurrentSession(session);
        } catch (refreshError) {
          if (isMounted) {
            setUser(null);
            setRole(null);
            setMustChangePassword(false);
          }
        }
      } catch (sessionError) {
        if (isMounted) {
          setUser(null);
          setRole(null);
          setMustChangePassword(false);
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

  useEffect(() => {
    let isMounted = true;

    authService
      .getOidcStatus()
      .then((enabled) => {
        if (isMounted) {
          setOidcEnabled(enabled);
        }
      })
      .catch(() => {
        if (isMounted) {
          setOidcEnabled(false);
        }
      });

    return () => {
      isMounted = false;
    };
  }, []);

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const oidcError = params.get("oidc_error");
    if (!oidcError) {
      return;
    }

    const messages = {
      oidc_failed: "La connexion SSO a échoué. Réessayez ou utilisez vos identifiants.",
      access_denied: "La connexion SSO a été refusée par le fournisseur d'identité.",
    };
    setError(messages[oidcError] || "La connexion SSO n'a pas pu aboutir.");
  }, [location.search]);

  // Authenticate with the backend and redirect based on the returned role.
  const completeLogin = (session) => {
    const nextUser = session.email || authService.getCurrentUser();
    const nextRole = session.role || authService.getCurrentRole();
    const nextMustChangePassword = Boolean(
      session.mustChangePassword ?? session.must_change_password
    );

    setUser(nextUser);
    setRole(nextRole);
    setMustChangePassword(nextMustChangePassword);
    setError("");

    if (nextMustChangePassword) {
      navigate("/change-password");
    } else if (nextRole === "admin") {
      navigate("/admin");
    } else {
      navigate("/dashboard");
    }
  };

  const handleLogin = async (email, password) => {
    try {
      const result = await authService.login(email, password);
      if (result?.mfaRequired) {
        setError("");
        return result;
      }
      completeLogin(result);
      return { success: true };
    } catch (loginError) {
      console.error("Erreur lors de la connexion :", loginError);
      const status = loginError.response?.status;
      const backendMessage =
        loginError.response?.data?.error ||
        loginError.response?.data?.message;
      if (status === 429) {
        setError("Trop de tentatives. Réessayez dans une minute.");
      } else {
        setError(backendMessage || "Identifiants invalides !");
      }
      return { success: false };
    }
  };

  const handleVerifyMfa = async (mfaToken, code) => {
    try {
      const session = await authService.verifyMfa(mfaToken, code);
      completeLogin(session);
      return true;
    } catch (verifyError) {
      console.error("Erreur lors de la vérification MFA :", verifyError);
      const status = verifyError.response?.status;
      if (status === 429) {
        setError("Trop de tentatives. Réessayez dans une minute.");
      } else {
        setError(
          verifyError.response?.data?.error || "Code MFA invalide"
        );
      }
      return false;
    }
  };

  const handleOidcLogin = () => {
    window.location.assign(authService.getOidcLoginUrl());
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
      setMustChangePassword(false);
      navigate("/");
    }
  };

  // Download the transactions report.
  const handleDownloadReport = async () => {
    try {
      const response = await apiClient.get("/v2/transactions/export", {
        responseType: "blob",
      });
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", "fraud_evaluations_v2.csv");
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

  const handlePasswordChanged = (session = {}) => {
    const nextUser = session.email || authService.getCurrentUser();
    const nextRole = session.role || authService.getCurrentRole();
    setUser(nextUser);
    setRole(nextRole);
    setMustChangePassword(false);
    navigate(getDefaultRoute(nextRole));
  };

  const PublicRoute = ({ children }) => {
    if (sessionChecking) {
      return null;
    }

    if (!authService.isAuthenticated()) {
      return children;
    }

    const currentRole = role || authService.getCurrentRole();

    if (mustChangePassword || authService.getMustChangePassword()) {
      return <Navigate to="/change-password" replace />;
    }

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

    if (
      (mustChangePassword || authService.getMustChangePassword()) &&
      location.pathname !== "/change-password"
    ) {
      return <Navigate to="/change-password" replace />;
    }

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
            <LoginPage
              onLogin={handleLogin}
              onVerifyMfa={handleVerifyMfa}
              onOidcLogin={handleOidcLogin}
              oidcEnabled={oidcEnabled}
              error={error}
            />
          </PublicRoute>
        }
      />

      {/* Changement de mot de passe obligatoire ou volontaire */}
      <Route
        path="/change-password"
        element={
          <ProtectedRoute allowedRoles={["admin", "user"]}>
            <ChangePasswordPage onPasswordChanged={handlePasswordChanged} />
          </ProtectedRoute>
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
