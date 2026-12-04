import React, { useState } from "react";
import { Link } from "react-router-dom";

const LoginPage = ({ onLogin, error }) => {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);

  const handleLogin = async () => {
    if (!email || !password || loading) {
      return;
    }

    setLoading(true);

    try {
      await onLogin(email, password);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      style={{
        display: "flex",
        justifyContent: "center",
        alignItems: "center",
        minHeight: "100vh",
        background: "linear-gradient(to bottom right, #1f2937, #374151)",
        position: "relative",
        paddingTop: "60px",
      }}
    >
      <div
        style={{
          backgroundColor: "#1f2937",
          padding: "40px",
          borderRadius: "12px",
          boxShadow: "0 10px 25px rgba(0, 0, 0, 0.5)",
          width: "100%",
          maxWidth: "400px",
          color: "white",
          textAlign: "center",
        }}
      >
        <h2 style={{ fontSize: "24px", marginBottom: "20px" }}>Connexion</h2>

        {error && (
          <div
            style={{
              backgroundColor: "#f87171",
              padding: "10px",
              borderRadius: "8px",
              marginBottom: "20px",
            }}
          >
            {error}
          </div>
        )}

        <div style={{ textAlign: "left", marginBottom: "15px" }}>
          <label style={{ fontSize: "14px", fontWeight: "600" }}>
            Email:
          </label>
          <input
            type="text"
            placeholder="Enter your email..."
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            style={{
              width: "100%",
              padding: "10px",
              marginTop: "5px",
              borderRadius: "8px",
              backgroundColor: "#374151",
              color: "white",
              border: "none",
              outline: "none",
            }}
          />
        </div>

        <div style={{ textAlign: "left", marginBottom: "25px" }}>
          <label style={{ fontSize: "14px", fontWeight: "600" }}>
            Password:
          </label>
          <input
            type="password"
            placeholder="Enter your password..."
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            style={{
              width: "100%",
              padding: "10px",
              marginTop: "5px",
              borderRadius: "8px",
              backgroundColor: "#374151",
              color: "white",
              border: "none",
              outline: "none",
            }}
          />
        </div>

        <button
          onClick={handleLogin}
          disabled={loading}
          style={{
            width: "100%",
            backgroundColor: "#3b82f6",
            padding: "12px",
            borderRadius: "8px",
            fontWeight: "bold",
            fontSize: "16px",
            transition: "background 0.3s",
            border: "none",
            cursor: loading ? "not-allowed" : "pointer",
            opacity: loading ? 0.7 : 1,
          }}
          onMouseOver={(e) =>
            !loading && (e.currentTarget.style.backgroundColor = "#2563eb")
          }
          onMouseOut={(e) =>
            !loading && (e.currentTarget.style.backgroundColor = "#3b82f6")
          }
        >
          {loading ? "Connexion..." : "Log On"}
        </button>

        <div style={{ marginTop: "20px" }}>
          <Link
            to="/"
            style={{ color: "#60a5fa", textDecoration: "underline" }}
          >
            Home
          </Link>
        </div>
      </div>
    </div>
  );
};

export default LoginPage;
