import React, { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import apiClient from "./apiClient";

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

function MfaPanel() {
  const [enabled, setEnabled] = useState(false);
  const [setupData, setSetupData] = useState(null);
  const [code, setCode] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  const loadStatus = useCallback(async () => {
    try {
      const response = await apiClient.get("/v2/auth/mfa/status");
      setEnabled(Boolean(response.data.mfa_enabled));
    } catch (loadError) {
      setError(
        loadError.response?.data?.error ||
          "Erreur de chargement du statut MFA"
      );
    }
  }, []);

  useEffect(() => {
    loadStatus();
  }, [loadStatus]);

  const normalizeCode = (value) =>
    value.replace(/\D/g, "").slice(0, 6);

  const startSetup = async () => {
    setError("");
    setMessage("");
    setCode("");
    setLoading(true);
    try {
      const response = await apiClient.post("/v2/auth/mfa/setup");
      setSetupData(response.data);
    } catch (setupError) {
      setError(
        setupError.response?.data?.error ||
          "Erreur lors de la configuration MFA"
      );
    } finally {
      setLoading(false);
    }
  };

  const enableMfa = async (event) => {
    event.preventDefault();
    setError("");
    setMessage("");
    setLoading(true);
    try {
      await apiClient.post("/v2/auth/mfa/enable", { code });
      setEnabled(true);
      setSetupData(null);
      setCode("");
      setMessage(
        "MFA activée. Un code sera demandé à chaque connexion."
      );
    } catch (enableError) {
      setError(
        enableError.response?.data?.error ||
          "Code MFA invalide"
      );
    } finally {
      setLoading(false);
    }
  };

  const disableMfa = async (event) => {
    event.preventDefault();
    setError("");
    setMessage("");
    setLoading(true);
    try {
      await apiClient.post("/v2/auth/mfa/disable", {
        current_password: currentPassword,
        code,
      });
      setEnabled(false);
      setCurrentPassword("");
      setCode("");
      setMessage("MFA désactivée.");
    } catch (disableError) {
      setError(
        disableError.response?.data?.error ||
          "Erreur lors de la désactivation MFA"
      );
    } finally {
      setLoading(false);
    }
  };

  const copySecret = async () => {
    if (setupData?.secret && navigator.clipboard) {
      try {
        await navigator.clipboard.writeText(setupData.secret);
      } catch (copyError) {
        // Ignore clipboard errors; the secret remains visible.
      }
    }
  };

  return (
    <Card>
      <CardContent>
        <Stack spacing={2}>
          <Stack
            direction="row"
            justifyContent="space-between"
            alignItems="center"
          >
            <Typography sx={{ color: "#0F172A", fontWeight: 800 }}>
              Authentification à deux facteurs (MFA)
            </Typography>
            <Chip
              size="small"
              label={enabled ? "Activée" : "Désactivée"}
              sx={{
                bgcolor: enabled ? "#DCFCE7" : "#F1F5F9",
                color: enabled ? "#15803D" : "#475569",
                fontWeight: 700,
              }}
            />
          </Stack>

          <Typography variant="body2" sx={{ color: "#334155" }}>
            Ajoutez un code TOTP généré par une application
            d'authentification compatible à chaque connexion.
          </Typography>

          {message && <Alert severity="success">{message}</Alert>}
          {error && <Alert severity="error">{error}</Alert>}

          {enabled ? (
            <Box component="form" onSubmit={disableMfa}>
              <Stack spacing={2}>
                <TextField
                  label="Mot de passe actuel"
                  type="password"
                  size="small"
                  value={currentPassword}
                  onChange={(event) =>
                    setCurrentPassword(event.target.value)
                  }
                  required
                  autoComplete="current-password"
                  sx={FIELD_SX}
                />
                <TextField
                  label="Code MFA (6 chiffres)"
                  size="small"
                  value={code}
                  onChange={(event) =>
                    setCode(normalizeCode(event.target.value))
                  }
                  required
                  inputProps={{ inputMode: "numeric", maxLength: 6 }}
                  sx={FIELD_SX}
                />
                <Button
                  type="submit"
                  variant="outlined"
                  color="error"
                  disabled={
                    loading || code.length !== 6 || !currentPassword
                  }
                >
                  {loading ? "Désactivation..." : "Désactiver la MFA"}
                </Button>
              </Stack>
            </Box>
          ) : setupData ? (
            <Box component="form" onSubmit={enableMfa}>
              <Stack spacing={2}>
                <Alert severity="info">
                  Ajoutez cette clé dans votre application
                  d'authentification, puis saisissez le code généré.
                </Alert>
                <Box>
                  <Typography
                    variant="caption"
                    sx={{ color: "#64748B" }}
                  >
                    Clé secrète
                  </Typography>
                  <Stack
                    direction="row"
                    spacing={1}
                    alignItems="center"
                  >
                    <Box
                      component="code"
                      sx={{
                        flex: 1,
                        p: 1,
                        bgcolor: "#F8FAFC",
                        border: "1px solid #CBD5E1",
                        borderRadius: 1,
                        wordBreak: "break-all",
                        fontFamily: "Consolas, Menlo, monospace",
                        fontSize: 12,
                        color: "#0F172A",
                      }}
                    >
                      {setupData.secret}
                    </Box>
                    <Button
                      size="small"
                      variant="outlined"
                      onClick={copySecret}
                    >
                      Copier
                    </Button>
                  </Stack>
                </Box>
                <Box>
                  <Typography
                    variant="caption"
                    sx={{ color: "#64748B" }}
                  >
                    URI otpauth
                  </Typography>
                  <Box
                    component="code"
                    sx={{
                      display: "block",
                      p: 1,
                      bgcolor: "#F8FAFC",
                      border: "1px solid #CBD5E1",
                      borderRadius: 1,
                      wordBreak: "break-all",
                      fontFamily: "Consolas, Menlo, monospace",
                      fontSize: 11,
                      color: "#0F172A",
                    }}
                  >
                    {setupData.otpauth_uri}
                  </Box>
                </Box>
                <TextField
                  label="Code MFA (6 chiffres)"
                  size="small"
                  value={code}
                  onChange={(event) =>
                    setCode(normalizeCode(event.target.value))
                  }
                  required
                  inputProps={{ inputMode: "numeric", maxLength: 6 }}
                  sx={FIELD_SX}
                />
                <Button
                  type="submit"
                  variant="contained"
                  disabled={loading || code.length !== 6}
                  sx={{ bgcolor: "#2563EB", fontWeight: 700 }}
                >
                  {loading ? "Activation..." : "Activer la MFA"}
                </Button>
              </Stack>
            </Box>
          ) : (
            <Button
              variant="contained"
              onClick={startSetup}
              disabled={loading}
              sx={{ alignSelf: "flex-start", bgcolor: "#2563EB" }}
            >
              {loading ? "Préparation..." : "Configurer la MFA"}
            </Button>
          )}
        </Stack>
      </CardContent>
    </Card>
  );
}

export default MfaPanel;
