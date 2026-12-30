import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import apiClient from "./apiClient";
import authService from "./authService";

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

function validatePassword(password) {
  if (password.length < 12) {
    return "Le mot de passe doit contenir au moins 12 caractères.";
  }
  if (!/[A-Z]/.test(password)) {
    return "Le mot de passe doit contenir une majuscule.";
  }
  if (!/[a-z]/.test(password)) {
    return "Le mot de passe doit contenir une minuscule.";
  }
  if (!/[0-9]/.test(password)) {
    return "Le mot de passe doit contenir un chiffre.";
  }
  if (!/[^A-Za-z0-9]/.test(password)) {
    return "Le mot de passe doit contenir un caractère spécial.";
  }
  return null;
}

function ChangePasswordPage({ onPasswordChanged }) {
  const navigate = useNavigate();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const mustChangePassword = authService.getMustChangePassword();

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");

    if (newPassword !== confirmPassword) {
      setError("Les deux nouveaux mots de passe ne correspondent pas.");
      return;
    }

    const strengthError = validatePassword(newPassword);
    if (strengthError) {
      setError(strengthError);
      return;
    }

    if (currentPassword === newPassword) {
      setError("Le nouveau mot de passe doit être différent de l'actuel.");
      return;
    }

    setLoading(true);
    try {
      const response = await apiClient.post("/v2/auth/change-password", {
        current_password: currentPassword,
        new_password: newPassword,
      });
      const session = authService.saveAuthSession(response.data);
      onPasswordChanged(session);
    } catch (submitError) {
      setError(
        submitError.response?.data?.error ||
          submitError.response?.data?.message ||
          "Erreur lors du changement de mot de passe"
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <Box
      sx={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        bgcolor: "#F8FAFC",
        p: 2,
      }}
    >
      <Card sx={{ width: "100%", maxWidth: 460 }}>
        <CardContent sx={{ p: 4 }}>
          <Stack spacing={2.5} component="form" onSubmit={handleSubmit}>
            <Box>
              <Typography
                variant="overline"
                sx={{ color: "#64748B", fontWeight: 700 }}
              >
                Sécurité du compte
              </Typography>
              <Typography
                variant="h5"
                sx={{ color: "#0F172A", fontWeight: 800, mt: 0.5 }}
              >
                Changement de mot de passe
              </Typography>
              <Typography variant="body2" sx={{ color: "#334155", mt: 1 }}>
                Pour continuer, choisissez un mot de passe personnel. Il doit
                contenir au moins 12 caractères, une majuscule, une minuscule,
                un chiffre et un caractère spécial.
              </Typography>
            </Box>

            <TextField
              label="Mot de passe actuel"
              type="password"
              value={currentPassword}
              onChange={(event) => setCurrentPassword(event.target.value)}
              fullWidth
              required
              autoComplete="current-password"
              sx={FIELD_SX}
            />

            <TextField
              label="Nouveau mot de passe"
              type="password"
              value={newPassword}
              onChange={(event) => setNewPassword(event.target.value)}
              fullWidth
              required
              autoComplete="new-password"
              sx={FIELD_SX}
            />

            <TextField
              label="Confirmer le nouveau mot de passe"
              type="password"
              value={confirmPassword}
              onChange={(event) => setConfirmPassword(event.target.value)}
              fullWidth
              required
              autoComplete="new-password"
              sx={FIELD_SX}
            />

            {error && (
              <Alert severity="error" sx={{ border: "1px solid #FECACA" }}>
                {error}
              </Alert>
            )}

            <Button
              type="submit"
              variant="contained"
              disabled={
                loading ||
                !currentPassword ||
                !newPassword ||
                !confirmPassword
              }
              fullWidth
              sx={{
                py: 1.4,
                bgcolor: "#2563EB",
                fontWeight: 800,
                "&:hover": { bgcolor: "#1D4ED8" },
              }}
            >
              {loading ? "Enregistrement..." : "Changer le mot de passe"}
            </Button>
            {!mustChangePassword && (
              <Button
                type="button"
                variant="text"
                onClick={() => navigate(-1)}
                sx={{ color: "#475569" }}
              >
                Retour
              </Button>
            )}
          </Stack>
        </CardContent>
      </Card>
    </Box>
  );
}

export default ChangePasswordPage;
