import React, { useState } from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Container,
  FormControl,
  Grid,
  InputLabel,
  MenuItem,
  Select,
  TextField,
  Typography,
} from "@mui/material";
import apiClient from "./apiClient";

const OPERATION_TYPES = ["PAYIN", "P2P", "PAYOUT", "CASHOUT"];
const ACCOUNT_PROFILES = ["PARTICULIER", "COMMERCANT", "AGENT"];
const CURRENCIES = ["XOF", "XAF", "GHS", "NGN", "KES", "USD"];

function UserDashboard({ handleLogout }) {
  const [form, setForm] = useState({
    operation_type: "P2P",
    account_profile: "PARTICULIER",
    sender_id: "",
    receiver_id: "",
    agent_id: "",
    amount: "",
    currency: "XOF",
    balance_before: "",
    sim_age_hours: "",
    device_id: "",
    is_new_beneficiary: false,
  });
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const updateField = (name, value) => {
    setForm((current) => ({ ...current, [name]: value }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const response = await apiClient.post("/predict", {
        transaction_id: `txn_${Date.now()}`,
        operation_type: form.operation_type,
        account_profile: form.account_profile,
        sender_id: form.sender_id,
        receiver_id: form.receiver_id || null,
        agent_id: form.agent_id || null,
        amount: parseFloat(form.amount),
        currency: form.currency,
        balance_before: parseFloat(form.balance_before),
        sim_age_hours: parseInt(form.sim_age_hours, 10),
        device_id: form.device_id,
        is_new_beneficiary: form.is_new_beneficiary,
      });
      setResult(response.data);
    } catch (submitError) {
      setError(
        submitError.response?.data?.message ||
          submitError.response?.data?.error ||
          "Erreur de soumission"
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <Container sx={{ py: 4, color: "white" }}>
      <Box sx={{ display: "flex", justifyContent: "space-between", mb: 3 }}>
        <Typography variant="h5" sx={{ color: "#3b82f6" }}>
          Détection Mobile Money v2
        </Typography>
        <Button variant="contained" color="error" onClick={handleLogout}>
          Déconnexion
        </Button>
      </Box>

      <Card sx={{ bgcolor: "#1f2937", p: 3 }}>
        <CardContent component="form" onSubmit={handleSubmit}>
          <Grid container spacing={2}>
            <Grid item xs={12} md={4}>
              <FormControl fullWidth>
                <InputLabel sx={{ color: "#94a3b8" }}>
                  Type d'opération
                </InputLabel>
                <Select
                  value={form.operation_type}
                  onChange={(event) =>
                    updateField("operation_type", event.target.value)
                  }
                  sx={{ color: "white" }}
                >
                  {OPERATION_TYPES.map((type) => (
                    <MenuItem key={type} value={type}>
                      {type}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
            </Grid>
            <Grid item xs={12} md={4}>
              <FormControl fullWidth>
                <InputLabel sx={{ color: "#94a3b8" }}>
                  Profil de compte
                </InputLabel>
                <Select
                  value={form.account_profile}
                  onChange={(event) =>
                    updateField("account_profile", event.target.value)
                  }
                  sx={{ color: "white" }}
                >
                  {ACCOUNT_PROFILES.map((profile) => (
                    <MenuItem key={profile} value={profile}>
                      {profile}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
            </Grid>
            <Grid item xs={12} md={4}>
              <FormControl fullWidth>
                <InputLabel sx={{ color: "#94a3b8" }}>Devise</InputLabel>
                <Select
                  value={form.currency}
                  onChange={(event) =>
                    updateField("currency", event.target.value)
                  }
                  sx={{ color: "white" }}
                >
                  {CURRENCIES.map((currency) => (
                    <MenuItem key={currency} value={currency}>
                      {currency}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
            </Grid>
            <Grid item xs={12} md={6}>
              <TextField
                label="sender_id"
                value={form.sender_id}
                onChange={(event) =>
                  updateField("sender_id", event.target.value)
                }
                fullWidth
                required
                sx={{ input: { color: "white" } }}
              />
            </Grid>
            <Grid item xs={12} md={6}>
              <TextField
                label="device_id"
                value={form.device_id}
                onChange={(event) =>
                  updateField("device_id", event.target.value)
                }
                fullWidth
                required
                sx={{ input: { color: "white" } }}
              />
            </Grid>
            <Grid item xs={12} md={6}>
              <TextField
                label="receiver_id"
                value={form.receiver_id}
                onChange={(event) =>
                  updateField("receiver_id", event.target.value)
                }
                fullWidth
                sx={{ input: { color: "white" } }}
              />
            </Grid>
            <Grid item xs={12} md={6}>
              <TextField
                label="agent_id"
                value={form.agent_id}
                onChange={(event) =>
                  updateField("agent_id", event.target.value)
                }
                fullWidth
                sx={{ input: { color: "white" } }}
              />
            </Grid>
            <Grid item xs={12} md={4}>
              <TextField
                label="Montant"
                type="number"
                value={form.amount}
                onChange={(event) =>
                  updateField("amount", event.target.value)
                }
                fullWidth
                required
                sx={{ input: { color: "white" } }}
              />
            </Grid>
            <Grid item xs={12} md={4}>
              <TextField
                label="Solde avant"
                type="number"
                value={form.balance_before}
                onChange={(event) =>
                  updateField("balance_before", event.target.value)
                }
                fullWidth
                required
                sx={{ input: { color: "white" } }}
              />
            </Grid>
            <Grid item xs={12} md={4}>
              <TextField
                label="Âge SIM (heures)"
                type="number"
                value={form.sim_age_hours}
                onChange={(event) =>
                  updateField("sim_age_hours", event.target.value)
                }
                fullWidth
                required
                sx={{ input: { color: "white" } }}
              />
            </Grid>
            <Grid item xs={12}>
              <label style={{ color: "#94a3b8" }}>
                <input
                  type="checkbox"
                  checked={form.is_new_beneficiary}
                  onChange={(event) =>
                    updateField(
                      "is_new_beneficiary",
                      event.target.checked
                    )
                  }
                />{" "}
                Nouveau bénéficiaire
              </label>
            </Grid>
          </Grid>

          <Button
            type="submit"
            variant="contained"
            disabled={loading}
            sx={{ mt: 3 }}
          >
            {loading ? "Analyse en cours..." : "Analyser la transaction"}
          </Button>
        </CardContent>
      </Card>

      {error && (
        <Alert severity="error" sx={{ mt: 3 }}>
          {error}
        </Alert>
      )}

      {result && (
        <Card sx={{ bgcolor: "#111827", color: "white", p: 3, mt: 4 }}>
          <CardContent>
            <Typography variant="h6" sx={{ color: "#3b82f6" }}>
              Score : {result.score}/100 — {result.decision}
            </Typography>
            <Typography sx={{ mt: 1 }}>
              Risque : {result.risk_level} · Action :{" "}
              {result.recommended_action}
            </Typography>

            <Box sx={{ mt: 3 }}>
              <Typography variant="subtitle1">Raisons</Typography>
              {result.reasons.map((reason) => (
                <Chip
                  key={reason.code}
                  label={`${reason.severity} · ${reason.message}`}
                  color={
                    reason.severity === "HIGH"
                      ? "error"
                      : reason.severity === "MEDIUM"
                      ? "warning"
                      : "default"
                  }
                  sx={{ mr: 1, mt: 1 }}
                />
              ))}
            </Box>

            <Box sx={{ mt: 3 }}>
              <Typography variant="subtitle1">Détecteurs</Typography>
              {Object.entries(result.detectors).map(([name, detector]) => (
                <Box key={name} sx={{ mt: 1 }}>
                  <Typography sx={{ color: "#60a5fa" }}>
                    {name} — {detector.triggered ? "DÉCLENCHÉ" : "OK"} (
                    {detector.score})
                  </Typography>
                  <Typography sx={{ color: "#94a3b8" }}>
                    {detector.signals.join(", ") || "Aucun signal"}
                  </Typography>
                </Box>
              ))}
            </Box>
          </CardContent>
        </Card>
      )}
    </Container>
  );
}

export default UserDashboard;
