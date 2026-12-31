import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  CircularProgress,
  Container,
  Grid,
  Stack,
  Typography,
} from "@mui/material";
import apiClient from "./apiClient";
import PilotQualityPanel from "./PilotQualityPanel";

function MetricsPage() {
  const navigate = useNavigate();
  const [metrics, setMetrics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    apiClient
      .get("/v2/metrics")
      .then((response) => {
        setMetrics(response.data);
        setError("");
      })
      .catch((loadError) => {
        console.error(
          "Erreur lors de la récupération des métriques :",
          loadError
        );
        setError(
          loadError.response?.data?.error ||
            "Erreur de chargement des métriques opérationnelles"
        );
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <Box
        sx={{
          minHeight: "100vh",
          display: "grid",
          placeItems: "center",
          bgcolor: "#F8FAFC",
        }}
      >
        <CircularProgress />
      </Box>
    );
  }

  return (
    <Box sx={{ minHeight: "100vh", bgcolor: "#F8FAFC", pb: 6 }}>
      <Container maxWidth="lg" sx={{ pt: 4 }}>
        <Stack direction="row" justifyContent="space-between" sx={{ mb: 3 }}>
          <Box>
            <Typography sx={{ color: "#0F172A", fontWeight: 800, fontSize: 24 }}>
              Métriques opérationnelles
            </Typography>
            <Typography sx={{ color: "#64748B" }}>
              Répartition des décisions et des niveaux de risque v2.
            </Typography>
          </Box>
          <Button variant="outlined" onClick={() => navigate("/admin")}>
            Retour à l’administration
          </Button>
        </Stack>

        <Stack sx={{ mb: 2 }}>
          <PilotQualityPanel />
        </Stack>

        {error && (
          <Alert severity="error" sx={{ mb: 2 }}>
            {error}
          </Alert>
        )}

        <Grid container spacing={2}>
          <Grid item xs={12} md={4}>
            <MetricCard title="Évaluations" value={metrics?.total || 0} />
          </Grid>
          <Grid item xs={12} md={8}>
            <Card>
              <CardContent>
                <Typography sx={{ fontWeight: 800, mb: 2 }}>
                  Décisions
                </Typography>
                <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
                  {Object.entries(metrics?.decisions || {}).map(([key, value]) => (
                    <MetricPill key={key} label={key} value={value} />
                  ))}
                </Stack>
              </CardContent>
            </Card>
          </Grid>
          <Grid item xs={12}>
            <Card>
              <CardContent>
                <Typography sx={{ fontWeight: 800, mb: 2 }}>
                  Niveaux de risque
                </Typography>
                <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
                  {Object.entries(metrics?.risk_levels || {}).map(([key, value]) => (
                    <MetricPill key={key} label={key} value={value} />
                  ))}
                </Stack>
              </CardContent>
            </Card>
          </Grid>
        </Grid>
      </Container>
    </Box>
  );
}

function MetricCard({ title, value }) {
  return (
    <Card sx={{ height: "100%" }}>
      <CardContent>
        <Typography sx={{ color: "#64748B", fontWeight: 700 }}>{title}</Typography>
        <Typography sx={{ color: "#0F172A", fontSize: 32, fontWeight: 850 }}>
          {value}
        </Typography>
      </CardContent>
    </Card>
  );
}

function MetricPill({ label, value }) {
  return (
    <Card sx={{ minWidth: 120, p: 1.5, border: "1px solid #E2E8F0", boxShadow: "none" }}>
      <Typography sx={{ color: "#0F172A", fontWeight: 800 }}>{value}</Typography>
      <Typography variant="body2" sx={{ color: "#64748B" }}>
        {label}
      </Typography>
    </Card>
  );
}

export default MetricsPage;
