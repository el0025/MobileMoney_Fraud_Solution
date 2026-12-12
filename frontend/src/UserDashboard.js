import React, { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  FormControl,
  FormControlLabel,
  InputLabel,
  LinearProgress,
  MenuItem,
  Paper,
  Select,
  Stack,
  Switch,
  TextField,
  Typography,
} from "@mui/material";
import apiClient from "./apiClient";
import authService from "./authService";

const OPERATION_TYPES = ["PAYIN", "P2P", "PAYOUT", "CASHOUT"];
const ACCOUNT_PROFILES = ["PARTICULIER", "COMMERCANT", "AGENT"];
const CURRENCIES = ["XOF", "XAF", "GHS", "NGN", "KES", "USD"];

const DETECTOR_LABELS = {
  pass_through: "Pass-through",
  sim_swap: "SIM Swap",
  social_engineering: "Ingénierie sociale",
  agent_collusion: "Collusion agent",
};

const FIELD_SX = {
  "& .MuiInputBase-input": { color: "#0F172A" },
  "& .MuiInputLabel-root": { color: "#334155" },
  "& .MuiInputLabel-root.Mui-focused": { color: "#2563EB" },
  "& .MuiOutlinedInput-root": {
    "& fieldset": { borderColor: "#CBD5E1" },
    "&:hover fieldset": { borderColor: "#94A3B8" },
    "&.Mui-focused fieldset": { borderColor: "#2563EB" },
  },
};

const DECISION_STYLES = {
  APPROVE: "#16A34A",
  REVIEW: "#D97706",
  DECLINE: "#DC2626",
};

const SCENARIOS = [
  {
    key: "legitimate",
    label: "Légitime (P2P)",
    data: {
      operation_type: "P2P",
      account_profile: "PARTICULIER",
      sender_id: "SND_001",
      receiver_id: "22501001234",
      amount: "15000",
      currency: "XOF",
      balance_before: "120000",
      sim_age_hours: "2400",
      device_id: "DEV_001",
      is_new_beneficiary: false,
    },
  },
  {
    key: "pass-through",
    label: "Pass-through (Retrait éclair)",
    data: {
      operation_type: "CASHOUT",
      account_profile: "PARTICULIER",
      sender_id: "SND_002",
      agent_id: "AGT_09",
      amount: "195000",
      currency: "XOF",
      balance_before: "200000",
      sim_age_hours: "24",
      device_id: "DEV_002",
      is_new_beneficiary: true,
    },
  },
  {
    key: "sim-swap",
    label: "SIM Swap critique",
    data: {
      operation_type: "PAYOUT",
      account_profile: "PARTICULIER",
      sender_id: "SND_003",
      receiver_id: "22507009988",
      agent_id: "AGT_14",
      amount: "350000",
      currency: "XOF",
      balance_before: "400000",
      sim_age_hours: "6",
      device_id: "DEV_003",
      is_new_beneficiary: true,
    },
  },
  {
    key: "social-engineering",
    label: "Ingénierie sociale",
    data: {
      operation_type: "P2P",
      account_profile: "PARTICULIER",
      sender_id: "SND_004",
      receiver_id: "22505001122",
      amount: "92000",
      currency: "XOF",
      balance_before: "100000",
      sim_age_hours: "1800",
      device_id: "DEV_004",
      is_new_beneficiary: true,
    },
  },
];

function makeTransactionId() {
  return `txn_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
}

function SectionCard({ title, children }) {
  return (
    <Card>
      <CardContent>
        <Typography
          variant="subtitle1"
          sx={{ color: "#0F172A", fontWeight: 700, mb: 2 }}
        >
          {title}
        </Typography>
        <Stack spacing={2}>{children}</Stack>
      </CardContent>
    </Card>
  );
}

function FieldLabel({ text }) {
  return (
    <Typography
      variant="body2"
      sx={{ color: "#334155", fontWeight: 600, mb: 0.5 }}
    >
      {text}
    </Typography>
  );
}

function UserDashboard({ handleLogout }) {
  const [transactionId, setTransactionId] = useState(makeTransactionId);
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

  const isAdmin = authService.getCurrentRole() === "admin";

  const updateField = (name, value) => {
    setForm((current) => ({ ...current, [name]: value }));
  };

  const applyScenario = (scenario) => {
    setTransactionId(makeTransactionId());
    setForm((current) => ({
      ...current,
      ...scenario.data,
    }));
    setResult(null);
    setError(null);
  };

  const amount = Number(form.amount);
  const balance = Number(form.balance_before);
  const usagePercent =
    balance > 0 ? Math.min(100, Math.round((amount / balance) * 100)) : 0;

  const requiresReceiver = ["P2P", "PAYOUT"].includes(form.operation_type);
  const requiresAgent = ["PAYOUT", "CASHOUT"].includes(form.operation_type);

  const payload = useMemo(() => {
    const normalizeNumber = (value) => {
      const parsed = Number(value);
      return Number.isFinite(parsed) ? parsed : 0;
    };

    return {
      transaction_id: transactionId,
      sender_id: form.sender_id,
      operation_type: form.operation_type,
      receiver_id: form.receiver_id || null,
      agent_id: form.agent_id || null,
      amount: normalizeNumber(form.amount),
      balance_before: normalizeNumber(form.balance_before),
      sim_age_hours: Math.trunc(normalizeNumber(form.sim_age_hours)),
      device_id: form.device_id,
      account_profile: form.account_profile,
      is_new_beneficiary: Boolean(form.is_new_beneficiary),
      currency: form.currency,
    };
  }, [transactionId, form]);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError(null);
    setLoading(true);

    const startedAt = performance.now();

    try {
      const response = await apiClient.post("/predict", payload);
      const latencyMs = Math.max(1, Math.round(performance.now() - startedAt));
      setResult({ ...response.data, latencyMs });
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

  const decisionColor = result
    ? DECISION_STYLES[result.decision] || "#334155"
    : "#2563EB";

  return (
    <Box sx={{ minHeight: "100vh", bgcolor: "#F8FAFC", pb: 6 }}>
      <Paper
        elevation={0}
        sx={{
          borderBottom: "1px solid #E2E8F0",
          bgcolor: "#FFFFFF",
          borderRadius: 0,
          px: { xs: 2, md: 4 },
          py: 1.5,
        }}
      >
        <Box
          sx={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 2,
            flexWrap: "wrap",
          }}
        >
          <Stack direction="row" alignItems="center" spacing={1.5}>
            <Typography
              variant="h6"
              sx={{ color: "#0F172A", fontWeight: 800, whiteSpace: "nowrap" }}
            >
              ShieldMoMo • Détection Fraude v2
            </Typography>
            <Chip
              label="API v2 Active"
              size="small"
              sx={{
                bgcolor: "#DCFCE7",
                color: "#15803D",
                fontWeight: 700,
              }}
            />
          </Stack>

          <Stack direction="row" alignItems="center" spacing={1}>
            {isAdmin && (
              <Button
                component={Link}
                to="/admin"
                variant="text"
                sx={{ color: "#2563EB", fontWeight: 700 }}
              >
                Admin · File de revue
              </Button>
            )}
            <Button
              onClick={handleLogout}
              variant="outlined"
              sx={{
                color: "#334155",
                borderColor: "#CBD5E1",
                "&:hover": { borderColor: "#94A3B8" },
              }}
            >
              Déconnexion
            </Button>
          </Stack>
        </Box>
      </Paper>

      <Box sx={{ px: { xs: 2, md: 4 }, py: 3 }}>
        <Box
          component="form"
          onSubmit={handleSubmit}
          sx={{
            display: "grid",
            gridTemplateColumns: { xs: "1fr", md: "3fr 2fr" },
            gap: 3,
            alignItems: "start",
          }}
        >
          <Stack spacing={2}>
            <Card>
              <CardContent>
                <Typography
                  variant="subtitle1"
                  sx={{ color: "#0F172A", fontWeight: 700, mb: 1.5 }}
                >
                  Scénarios de test rapides
                </Typography>
                <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
                  {SCENARIOS.map((scenario) => (
                    <Button
                      key={scenario.key}
                      onClick={() => applyScenario(scenario)}
                      variant="outlined"
                      size="small"
                      sx={{
                        borderRadius: "999px",
                        borderColor: "#CBD5E1",
                        color: "#334155",
                        textTransform: "none",
                        bgcolor: "#F8FAFC",
                        "&:hover": {
                          borderColor: "#2563EB",
                          color: "#2563EB",
                          bgcolor: "#EFF6FF",
                        },
                      }}
                    >
                      {scenario.label}
                    </Button>
                  ))}
                </Stack>
              </CardContent>
            </Card>

            <SectionCard title="1. Opération & Montant">
              <Box
                sx={{
                  display: "grid",
                  gridTemplateColumns: { xs: "1fr", sm: "1fr 1fr" },
                  gap: 2,
                }}
              >
                <FormControl fullWidth>
                  <InputLabel sx={{ color: "#334155" }}>
                    Type d'opération
                  </InputLabel>
                  <Select
                    value={form.operation_type}
                    onChange={(event) =>
                      updateField("operation_type", event.target.value)
                    }
                    sx={FIELD_SX}
                  >
                    {OPERATION_TYPES.map((type) => (
                      <MenuItem key={type} value={type}>
                        {type}
                      </MenuItem>
                    ))}
                  </Select>
                </FormControl>

                <FormControl fullWidth>
                  <InputLabel sx={{ color: "#334155" }}>Devise</InputLabel>
                  <Select
                    value={form.currency}
                    onChange={(event) =>
                      updateField("currency", event.target.value)
                    }
                    sx={FIELD_SX}
                  >
                    {CURRENCIES.map((currency) => (
                      <MenuItem key={currency} value={currency}>
                        {currency}
                      </MenuItem>
                    ))}
                  </Select>
                </FormControl>

                <TextField
                  label="Montant"
                  type="number"
                  value={form.amount}
                  onChange={(event) =>
                    updateField("amount", event.target.value)
                  }
                  fullWidth
                  required
                  inputProps={{ min: 0, step: "any" }}
                  sx={FIELD_SX}
                />

                <TextField
                  label="Solde avant opération"
                  type="number"
                  value={form.balance_before}
                  onChange={(event) =>
                    updateField("balance_before", event.target.value)
                  }
                  fullWidth
                  required
                  inputProps={{ min: 0, step: "any" }}
                  sx={FIELD_SX}
                />
              </Box>

              <Box
                sx={{
                  mt: 2,
                  px: 2,
                  py: 1.5,
                  borderRadius: 2,
                  bgcolor: "#EFF6FF",
                  color: "#1D4ED8",
                  fontWeight: 700,
                }}
              >
                {Number.isFinite(amount) && balance > 0
                  ? `${usagePercent}% du solde`
                  : "Indicateur d'utilisation du solde"}
              </Box>
            </SectionCard>

            <SectionCard title="2. Acteurs & Canal">
              <Box
                sx={{
                  display: "grid",
                  gridTemplateColumns: { xs: "1fr", sm: "1fr 1fr" },
                  gap: 2,
                }}
              >
                <FormControl fullWidth>
                  <InputLabel sx={{ color: "#334155" }}>
                    Profil de compte
                  </InputLabel>
                  <Select
                    value={form.account_profile}
                    onChange={(event) =>
                      updateField("account_profile", event.target.value)
                    }
                    sx={FIELD_SX}
                  >
                    {ACCOUNT_PROFILES.map((profile) => (
                      <MenuItem key={profile} value={profile}>
                        {profile}
                      </MenuItem>
                    ))}
                  </Select>
                </FormControl>

                <TextField
                  label="Émetteur (sender_id)"
                  value={form.sender_id}
                  onChange={(event) =>
                    updateField("sender_id", event.target.value)
                  }
                  fullWidth
                  required
                  sx={FIELD_SX}
                />

                <TextField
                  label={
                    requiresReceiver
                      ? "Bénéficiaire (receiver_id) *"
                      : "Bénéficiaire (receiver_id)"
                  }
                  value={form.receiver_id}
                  onChange={(event) =>
                    updateField("receiver_id", event.target.value)
                  }
                  fullWidth
                  required={requiresReceiver}
                  sx={FIELD_SX}
                />

                <TextField
                  label={
                    requiresAgent ? "Agent (agent_id) *" : "Agent (agent_id)"
                  }
                  value={form.agent_id}
                  onChange={(event) =>
                    updateField("agent_id", event.target.value)
                  }
                  fullWidth
                  required={requiresAgent}
                  sx={FIELD_SX}
                />
              </Box>
            </SectionCard>

            <SectionCard title="3. Signaux Télécom & Comportement">
              <Stack spacing={2}>
                <Box>
                  <FieldLabel text="Âge de la SIM en heures" />
                  <Stack direction="row" alignItems="center" spacing={2}>
                    <TextField
                      type="number"
                      value={form.sim_age_hours}
                      onChange={(event) =>
                        updateField("sim_age_hours", event.target.value)
                      }
                      required
                      inputProps={{ min: 0, step: "1" }}
                      sx={{ flex: 1, ...FIELD_SX }}
                    />
                    {["6h", "48h", "720h"].map((shortcut) => (
                      <Button
                        key={shortcut}
                        size="small"
                        variant="outlined"
                        onClick={() =>
                          updateField(
                            "sim_age_hours",
                            shortcut.replace("h", "")
                          )
                        }
                        sx={{
                          borderColor: "#CBD5E1",
                          color: "#334155",
                          minWidth: 56,
                        }}
                      >
                        {shortcut}
                      </Button>
                    ))}
                  </Stack>
                </Box>

                <TextField
                  label="Identifiant appareil (device_id)"
                  value={form.device_id}
                  onChange={(event) =>
                    updateField("device_id", event.target.value)
                  }
                  fullWidth
                  required
                  sx={FIELD_SX}
                />

                <FormControlLabel
                  control={
                    <Switch
                      checked={form.is_new_beneficiary}
                      onChange={(event) =>
                        updateField(
                          "is_new_beneficiary",
                          event.target.checked
                        )
                      }
                      color="primary"
                    />
                  }
                  label="Nouveau bénéficiaire (jamais contacté)"
                  sx={{ color: "#334155", fontWeight: 600 }}
                />
              </Stack>
            </SectionCard>

            <Button
              type="submit"
              variant="contained"
              disabled={loading}
              sx={{
                py: 1.5,
                bgcolor: "#2563EB",
                fontWeight: 800,
                "&:hover": { bgcolor: "#1D4ED8" },
              }}
            >
              {loading ? "Analyse en cours..." : "Analyser la transaction"}
            </Button>

            {error && (
              <Alert severity="error" sx={{ border: "1px solid #FECACA" }}>
                {error}
              </Alert>
            )}
          </Stack>

          <Box sx={{ position: { md: "sticky" }, top: 16 }}>
            {!result ? (
              <Card>
                <CardContent>
                  <Typography
                    variant="subtitle1"
                    sx={{ color: "#0F172A", fontWeight: 700, mb: 1.5 }}
                  >
                    Aperçu du payload JSON
                  </Typography>
                  <Paper
                    sx={{
                      p: 2,
                      bgcolor: "#0F172A",
                      color: "#E2E8F0",
                      fontFamily: "Consolas, Menlo, monospace",
                      fontSize: 13,
                      whiteSpace: "pre-wrap",
                      wordBreak: "break-word",
                      borderRadius: 2,
                    }}
                  >
                    {JSON.stringify(payload, null, 2)}
                  </Paper>
                </CardContent>
              </Card>
            ) : (
              <Card sx={{ borderLeft: `6px solid ${decisionColor}` }}>
                <CardContent>
                  <Stack spacing={2.5}>
                    <Box>
                      <Typography
                        variant="overline"
                        sx={{ color: "#64748B", fontWeight: 700 }}
                      >
                        Verdict temps réel
                      </Typography>
                      <Typography
                        variant="h5"
                        sx={{ color: "#0F172A", fontWeight: 800, mt: 0.5 }}
                      >
                        Score : {result.score}/100
                      </Typography>
                    </Box>

                    <LinearProgress
                      variant="determinate"
                      value={Math.max(0, Math.min(100, result.score))}
                      sx={{
                        height: 10,
                        borderRadius: 5,
                        bgcolor: "#E2E8F0",
                        "& .MuiLinearProgress-bar": {
                          bgcolor: decisionColor,
                        },
                      }}
                    />

                    <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
                      <Chip
                        label={result.decision}
                        sx={{
                          bgcolor: decisionColor,
                          color: "#FFFFFF",
                          fontWeight: 800,
                        }}
                      />
                      <Chip
                        label={result.recommended_action}
                        variant="outlined"
                        sx={{ color: "#0F172A", fontWeight: 700 }}
                      />
                      <Chip
                        label={`${result.latencyMs} ms`}
                        variant="outlined"
                        sx={{ color: "#334155" }}
                      />
                    </Stack>

                    <Box>
                      <Typography
                        variant="subtitle1"
                        sx={{ color: "#0F172A", fontWeight: 700, mb: 1 }}
                      >
                        Raisons explicables
                      </Typography>
                      {!result.reasons || result.reasons.length === 0 ? (
                        <Typography sx={{ color: "#334155" }}>
                          Aucun signal de fraude détecté
                        </Typography>
                      ) : (
                        <Stack spacing={1}>
                          {result.reasons.map((reason) => (
                            <Paper
                              key={`${reason.code}-${reason.severity}`}
                              sx={{
                                p: 1.5,
                                border: "1px solid #E2E8F0",
                                boxShadow: "none",
                              }}
                            >
                              <Stack
                                direction="row"
                                justifyContent="space-between"
                                spacing={1}
                              >
                                <Typography
                                  variant="body2"
                                  sx={{ color: "#0F172A", fontWeight: 800 }}
                                >
                                  {reason.code}
                                </Typography>
                                <Chip
                                  label={reason.severity}
                                  size="small"
                                  sx={{
                                    color: "#FFFFFF",
                                    bgcolor:
                                      reason.severity === "HIGH"
                                        ? "#DC2626"
                                        : reason.severity === "MEDIUM"
                                        ? "#D97706"
                                        : "#16A34A",
                                    fontWeight: 700,
                                  }}
                                />
                              </Stack>
                              <Typography
                                variant="body2"
                                sx={{ color: "#334155", mt: 0.5 }}
                              >
                                {reason.message}
                              </Typography>
                            </Paper>
                          ))}
                        </Stack>
                      )}
                    </Box>

                    <Box>
                      <Typography
                        variant="subtitle1"
                        sx={{ color: "#0F172A", fontWeight: 700, mb: 1 }}
                      >
                        Détecteurs
                      </Typography>
                      <Box
                        sx={{
                          display: "grid",
                          gridTemplateColumns: { xs: "1fr", sm: "1fr 1fr" },
                          gap: 1.5,
                        }}
                      >
                        {Object.entries(result.detectors || {}).map(
                          ([name, detector]) => (
                            <Paper
                              key={name}
                              sx={{
                                p: 1.5,
                                border: "1px solid #E2E8F0",
                                boxShadow: "none",
                              }}
                            >
                              <Stack spacing={0.5}>
                                <Stack
                                  direction="row"
                                  justifyContent="space-between"
                                >
                                  <Typography
                                    variant="body2"
                                    sx={{
                                      color: "#0F172A",
                                      fontWeight: 800,
                                    }}
                                  >
                                    {DETECTOR_LABELS[name] || name}
                                  </Typography>
                                  <Chip
                                    label={
                                      detector.triggered ? "Actif" : "Inactif"
                                    }
                                    size="small"
                                    sx={{
                                      bgcolor: detector.triggered
                                        ? "#FEE2E2"
                                        : "#DCFCE7",
                                      color: detector.triggered
                                        ? "#B91C1C"
                                        : "#15803D",
                                      fontWeight: 700,
                                    }}
                                  />
                                </Stack>
                                <Typography
                                  variant="caption"
                                  sx={{ color: "#334155" }}
                                >
                                  Score : {detector.score}
                                </Typography>
                                <Typography
                                  variant="caption"
                                  sx={{ color: "#64748B" }}
                                >
                                  {detector.signals.length
                                    ? detector.signals.join(", ")
                                    : "—"}
                                </Typography>
                              </Stack>
                            </Paper>
                          )
                        )}
                      </Box>
                    </Box>
                  </Stack>
                </CardContent>
              </Card>
            )}
          </Box>
        </Box>
      </Box>
    </Box>
  );
}

export default UserDashboard;
