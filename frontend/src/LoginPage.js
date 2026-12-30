import React, { useState } from "react";
import { Link } from "react-router-dom";
import {
  Alert,
  Box,
  Button,
  Divider,
  IconButton,
  InputAdornment,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import ArrowBackRoundedIcon from "@mui/icons-material/ArrowBackRounded";
import InsightsOutlinedIcon from "@mui/icons-material/InsightsOutlined";
import LockOutlinedIcon from "@mui/icons-material/LockOutlined";
import RuleOutlinedIcon from "@mui/icons-material/RuleOutlined";
import SecurityRoundedIcon from "@mui/icons-material/SecurityRounded";
import VpnKeyOutlinedIcon from "@mui/icons-material/VpnKeyOutlined";
import VisibilityOffOutlinedIcon from "@mui/icons-material/VisibilityOffOutlined";
import VisibilityOutlinedIcon from "@mui/icons-material/VisibilityOutlined";

const LOGIN_POINTS = [
  {
    icon: <SecurityRoundedIcon />,
    title: "Analyse de risque structurée",
    description:
      "Quatre détecteurs spécialisés et un score de risque explicable.",
  },
  {
    icon: <InsightsOutlinedIcon />,
    title: "Décision lisible",
    description:
      "Approve, review ou decline avec action recommandée et latence.",
  },
  {
    icon: <RuleOutlinedIcon />,
    title: "Revue opérationnelle",
    description:
      "File de qualification et décisions analyste documentées.",
  },
];

const LoginPage = ({
  onLogin,
  onVerifyMfa,
  onOidcLogin,
  oidcEnabled,
  error,
}) => {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [mfaRequired, setMfaRequired] = useState(false);
  const [mfaToken, setMfaToken] = useState("");
  const [mfaCode, setMfaCode] = useState("");
  const [loading, setLoading] = useState(false);

  const handleLogin = async (event) => {
    event.preventDefault();

    if (!email || !password || loading) {
      return;
    }

    setLoading(true);

    try {
      const result = await onLogin(email, password);
      if (result?.mfaRequired) {
        setMfaToken(result.mfaToken);
        setMfaRequired(true);
        setMfaCode("");
      }
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyMfa = async (event) => {
    event.preventDefault();

    if (!mfaCode || mfaCode.length !== 6 || loading) {
      return;
    }

    setLoading(true);

    try {
      await onVerifyMfa(mfaToken, mfaCode);
    } finally {
      setLoading(false);
    }
  };

  const cancelMfa = () => {
    setMfaRequired(false);
    setMfaToken("");
    setMfaCode("");
  };

  return (
    <Box
      sx={{
        minHeight: "100vh",
        display: "grid",
        gridTemplateColumns: { xs: "1fr", lg: "5fr 7fr" },
        bgcolor: "#F8FAFC",
      }}
    >
      <Box
        sx={{
          display: { xs: "none", lg: "flex" },
          flexDirection: "column",
          justifyContent: "space-between",
          p: 6,
          bgcolor: "#0F172A",
          color: "#FFFFFF",
          backgroundImage:
            "radial-gradient(circle at 20% 20%, rgba(37, 99, 235, 0.38), transparent 38%), linear-gradient(145deg, #0F172A 0%, #172554 100%)",
        }}
      >
        <Box>
          <Typography
            variant="overline"
            sx={{
              color: "#93C5FD",
              fontWeight: 800,
              letterSpacing: "0.14em",
            }}
          >
            Plateforme d’analyse transactionnelle
          </Typography>
          <Typography
            component="h1"
            sx={{
              mt: 2,
              fontSize: 42,
              lineHeight: 1.1,
              fontWeight: 850,
              letterSpacing: "-0.03em",
              maxWidth: 520,
            }}
          >
            Détection de fraude pour les paiements mobiles
          </Typography>
          <Typography
            sx={{
              mt: 2.5,
              color: "#CBD5E1",
              fontSize: 17,
              lineHeight: 1.65,
              maxWidth: 500,
            }}
          >
            Un espace de travail unique pour évaluer les transactions,
            comprendre les signaux et documenter les décisions.
          </Typography>
        </Box>

        <Stack spacing={2.5} sx={{ my: 6 }}>
          {LOGIN_POINTS.map((point) => (
            <Stack key={point.title} direction="row" spacing={1.5}>
              <Box
                sx={{
                  width: 38,
                  height: 38,
                  borderRadius: 2,
                  bgcolor: "rgba(255,255,255,0.08)",
                  color: "#93C5FD",
                  display: "grid",
                  placeItems: "center",
                  flexShrink: 0,
                }}
              >
                {point.icon}
              </Box>
              <Box>
                <Typography sx={{ fontWeight: 750 }}>
                  {point.title}
                </Typography>
                <Typography
                  variant="body2"
                  sx={{ color: "#94A3B8", mt: 0.25 }}
                >
                  {point.description}
                </Typography>
              </Box>
            </Stack>
          ))}
        </Stack>

        <Typography variant="caption" sx={{ color: "#94A3B8" }}>
          Accès protégé — jeton d’accès conservé uniquement en mémoire.
        </Typography>
      </Box>

      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          px: { xs: 2, md: 4 },
          py: { xs: 4, md: 6 },
        }}
      >
        <Paper
          elevation={0}
          sx={{
            width: "100%",
            maxWidth: 440,
            p: { xs: 3, sm: 4 },
            border: "1px solid #E2E8F0",
            boxShadow: "0 18px 45px rgba(15, 23, 42, 0.08)",
          }}
        >
          <Stack
            key={mfaRequired ? "mfa" : "login"}
            spacing={3}
            component="form"
            onSubmit={mfaRequired ? handleVerifyMfa : handleLogin}
          >
            <Box>
              <Typography
                sx={{
                  color: "#0F172A",
                  fontSize: 28,
                  fontWeight: 850,
                  letterSpacing: "-0.02em",
                }}
              >
                {mfaRequired ? "Vérification en deux étapes" : "Connexion"}
              </Typography>
              <Typography sx={{ color: "#64748B", mt: 0.75 }}>
                {mfaRequired
                  ? "Saisissez le code à 6 chiffres généré par votre application d'authentification."
                  : "Accédez à votre espace de travail."}
              </Typography>
            </Box>

            {error && (
              <Alert severity="error" sx={{ border: "1px solid #FECACA" }}>
                {error}
              </Alert>
            )}

            {mfaRequired ? (
              <TextField
                label="Code de vérification"
                value={mfaCode}
                onChange={(event) =>
                  setMfaCode(
                    event.target.value.replace(/\D/g, "").slice(0, 6)
                  )
                }
                fullWidth
                required
                autoFocus
                placeholder="123456"
                inputProps={{ inputMode: "numeric", maxLength: 6 }}
              />
            ) : (
              <Stack spacing={2}>
              <TextField
                label="Adresse e-mail"
                type="email"
                size="small"
                placeholder="nom@entreprise.com"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                fullWidth
                required
                autoComplete="username"
              />

              <TextField
                label="Mot de passe"
                type={showPassword ? "text" : "password"}
                size="small"
                placeholder="Votre mot de passe"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                fullWidth
                required
                autoComplete="current-password"
                InputProps={{
                  endAdornment: (
                    <InputAdornment position="end">
                      <IconButton
                        onClick={() => setShowPassword((current) => !current)}
                        edge="end"
                        aria-label={
                          showPassword
                            ? "Masquer le mot de passe"
                            : "Afficher le mot de passe"
                        }
                      >
                        {showPassword ? (
                          <VisibilityOffOutlinedIcon />
                        ) : (
                          <VisibilityOutlinedIcon />
                        )}
                      </IconButton>
                    </InputAdornment>
                  ),
                }}
              />
              </Stack>
            )}

            <Button
              type="submit"
              variant="contained"
              disabled={loading || (mfaRequired && mfaCode.length !== 6)}
              fullWidth
              startIcon={<LockOutlinedIcon />}
              sx={{
                py: 1.25,
                bgcolor: "#2563EB",
                fontWeight: 800,
                "&:hover": { bgcolor: "#1D4ED8" },
              }}
            >
              {loading
                ? mfaRequired
                  ? "Vérification..."
                  : "Connexion en cours..."
                : mfaRequired
                ? "Vérifier le code"
                : "Se connecter"}
            </Button>

            {mfaRequired ? (
              <Button
                type="button"
                variant="text"
                onClick={cancelMfa}
                sx={{
                  color: "#475569",
                  fontWeight: 700,
                  alignSelf: "center",
                }}
              >
                Annuler
              </Button>
            ) : (
              <>
                {oidcEnabled && (
                  <>
                    <Divider sx={{ color: "#64748B", fontSize: 13 }}>
                      ou
                    </Divider>
                    <Button
                      type="button"
                      variant="outlined"
                      onClick={onOidcLogin}
                      fullWidth
                      startIcon={<VpnKeyOutlinedIcon />}
                      sx={{
                        py: 1.15,
                        borderColor: "#CBD5E1",
                        color: "#0F172A",
                        fontWeight: 750,
                        "&:hover": {
                          borderColor: "#2563EB",
                          bgcolor: "#EFF6FF",
                        },
                      }}
                    >
                      Continuer avec le SSO de l'entreprise
                    </Button>
                  </>
                )}

                <Typography
                  variant="body2"
                  sx={{ color: "#64748B", textAlign: "center" }}
                >
                  Mot de passe oublié ? Contactez votre administrateur.
                </Typography>

                <Button
                  component={Link}
                  to="/"
                  variant="text"
                  startIcon={<ArrowBackRoundedIcon />}
                  sx={{
                    color: "#475569",
                    fontWeight: 700,
                    alignSelf: "center",
                  }}
                >
                  Retour à l’accueil
                </Button>
              </>
            )}
          </Stack>
        </Paper>
      </Box>
    </Box>
  );
};

export default LoginPage;
