import React, { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Box,
  Card,
  CardContent,
  CircularProgress,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  Typography,
} from "@mui/material";
import apiClient from "./apiClient";

function formatRatio(value) {
  if (value === null || value === undefined) {
    return "N/D";
  }
  return `${(Number(value) * 100).toFixed(1)} %`;
}

function QualityTile({ label, value, helper }) {
  return (
    <Box
      sx={{
        p: 2,
        border: "1px solid #E2E8F0",
        borderRadius: 2,
        bgcolor: "#F8FAFC",
      }}
    >
      <Typography variant="body2" sx={{ color: "#64748B", fontWeight: 700 }}>
        {label}
      </Typography>
      <Typography
        sx={{
          color: "#0F172A",
          fontSize: 28,
          lineHeight: 1.2,
          fontWeight: 850,
          mt: 0.5,
        }}
      >
        {value}
      </Typography>
      <Typography variant="caption" sx={{ color: "#64748B" }}>
        {helper}
      </Typography>
    </Box>
  );
}

function PilotQualityPanel() {
  const [quality, setQuality] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadQuality = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await apiClient.get("/v2/pilot/quality");
      setQuality(response.data);
    } catch (loadError) {
      setError(
        loadError.response?.data?.error ||
          "Erreur de chargement des métriques de qualité"
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadQuality();
  }, [loadQuality]);

  if (loading) {
    return (
      <Card>
        <CardContent
          sx={{ minHeight: 180, display: "grid", placeItems: "center" }}
        >
          <CircularProgress size={28} />
        </CardContent>
      </Card>
    );
  }

  if (error) {
    return (
      <Card>
        <CardContent>
          <Alert severity="error">{error}</Alert>
        </CardContent>
      </Card>
    );
  }

  const metrics = quality?.metrics || {};
  const matrix = quality?.confusion_matrix || {};
  const sample = quality?.sample || {};

  return (
    <Card>
      <CardContent>
        <Stack spacing={2.5}>
          <Box>
            <Typography
              sx={{ color: "#0F172A", fontSize: 20, fontWeight: 850 }}
            >
              Qualité du pilote
            </Typography>
            <Typography variant="body2" sx={{ color: "#64748B", mt: 0.5 }}>
              Les ratios sont calculés uniquement sur les transactions
              qualifiées par un analyste ou importées depuis le partenaire.
              Une prédiction positive correspond à REVIEW ou DECLINE.
            </Typography>
          </Box>

          {sample.warning && (
            <Alert
              severity={quality?.labeled === 0 ? "info" : "warning"}
            >
              {sample.warning}
            </Alert>
          )}

          <Box
            sx={{
              display: "grid",
              gridTemplateColumns: {
                xs: "1fr",
                sm: "repeat(2, 1fr)",
                lg: "repeat(4, 1fr)",
              },
              gap: 1.5,
            }}
          >
            <QualityTile
              label="Recall"
              value={formatRatio(metrics.recall)}
              helper="Fraudes confirmées détectées"
            />
            <QualityTile
              label="Précision"
              value={formatRatio(metrics.precision)}
              helper="Alertes réellement frauduleuses"
            />
            <QualityTile
              label="Taux de faux positifs"
              value={formatRatio(metrics.false_positive_rate)}
              helper="Clients légitimes alertés"
            />
            <QualityTile
              label="Couverture des labels"
              value={formatRatio(quality?.labeled_coverage)}
              helper={`${quality?.labeled || 0} qualifiées sur ${
                quality?.total_evaluated || 0
              }`}
            />
          </Box>

          <Box sx={{ overflowX: "auto" }}>
            <Table size="small" aria-label="Matrice de confusion">
              <TableHead>
                <TableRow>
                  <TableCell>Vérité métier</TableCell>
                  <TableCell align="center">
                    Prédiction positive (REVIEW / DECLINE)
                  </TableCell>
                  <TableCell align="center">
                    Prédiction négative (APPROVE)
                  </TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                <TableRow>
                  <TableCell>Fraude confirmée</TableCell>
                  <TableCell align="center">
                    <strong>{matrix.true_positive ?? 0}</strong> vrai positif
                  </TableCell>
                  <TableCell align="center">
                    <strong>{matrix.false_negative ?? 0}</strong> faux négatif
                  </TableCell>
                </TableRow>
                <TableRow>
                  <TableCell>Transaction légitime (FALSE_POSITIVE)</TableCell>
                  <TableCell align="center">
                    <strong>{matrix.false_positive ?? 0}</strong> faux positif
                  </TableCell>
                  <TableCell align="center">
                    <strong>{matrix.true_negative ?? 0}</strong> vrai négatif
                  </TableCell>
                </TableRow>
              </TableBody>
            </Table>
          </Box>
        </Stack>
      </CardContent>
    </Card>
  );
}

export default PilotQualityPanel;
