import React from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AppBar,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Container,
  Divider,
  Grid,
  LinearProgress,
  Paper,
  Stack,
  Toolbar,
  Typography,
} from "@mui/material";
import ArrowForwardRoundedIcon from "@mui/icons-material/ArrowForwardRounded";
import CheckCircleOutlineRoundedIcon from "@mui/icons-material/CheckCircleOutlineRounded";
import InsightsOutlinedIcon from "@mui/icons-material/InsightsOutlined";
import RuleOutlinedIcon from "@mui/icons-material/RuleOutlined";
import SecurityRoundedIcon from "@mui/icons-material/SecurityRounded";
import authService from "./authService";

const CAPABILITIES = [
  {
    icon: <SecurityRoundedIcon color="primary" />,
    title: "4 détecteurs spécialisés",
    description:
      "Pass-through, SIM swap, ingénierie sociale et collusion agent.",
  },
  {
    icon: <InsightsOutlinedIcon color="primary" />,
    title: "Score explicable de 0 à 100",
    description:
      "Chaque décision s’appuie sur des signaux lisibles et hiérarchisés.",
  },
  {
    icon: <RuleOutlinedIcon color="primary" />,
    title: "Revue analyste centralisée",
    description:
      "Les transactions à risque sont regroupées dans une file de qualification.",
  },
];

const PREVIEW_DETECTORS = [
  "Pass-through",
  "SIM Swap",
  "Ingénierie sociale",
  "Collusion agent",
];

function HomePage() {
  const navigate = useNavigate();
  const role = authService.isAuthenticated()
    ? authService.getCurrentRole()
    : null;

  const openWorkspace = () => {
    navigate(role === "admin" ? "/admin" : "/dashboard");
  };

  return (
    <Box sx={{ minHeight: "100vh", bgcolor: "#F8FAFC" }}>
      <AppBar
        position="sticky"
        color="transparent"
        elevation={0}
        sx={{
          bgcolor: "rgba(255, 255, 255, 0.94)",
          borderBottom: "1px solid #E2E8F0",
          backdropFilter: "blur(12px)",
        }}
      >
        <Toolbar
          sx={{
            maxWidth: 1240,
            width: "100%",
            mx: "auto",
            px: { xs: 2, md: 3 },
            justifyContent: "space-between",
          }}
        >
          <Box>
            <Typography
              sx={{ color: "#0F172A", fontWeight: 800, lineHeight: 1.15 }}
            >
              Détection de fraude
            </Typography>
            <Typography variant="caption" sx={{ color: "#64748B" }}>
              Paiements mobiles
            </Typography>
          </Box>

          <Stack direction="row" alignItems="center" spacing={1}>
            <Chip
              label="API v2"
              size="small"
              sx={{
                bgcolor: "#DCFCE7",
                color: "#15803D",
                fontWeight: 700,
              }}
            />
            {role ? (
              <Button
                onClick={openWorkspace}
                variant="contained"
                endIcon={<ArrowForwardRoundedIcon />}
                sx={{ bgcolor: "#2563EB", fontWeight: 700 }}
              >
                Tableau de bord
              </Button>
            ) : (
              <Button
                component={Link}
                to="/login"
                variant="contained"
                endIcon={<ArrowForwardRoundedIcon />}
                sx={{ bgcolor: "#2563EB", fontWeight: 700 }}
              >
                Se connecter
              </Button>
            )}
          </Stack>
        </Toolbar>
      </AppBar>

      <Container maxWidth="lg" sx={{ py: { xs: 5, md: 8 } }}>
        <Grid container spacing={{ xs: 4, md: 6 }} alignItems="center">
          <Grid item xs={12} lg={7}>
            <Stack spacing={3}>
              <Box>
                <Typography
                  variant="overline"
                  sx={{
                    color: "#2563EB",
                    fontWeight: 800,
                    letterSpacing: "0.12em",
                  }}
                >
                  Analyse transactionnelle en temps réel
                </Typography>
                <Typography
                  component="h1"
                  sx={{
                    mt: 1.5,
                    color: "#0F172A",
                    fontSize: { xs: 36, md: 52 },
                    lineHeight: 1.08,
                    fontWeight: 850,
                    letterSpacing: "-0.03em",
                    maxWidth: 760,
                  }}
                >
                  Détection de fraude pour les paiements mobiles
                </Typography>
                <Typography
                  sx={{
                    mt: 2.5,
                    color: "#475569",
                    fontSize: { xs: 16, md: 19 },
                    lineHeight: 1.65,
                    maxWidth: 680,
                  }}
                >
                  Évaluez chaque transaction, comprenez les signaux à risque et
                  documentez la décision de revue dans un même cockpit.
                </Typography>
              </Box>

              <Stack direction="row" spacing={1.5} flexWrap="wrap" useFlexGap>
                <Button
                  component={role ? "button" : Link}
                  to={role ? undefined : "/login"}
                  onClick={role ? openWorkspace : undefined}
                  variant="contained"
                  size="large"
                  endIcon={<ArrowForwardRoundedIcon />}
                  sx={{
                    px: 2.75,
                    py: 1.25,
                    bgcolor: "#2563EB",
                    fontWeight: 800,
                    "&:hover": { bgcolor: "#1D4ED8" },
                  }}
                >
                  {role ? "Ouvrir le tableau de bord" : "Se connecter"}
                </Button>
                <Button
                  component="a"
                  href="/openapi.json"
                  target="_blank"
                  rel="noopener noreferrer"
                  variant="outlined"
                  size="large"
                  sx={{
                    px: 2.5,
                    py: 1.25,
                    color: "#334155",
                    borderColor: "#CBD5E1",
                    fontWeight: 700,
                    "&:hover": { borderColor: "#94A3B8" },
                  }}
                >
                  Documentation API
                </Button>
              </Stack>

              <Paper
                elevation={0}
                sx={{
                  p: 1.5,
                  border: "1px solid #E2E8F0",
                  bgcolor: "#FFFFFF",
                  maxWidth: 650,
                }}
              >
                <Stack direction="row" spacing={1} alignItems="center">
                  <CheckCircleOutlineRoundedIcon
                    sx={{ color: "#16A34A", fontSize: 18 }}
                  />
                  <Typography variant="body2" sx={{ color: "#475569" }}>
                    Jeton d’accès conservé en mémoire — aucun token dans le
                    stockage du navigateur.
                  </Typography>
                </Stack>
              </Paper>

              <Divider sx={{ borderColor: "#E2E8F0" }} />

              <Stack spacing={2}>
                {CAPABILITIES.map((capability) => (
                  <Stack
                    key={capability.title}
                    direction="row"
                    spacing={1.5}
                    alignItems="flex-start"
                  >
                    <Box
                      sx={{
                        width: 36,
                        height: 36,
                        borderRadius: 2,
                        bgcolor: "#EFF6FF",
                        display: "grid",
                        placeItems: "center",
                        flexShrink: 0,
                      }}
                    >
                      {capability.icon}
                    </Box>
                    <Box>
                      <Typography sx={{ color: "#0F172A", fontWeight: 750 }}>
                        {capability.title}
                      </Typography>
                      <Typography
                        variant="body2"
                        sx={{ color: "#64748B", mt: 0.25 }}
                      >
                        {capability.description}
                      </Typography>
                    </Box>
                  </Stack>
                ))}
              </Stack>
            </Stack>
          </Grid>

          <Grid item xs={12} lg={5}>
            <Card
              sx={{
                overflow: "hidden",
                boxShadow: "0 24px 60px rgba(15, 23, 42, 0.12)",
                border: "1px solid #E2E8F0",
              }}
            >
              <Box
                sx={{
                  px: 2.5,
                  py: 1.75,
                  bgcolor: "#0F172A",
                  color: "#FFFFFF",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                }}
              >
                <Typography variant="body2" sx={{ fontWeight: 700 }}>
                  Aperçu du cockpit
                </Typography>
                <Chip
                  label="Indicatif"
                  size="small"
                  sx={{
                    bgcolor: "rgba(255,255,255,0.12)",
                    color: "#E2E8F0",
                  }}
                />
              </Box>

              <CardContent sx={{ p: 2.5 }}>
                <Stack spacing={2.5}>
                  <Box>
                    <Stack
                      direction="row"
                      justifyContent="space-between"
                      alignItems="flex-end"
                    >
                      <Box>
                        <Typography variant="caption" sx={{ color: "#64748B" }}>
                          Score de risque
                        </Typography>
                        <Typography
                          sx={{
                            color: "#0F172A",
                            fontSize: 38,
                            fontWeight: 850,
                            lineHeight: 1.1,
                          }}
                        >
                          18
                          <Typography
                            component="span"
                            sx={{
                              color: "#64748B",
                              fontSize: 16,
                              fontWeight: 600,
                            }}
                          >
                            /100
                          </Typography>
                        </Typography>
                      </Box>
                      <Chip
                        label="APPROVE"
                        sx={{
                          bgcolor: "#DCFCE7",
                          color: "#15803D",
                          fontWeight: 800,
                        }}
                      />
                    </Stack>
                    <LinearProgress
                      variant="determinate"
                      value={18}
                      sx={{
                        mt: 1.5,
                        height: 8,
                        borderRadius: 4,
                        bgcolor: "#E2E8F0",
                        "& .MuiLinearProgress-bar": {
                          bgcolor: "#16A34A",
                        },
                      }}
                    />
                  </Box>

                  <Stack direction="row" spacing={1}>
                    <Chip
                      label="ALLOW"
                      size="small"
                      sx={{
                        bgcolor: "#16A34A",
                        color: "#FFFFFF",
                        fontWeight: 700,
                      }}
                    />
                    <Chip
                      label="18 ms"
                      size="small"
                      variant="outlined"
                      sx={{ color: "#475569" }}
                    />
                    <Chip
                      label="API v2"
                      size="small"
                      variant="outlined"
                      sx={{ color: "#475569" }}
                    />
                  </Stack>

                  <Divider sx={{ borderColor: "#E2E8F0" }} />

                  <Box>
                    <Typography
                      variant="body2"
                      sx={{ color: "#334155", fontWeight: 700, mb: 1 }}
                    >
                      Détecteurs
                    </Typography>
                    <Box
                      sx={{
                        display: "grid",
                        gridTemplateColumns: "1fr 1fr",
                        gap: 1,
                      }}
                    >
                      {PREVIEW_DETECTORS.map((detector) => (
                        <Paper
                          key={detector}
                          elevation={0}
                          sx={{
                            p: 1.25,
                            border: "1px solid #E2E8F0",
                            bgcolor: "#F8FAFC",
                          }}
                        >
                          <Typography
                            variant="caption"
                            sx={{
                              color: "#0F172A",
                              fontWeight: 700,
                              display: "block",
                            }}
                          >
                            {detector}
                          </Typography>
                          <Typography
                            variant="caption"
                            sx={{ color: "#16A34A", fontWeight: 700 }}
                          >
                            Inactif
                          </Typography>
                        </Paper>
                      ))}
                    </Box>
                  </Box>

                  <Typography variant="caption" sx={{ color: "#94A3B8" }}>
                    Aperçu indicatif de l’interface d’analyse.
                  </Typography>
                </Stack>
              </CardContent>
            </Card>
          </Grid>
        </Grid>
      </Container>
    </Box>
  );
}

export default HomePage;
