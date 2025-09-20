// frontend/src/App.js
/* eslint-disable no-unused-vars */
import React, { useState, useEffect, useCallback } from "react";
import { Routes, Route, useNavigate } from "react-router-dom";
import axios from "axios";
import LoginPage from "./LoginPage";
import AdminPage from "./AdminPage";
import MetricsPage from "./MetricsPage";
import HomePage from "./HomePage";
import UserDashboard from "./UserDashboard";

function App() {
  const [user, setUser] = useState(null);
  const [role, setRole] = useState(null);
  const [error, setError] = useState("");
  const [transaction, setTransaction] = useState({
    Amount: "",
    Transaction_Type: "",
    Origin_ID: "",
    Destination_ID: "",
  });
  const [result, setResult] = useState(null);
  const [transactionHistory, setTransactionHistory] = useState([]);
  const [loading, setLoading] = useState(false);

  const apiUrl = process.env.REACT_APP_API_URL || "http://127.0.0.1:5000";
  const navigate = useNavigate();

  const users = {
    "elvis.luaba10@e-uvt.ro": { password: "Admin123", role: "admin" },
    "user@gmail.com": { password: "User123", role: "user" },
  };

  useEffect(() => {
    const storedUser = localStorage.getItem("user");
    const storedRole = localStorage.getItem("role");
    if (storedUser && storedRole) {
      setUser(storedUser);
      setRole(storedRole);
    }
  }, []);

  const handleLogin = (username, password) => {
    if (users[username] && users[username].password === password) {
      localStorage.setItem("user", username);
      localStorage.setItem("role", users[username].role);
      setUser(username);
      setRole(users[username].role);
      setError("");

      // ✅ Redirection automatique selon le rôle
      if (users[username].role === "admin") {
        navigate("/admin");
      } else {
        navigate("/dashboard");
      }
      return true;
    } else {
      setError("Identifiants invalides !");
      return false;
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("user");
    localStorage.removeItem("role");
    setUser(null);
    setRole(null);
    navigate("/"); // Retour à la page d’accueil
  };

  const fetchHistory = useCallback(() => {
    setLoading(true);
    fetch("http://localhost:5000/transactions?page=1&per_page=10")
      .then((res) => res.json())
      .then((data) => {
        if (data.transactions) {
          setTransactionHistory(data.transactions);
          console.log("✅ Historique rechargé :", data.transactions);
        }
      })
      .catch((error) => {
        console.error("❌ Erreur lors du chargement de l'historique :", error);
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  useEffect(() => {
    if (user && role === "user") {
      fetchHistory();
    }
  }, [fetchHistory, user, role]);

  const handleSubmit = (e) => {
    e.preventDefault();
    axios
      .post(`${apiUrl}/predict`, transaction)
      .then((response) => {
        setResult(response.data);
        fetchHistory();
      })
      .catch((error) => {
        console.error("Erreur lors de la soumission :", error);
      });
  };

  const handleDownloadReport = async () => {
    try {
      const response = await axios.get(`${apiUrl}/download-report`, {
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

  return (
    <Routes>
      <Route path="/" element={<HomePage />} />
      <Route
        path="/login"
        element={<LoginPage onLogin={handleLogin} error={error} />}
      />
      <Route
        path="/dashboard"
        element={
          user && role === "user" ? (
            <UserDashboard
              transaction={transaction}
              setTransaction={setTransaction}
              result={result}
              setResult={setResult}
              handleSubmit={handleSubmit}
              handleLogout={handleLogout}
              handleDownloadReport={handleDownloadReport}
              transactionHistory={transactionHistory}
              loading={loading}
              fetchHistory={fetchHistory}
            />
          ) : (
            <LoginPage onLogin={handleLogin} error={error} />
          )
        }
      />
      <Route
        path="/admin"
        element={
          user && role === "admin" ? (
            <AdminPage onLogout={handleLogout} />
          ) : (
            <LoginPage onLogin={handleLogin} error={error} />
          )
        }
      />
      <Route path="/metrics" element={<MetricsPage />} />
    </Routes>
  );
}

export default App;
