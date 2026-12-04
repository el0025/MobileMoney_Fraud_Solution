// frontend/src/HomePage.js
import React, { useEffect, useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import authService from "./authService";

const HomePage = () => {
  const [role, setRole] = useState(null);
  const navigate = useNavigate();

  useEffect(() => {
    if (authService.isAuthenticated()) {
      setRole(authService.getCurrentRole());
    } else {
      setRole(null);
    }
  }, []);

  return (
    <div
      style={{
        minHeight: "100vh",
        background: "linear-gradient(to bottom right, #1f2937, #374151)",
        color: "white",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        padding: "40px",
        textAlign: "center",
      }}
    >
      <img
        src=""
        alt=""
        style={{ width: "80px", marginBottom: "20px" }}
      />
      <h1 style={{ fontSize: "32px", marginBottom: "20px" }}>
        WELCOME TO THE FRAUD DETECTION PLATFORM
      </h1>
      <p style={{ fontSize: "18px", maxWidth: "600px", marginBottom: "30px" }}>
        Our system identifies and prevents fraudulent transactions through Machine Learning algorithms.
      </p>

      {/* ✅ Bouton vers le login si non connecté */}
      {!role && (
        <Link
          to="/login"
          style={{
            backgroundColor: "#3b82f6",
            padding: "12px 24px",
            borderRadius: "8px",
            fontWeight: "bold",
            fontSize: "16px",
            textDecoration: "none",
            color: "white",
            transition: "background 0.3s",
          }}
          onMouseOver={(e) => (e.currentTarget.style.backgroundColor = "#2563eb")}
          onMouseOut={(e) => (e.currentTarget.style.backgroundColor = "#3b82f6")}
        >
          Log in
        </Link>
      )}

      {/* ✅ Bouton utilisateur après login */}
      {role === "user" && (
        <button
          onClick={() => navigate("/dashboard")}
          style={{
            marginTop: "20px",
            backgroundColor: "#10b981",
            padding: "12px 24px",
            borderRadius: "8px",
            fontWeight: "bold",
            fontSize: "16px",
            color: "white",
            border: "none",
            cursor: "pointer",
          }}
        >
          Accès Utilisateur
        </button>
      )}

      {/* ✅ Bouton admin après login */}
      {role === "admin" && (
        <button
          onClick={() => navigate("/admin")}
          style={{
            marginTop: "20px",
            backgroundColor: "#ef4444",
            padding: "12px 24px",
            borderRadius: "8px",
            fontWeight: "bold",
            fontSize: "16px",
            color: "white",
            border: "none",
            cursor: "pointer",
          }}
        >
          Accès Administrateur
          
        </button>
      )}
    </div>
  );
};

export default HomePage;
