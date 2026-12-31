import React, { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import InsightsOutlinedIcon from "@mui/icons-material/InsightsOutlined";
import {
  Alert,
  AppBar,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  FormControl,
  FormControlLabel,
  Grid,
  InputLabel,
  LinearProgress,
  MenuItem,
  Paper,
  Select,
  Stack,
  Switch,
  TextField,
  Toolbar,
  Typography,
} from "@mui/material";
import apiClient from "./apiClient";
import authService from "./authService";

const OPERATION_TYPES = ["PAYIN", "P2P", "PAYOUT", "CASHOUT"];
const ACCOUNT_PROFILES = ["PARTICULIER", "COMMERCANT", "AGENT"];
const CURRENCIES = ["CDF", "XOF", "XAF", "GHS", "NGN", "KES", "USD"];

const DETECTOR_LABELS = {
  pass_through: "Pass-through",
  sim_swap: "SIM Swap",
  social_engineering: "Ingénierie sociale",
  agent_collusion: "Collusion agent",
};

const DECISION_STYLES = {
  APPROVE: "#16A34A",
  REVIEW: "#D97706",
  DECLINE: "#DC2626",
};

const ACTION_STYLES = {
  ALLOW: "#16A34A",
  STEP_UP: "#D97706",
  BLOCK: "#DC2626",
};

const SEVERITY_STYLES = {
  LOW: "#16A34A",
  MEDIUM: "#D97706",
  HIGH: "#DC2626",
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

const SCENARIOS = [
  {
    key: "legitimate",
    label: "Légitime (P2P)",
    data: {
      operation_type: "P2P",
      account_profile: "PARTICULIER",
      sender_id: "22501020304",
      receiver_id: "22505001111",
      agent_id: "",
      amount: "100000",
      currency: "CDF",
      balance_before: "800000",
      sim_age_hours: "2400",
      device_id: "DEV_DEMO_P2P",
      is_new_beneficiary: false,
    },
  },
  {
    key: "pass-through",
    label: "Pass-through (Retrait éclair)",
    data: {
      operation_type: "CASHOUT",
      account_profile: "PARTICULIER",
      sender_id: "22501020314",
      receiver_id: "",
      agent_id: "AGT_09",
      amount: "1250000",
      currency: "CDF",
      balance_before: "1300000",
      sim_age_hours: "24",
      device_id: "DEV_DEMO_PASS",
      is_new_beneficiary: true,
    },
    preRequest: {
      operation_type: "PAYIN",
      account_profile: "PARTICULIER",
      receiver_id: null,
      agent_id: null,
      amount: 1300000,
      balance_before: 100000,
      sim_age_hours: 24,
      is_new_beneficiary: false,
    },
  },
  {
    key: "sim-swap",
    label: "SIM Swap critique",
    data: {
      operation_type: "PAYOUT",
      account_profile: "PARTICULIER",
      sender_id: "22501020324",
      receiver_id: "22507009988",
      agent_id: "AGT_14",
      amount: "2300000",
      currency: "CDF",
      balance_before: "2700000",
      sim_age_hours: "6",
      device_id: "DEV_DEMO_SIM",
      is_new_beneficiary: true,
    },
  },
  {
    key: "social-engineering",
    label: "Ingénierie sociale",
    data: {
      operation_type: "P2P",
      account_profile: "PARTICULIER",
      sender_id: "22501020334",
      receiver_id: "22505001122",
      agent_id: "",
      amount: "600000",
      currency: "CDF",
      balance_before: "650000",
      sim_age_hours: "1800",
      device_id: "DEV_DEMO_SOCIAL",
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

function UserDashboard({ handleLogout }) {
  const navigate = useNavigate();
  const [transactionId, setTransactionId] = useState(makeTransactionId);
  const [form, setForm] = useState({
    operation_type: "P2P",
    account_profile: "PARTICULIER",
    sender_id: "",
    receiver_id: "",
    agent_id: "",
    amount: "",
    currency: "CDF",
    balance_before: "",
    sim_age_hours: "",
    device_id: "",
    is_new_beneficiary: false,
  });
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const [activeScenarioKey, setActiveScenarioKey] = useState(null);

  const isAdmin = authService.getCurrentRole() === "admin";

  const updateField = (name, value) => {
    setForm((current) => ({ ...current, [name]: value }));
    setActiveScenarioKey(null);
  };

  const applyScenario = (scenario) => {
    setTransactionId(makeTransactionId());
    setForm({ ...scenario.data });
    setActiveScenarioKey(scenario.key);
    setResult(null);
    setError(null);
  };

  const amount = Number(form.amount);
  const balance = Number(form.balance_before);
  const usagePercent =
    balance > 0 ? Math.min(100, Math.round((amount / balance) * 100)) : 0;
  const usageColor =
    usagePercent > 80
      ? "#DC2626"
      : usagePercent >= 50
      ? "#D97706"
      : "#2563EB";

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
      country: "CD",
    };
  }, [transactionId, form]);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const selectedScenario = SCENARIOS.find(
        (scenario) => scenario.key === activeScenarioKey
      );
      if (selectedScenario?.preRequest) {
        await apiClient.post("/v2/cockpit/predict", {
          ...payload,
          ...selectedScenario.preRequest,
          transaction_id: `${transactionId}_payin`,
          sender_id: form.sender_id,
          device_id: form.device_id,
          currency: form.currency,
        });
      }

      const startedAt = performance.now();
      const response = await apiClient.post("/v2/cockpit/predict", payload);
      const latencyMs = Math.round(performance.now() - startedAt);
      setResult({ ...response.data, latencyMs });
    } catch (submitError) {
      setError(
        submitError.response?.data?.error ||
          submitError.response?.data?.message ||
          "Erreur de connexion au serveur"
      );
    } finally {
      setLoading(false);
    }
  };

  const decisionColor = result
    ? DECISION_STYLES[result.decision] || "#334155"
    : "#2563EB";

  const actionColor = result
    ? ACTION_STYLES[result.recommended_action] || "#334155"
    : "#2563EB";

  const hasDetectorSignals = Boolean(
    result &&
      Object.values(result.detectors || {}).some(
        (detector) =>
          detector.triggered ||
          Number(detector.score) > 0 ||
          (detector.signals && detector.signals.length > 0)
      )
  );

  return (
    <Box sx={{ minHeight: "100vh", bgcolor: "#F8FAFC", pb: 6 }}>
      <AppBar
        position="sticky"
        color="transparent"
        elevation={0}
        sx={{
          borderBottom: "1px solid #E2E8F0",
          bgcolor: "#FFFFFF",
        }}
      >
        <Toolbar
          sx={{
            minHeight: { xs: 64, md: 72 },
            px: { xs: 2, md: 4 },
            gap: 2,
            flexWrap: "wrap",
            justifyContent: "space-between",
          }}
        >
          <Stack direction="row" alignItems="center" spacing={1.5}>
            <Box>
              <Typography
                variant="subtitle1"
                sx={{ color: "#0F172A", fontWeight: 800, lineHeight: 1.2 }}
              >
                Détection de fraude — Paiements mobiles
              </Typography>
              <Typography variant="caption" sx={{ color: "#64748B" }}>
                Cockpit d’analyse et de décision
              </Typography>
            </Box>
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
                onClick={() => navigate("/admin")}
                variant="text"
                sx={{ color: "#2563EB", fontWeight: 700 }}
              >
                Admin · File de revue
              </Button>
            )}
            <Button
              onClick={() => navigate("/change-password")}
              variant="text"
              sx={{ color: "#334155", fontWeight: 700 }}
            >
              Changer le mot de passe
            </Button>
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
        </Toolbar>
      </AppBar>

      <Box sx={{ px: { xs: 2, md: 4 }, py: 3 }}>
        <Grid container spacing={3} alignItems="stretch">
          <Grid item xs={12} md={7}>
            <Stack spacing={2} component="form" onSubmit={handleSubmit}>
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
                      <Chip
                        key={scenario.key}
                        label={scenario.label}
                        onClick={() => applyScenario(scenario)}
                        sx={{
                          bgcolor: "#EFF6FF",
                          color: "#2563EB",
                          border: "1px solid #DBEAFE",
                          fontWeight: 700,
                          "&:hover": { bgcolor: "#DBEAFE" },
                        }}
                      />
                    ))}
                  </Stack>
                  {activeScenarioKey === "pass-through" && (
                    <Typography
                      variant="caption"
                      sx={{ color: "#64748B", display: "block", mt: 1 }}
                    >
                      Ce scénario exécute automatiquement un dépôt PAYIN puis
                      le retrait CASHOUT quelques instants plus tard.
                    </Typography>
                  )}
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
                  <FormControl fullWidth size="small">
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

                  <FormControl fullWidth size="small">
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
                    size="small"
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
                    size="small"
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

                <Box sx={{ mt: 2 }}>
                  <Box
                    sx={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      mb: 1,
                    }}
                  >
                    <Typography sx={{ color: "#334155", fontWeight: 700 }}>
                      Utilisation du solde
                    </Typography>
                    <Typography
                      sx={{ color: usageColor, fontWeight: 800 }}
                    >
                      {Number.isFinite(amount) && balance > 0
                        ? `${usagePercent}% du solde`
                        : "—"}
                    </Typography>
                  </Box>
                  <LinearProgress
                    variant="determinate"
                    value={usagePercent}
                    sx={{
                      height: 8,
                      borderRadius: 4,
                      bgcolor: "#E2E8F0",
                      "& .MuiLinearProgress-bar": { bgcolor: usageColor },
                    }}
                  />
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
                  <FormControl fullWidth size="small">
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
                    size="small"
                    value={form.sender_id}
                    onChange={(event) =>
                      updateField("sender_id", event.target.value)
                    }
                    fullWidth
                    required
                    sx={FIELD_SX}
                  />

                  <TextField
                    label="Bénéficiaire (receiver_id)"
                    size="small"
                    value={form.receiver_id}
                    onChange={(event) =>
                      updateField("receiver_id", event.target.value)
                    }
                    fullWidth
                    required={requiresReceiver}
                    sx={FIELD_SX}
                  />

                  <TextField
                    label="Agent (agent_id)"
                    size="small"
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
                    <Typography
                      variant="body2"
                      sx={{ color: "#334155", fontWeight: 700, mb: 0.5 }}
                    >
                      Âge de la SIM en heures
                    </Typography>
                    <Stack direction="row" alignItems="center" spacing={1}>
                      <TextField
                        type="number"
                        size="small"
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
                            minWidth: 52,
                          }}
                        >
                          {shortcut}
                        </Button>
                      ))}
                    </Stack>
                  </Box>

                  <TextField
                    label="Identifiant appareil (device_id)"
                    size="small"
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
                fullWidth
                sx={{
                  py: 1.5,
                  bgcolor: "#2563EB",
                  fontWeight: 800,
                  "&:hover": { bgcolor: "#1D4ED8" },
                }}
              >
                {loading ? "ANALYSE EN COURS..." : "ANALYSER LA TRANSACTION"}
              </Button>

              {error && (
                <Alert severity="error" sx={{ border: "1px solid #FECACA" }}>
                  {error}
                </Alert>
              )}
            </Stack>
          </Grid>

          <Grid item xs={12} md={5}>
            <Stack spacing={2} sx={{ height: "100%" }}>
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
                      maxHeight: 200,
                      overflow: "auto",
                    }}
                  >
                    {JSON.stringify(payload, null, 2)}
                  </Paper>
                </CardContent>
              </Card>

              {loading ? (
                <Card
                  sx={{
                    minHeight: 220,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                >
                  <Stack direction="row" alignItems="center" spacing={1.5}>
                    <CircularProgress size={28} />
                    <Typography sx={{ color: "#334155" }}>
                      Analyse en cours...
                    </Typography>
                  </Stack>
                </Card>
              ) : !result ? (
                <Card
                  sx={{
                    minHeight: 220,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    textAlign: "center",
                    p: 3,
                    border: "1px dashed #CBD5E1",
                    boxShadow: "none",
                    bgcolor: "#FFFFFF",
                  }}
                >
                  <Stack spacing={1.25} alignItems="center">
                    <InsightsOutlinedIcon
                      sx={{ color: "#2563EB", fontSize: 32 }}
                    />
                    <Typography
                      sx={{ color: "#0F172A", fontWeight: 750 }}
                    >
                      Prêt pour une nouvelle analyse
                    </Typography>
                    <Typography
                      variant="body2"
                      sx={{ color: "#64748B", maxWidth: 340 }}
                    >
                      Renseignez la transaction ou sélectionnez un scénario,
                      puis lancez l’analyse pour consulter le verdict.
                    </Typography>
                  </Stack>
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

                      <Stack
                        direction="row"
                        spacing={1}
                        flexWrap="wrap"
                        useFlexGap
                      >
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
                          sx={{
                            bgcolor: actionColor,
                            color: "#FFFFFF",
                            fontWeight: 800,
                          }}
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
                            {hasDetectorSignals
                              ? "Aucun signal n'atteint le seuil de revue"
                              : "Aucun signal de fraude détecté"}
                          </Typography>
                        ) : (
                          <Stack spacing={1}>
                            {result.reasons.map((reason) => {
                              const severityColor =
                                SEVERITY_STYLES[reason.severity] || "#334155";
                              return (
                                <Paper
                                  key={`${reason.code}-${reason.severity}`}
                                  sx={{
                                    p: 1.5,
                                    border: "1px solid #E2E8F0",
                                    borderLeft: `4px solid ${severityColor}`,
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
                                        bgcolor: severityColor,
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
                              );
                            })}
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
                                <Stack spacing={0.75}>
                                  <Stack
                                    direction="row"
                                    justifyContent="space-between"
                                    spacing={1}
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
                                        detector.triggered
                                          ? "Actif"
                                          : "Inactif"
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
                                  {(detector.signals || []).length ? (
                                    <Stack
                                      direction="row"
                                      spacing={0.5}
                                      flexWrap="wrap"
                                      useFlexGap
                                    >
                                      {detector.signals.map((signal) => (
                                        <Chip
                                          key={signal}
                                          label={signal}
                                          size="small"
                                          sx={{
                                            height: 20,
                                            fontSize: 11,
                                            bgcolor: "#EFF6FF",
                                            color: "#1D4ED8",
                                          }}
                                        />
                                      ))}
                                    </Stack>
                                  ) : (
                                    <Typography
                                      variant="caption"
                                      sx={{ color: "#64748B" }}
                                    >
                                      —
                                    </Typography>
                                  )}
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
            </Stack>
          </Grid>
        </Grid>
      </Box>
    </Box>
  );
}

export default UserDashboard;
