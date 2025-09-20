// frontend/src/MetricsPage.js

import React, { useEffect, useState } from "react";
import axios from "axios";
import {
  Typography,
  Container,
  CircularProgress,
  Card,
  CardContent,
  Button,
} from "@mui/material";
import { useNavigate } from "react-router-dom";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";

function MetricsPage() {
  const [metrics, setMetrics] = useState(null);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();
  const apiUrl = process.env.REACT_APP_API_URL || "http://127.0.0.1:5000";

  useEffect(() => {
    const fetchMetrics = async () => {
      try {
        const response = await axios.get(`${apiUrl}/metrics`);
        setMetrics(response.data);
      } catch (error) {
        console.error("Erreur lors de la récupération des métriques :", error);
      } finally {
        setLoading(false);
      }
    };

    fetchMetrics();
  }, [apiUrl]);

  if (loading) {
    return (
      <Container style={{ color: "white", marginTop: "50px", textAlign: "center" }}>
        <CircularProgress color="inherit" />
        <Typography variant="h6" style={{ marginTop: "20px" }}>
          Chargement des métriques...
        </Typography>
      </Container>
    );
  }

  if (!metrics) {
    return (
      <Container style={{ color: "white", marginTop: "50px" }}>
        <Typography variant="h6">Aucune métrique trouvée.</Typography>
      </Container>
    );
  }

  const chartData = ["random_forest", "xgboost", "lightgbm"].map((model) => ({
    model,
    accuracy: metrics[model]?.accuracy || 0,
    precision: metrics[model]?.precision || 0,
    recall: metrics[model]?.recall || 0,
    f1_score: metrics[model]?.f1_score || 0,
  }));

  return (
    <div style={{ backgroundColor: "#1f2937", minHeight: "100vh", padding: "30px", color: "white" }}>
      <Container maxWidth="md">
        <Typography variant="h4" gutterBottom align="center" style={{ color: "#3b82f6" }}>
          Model Comparison
        </Typography>

        <Button
          variant="outlined"
          onClick={() => navigate("/dashboard")}
          style={{
            marginBottom: "20px",
            color: "white",
            borderColor: "#3b82f6",
            fontWeight: "bold",
          }}
        >
          ← Back to Dashboard
        </Button>

        <Card style={{ backgroundColor: "#2d3748", color: "white", padding: "20px", borderRadius: "15px" }}>
          <CardContent>
            <ResponsiveContainer width="100%" height={400}>
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="model" stroke="#ffffff" />

                {/* Axe pour accuracy (0 à 100) */}
                <YAxis yAxisId="left" stroke="#ffffff" domain={[0, 100]} />

                {/* Axe pour les autres métriques (0.0 à 1.0) */}
                <YAxis yAxisId="right" orientation="right" stroke="#ffffff" domain={[0, 1]} />

                <Tooltip />
                <Legend />

                {/* Accuracy sur axe gauche */}
                <Bar yAxisId="left" dataKey="accuracy" fill="#3b82f6" name="Accuracy" />

                {/* Les autres sur axe droit */}
                <Bar yAxisId="right" dataKey="precision" fill="#10b981" name="Precision" />
                <Bar yAxisId="right" dataKey="recall" fill="#f59e0b" name="Recall" />
                <Bar yAxisId="right" dataKey="f1_score" fill="#ef4444" name="F1 Score" />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </Container>
    </div>
  );
}

export default MetricsPage;
