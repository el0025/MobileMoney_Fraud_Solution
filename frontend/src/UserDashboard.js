// frontend/src/UserDashboard.js
import React, { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import {
  TextField,
  Button,
  Typography,
  Container,
  Card,
  CardContent,
  Grid,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  CircularProgress,
  Alert,
  AlertTitle,
  Chip,
  Box
} from "@mui/material";
import apiClient from "./apiClient";
import authService from "./authService";

import {
  CheckCircle,
  Cancel,
  Warning,
  Analytics,
  History as HistoryIcon,
  Download,
  Logout,
  Visibility,
  Delete,
  Security
} from "@mui/icons-material";

function UserDashboard({
  handleLogout,
  handleDownloadReport
}) {
  const navigate = useNavigate();
  const currentRole = authService.getCurrentRole();
  const canUseAdminFeatures = currentRole === "admin";
  
  // État initial complet
  const [transaction, setTransaction] = useState({
    Amount: "",
    Transaction_Type: "TRANSFER",
    Origin_ID: "",
    Destination_ID: "0",
    User_ID: "",
    Device_ID: "web_browser"
  });

  const [result, setResult] = useState(null);
  const [transactionHistory, setTransactionHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);

  // Charger l'historique au démarrage
  useEffect(() => {
    if (canUseAdminFeatures) {
      fetchUserHistory();
    }
  }, [canUseAdminFeatures]);

  const fetchUserHistory = async () => {
    if (!canUseAdminFeatures) {
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const response = await apiClient.get("/transactions?page=1&per_page=10");
      if (response.data.transactions) {
        setTransactionHistory(response.data.transactions);
        setSuccess(`✅ ${response.data.transactions.length} transactions chargées`);
        setTimeout(() => setSuccess(null), 3000);
      }
    } catch (error) {
      console.error("❌ Erreur chargement historique:", error);
      setError("Impossible de charger l'historique des transactions");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    
    // Validation professionnelle
    const validationErrors = [];
    
    if (!transaction.Amount || parseFloat(transaction.Amount) <= 0) {
      validationErrors.push("Le montant doit être positif");
    }
    
    if (!transaction.Origin_ID || parseInt(transaction.Origin_ID) <= 0) {
      validationErrors.push("L'ID d'origine est requis (minimum 1)");
    }
    
    if (transaction.Destination_ID === "" || parseInt(transaction.Destination_ID) < 0) {
      validationErrors.push("L'ID de destination est requis (0 si inconnu)");
    }
    
    if (validationErrors.length > 0) {
      setError(`Erreurs de validation:\n${validationErrors.join("\n")}`);
      return;
    }
    
    // Préparation des données pour le backend
    const backendData = {
      Amount: parseFloat(transaction.Amount),
      Transaction_Type: transaction.Transaction_Type.toUpperCase(),
      Origin_ID: parseInt(transaction.Origin_ID),
      Destination_ID: parseInt(transaction.Destination_ID || 0),
      user_id: transaction.User_ID || `user_${transaction.Origin_ID}`,
      device_id: transaction.Device_ID || "web_browser",
      country: "SN"
    };
    
    console.log("📤 Données envoyées au backend:", backendData);
    
    setSubmitting(true);
    try {
      const response = await apiClient.post("/predict", backendData);
      console.log("📥 Réponse du backend:", response.data);
      setResult(response.data);
      setSuccess("✅ Transaction analysée avec succès !");
      
      // Recharger l'historique
      await fetchUserHistory();
      
      // Réinitialiser le formulaire
      setTransaction({
        Amount: "",
        Transaction_Type: "TRANSFER",
        Origin_ID: "",
        Destination_ID: "0",
        User_ID: "",
        Device_ID: "web_browser"
      });
      
    } catch (error) {
      console.error("❌ Erreur complète:", error);
      const errorMsg = error.response?.data?.error || 
                      error.response?.data?.message || 
                      error.message ||
                      "Erreur de connexion au serveur";
      setError(`Erreur de soumission: ${errorMsg}`);
    } finally {
      setSubmitting(false);
    }
  };

  const clearHistory = async () => {
    if (!canUseAdminFeatures) {
      return;
    }

    if (window.confirm("⚠️ Supprimer tout l'historique ? Cette action est irréversible.")) {
      try {
        await apiClient.delete("/delete-transactions");
        setTransactionHistory([]);
        setSuccess("✅ Historique supprimé avec succès !");
        setTimeout(() => setSuccess(null), 3000);
      } catch (error) {
        console.error("Erreur suppression:", error);
        setError("Erreur lors de la suppression de l'historique");
      }
    }
  };

  // Fonction pour tester rapidement
  const fillTestData = (type) => {
    const testData = {
      legit: {
        Amount: "1500",
        Transaction_Type: "TRANSFER",
        Origin_ID: "1001",
        Destination_ID: "2001",
        User_ID: "client_001",
        Device_ID: "mobile_app"
      },
      suspect: {
        Amount: "95000",
        Transaction_Type: "WITHDRAWAL",
        Origin_ID: "9999",
        Destination_ID: "0",
        User_ID: "user_9999",
        Device_ID: "unknown"
      },
      highRisk: {
        Amount: "250000",
        Transaction_Type: "CASH_OUT",
        Origin_ID: "7777",
        Destination_ID: "8888",
        User_ID: "suspicious_777",
        Device_ID: "new_device"
      }
    };
    
    setTransaction(testData[type]);
    setError(null);
  };

  const getFinalDecisionDisplay = () => {
    const prediction = result?.final_decision?.prediction;
    const action = result?.final_decision?.action;

    if (prediction === "Fraud" || action === "BLOCKED") {
      return {
        background: "#450a0a",
        border: "2px solid #ef4444",
        color: "#ef4444",
        icon: <Cancel />,
        label: "FRAUDE DÉTECTÉE",
        message: "Transaction bloquée - Action requise",
      };
    }

    if (prediction === "Suspicious" || action === "MANUAL_REVIEW") {
      return {
        background: "#451a03",
        border: "2px solid #f59e0b",
        color: "#f59e0b",
        icon: <Warning />,
        label: "TRANSACTION SUSPECTE",
        message: "Nécessite une revue manuelle",
      };
    }

    return {
      background: "#052e16",
      border: "2px solid #10b981",
      color: "#10b981",
      icon: <CheckCircle />,
      label: "TRANSACTION VALIDE",
      message: "Transaction approuvée - Sécurisée",
    };
  };

  const getConfidenceColor = (confidence) => {
    if (typeof confidence === "number") {
      if (confidence >= 75) {
        return "#10b981";
      }

      if (confidence >= 50) {
        return "#f59e0b";
      }

      return "#ef4444";
    }

    if (confidence === "HIGH") {
      return "#10b981";
    }

    if (confidence === "MEDIUM") {
      return "#f59e0b";
    }

    return "#ef4444";
  };

  return (
    <div style={{ backgroundColor: "#1f2937", minHeight: "100vh", padding: "20px", color: "white" }}>
      <Container maxWidth="lg">
        {/* En-tête avec boutons */}
        <Box sx={{ display: "flex", justifyContent: "space-between", alignItems: "center", mb: 3, flexWrap: "wrap", gap: 2 }}>
          <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
            <Security sx={{ color: "#3b82f6", fontSize: 32 }} />
            <Typography variant="h5" sx={{ color: "#3b82f6", fontWeight: "bold" }}>
              Système de Détection de Fraude
            </Typography>
          </Box>
          
          <Box sx={{ display: "flex", gap: 1, flexWrap: "wrap" }}>
            <Button 
              variant="contained" 
              startIcon={<Logout />}
              onClick={handleLogout} 
              sx={{ bgcolor: "#9333ea", "&:hover": { bgcolor: "#7c3aed" } }}
            >
              Déconnexion
            </Button>
            {canUseAdminFeatures && (
              <>
            <Button 
              variant="contained" 
              startIcon={<Download />}
              onClick={handleDownloadReport} 
              sx={{ bgcolor: "#10b981", "&:hover": { bgcolor: "#059669" } }}
            >
              Rapport
            </Button>
            <Button 
              variant="contained" 
              startIcon={<Analytics />}
              onClick={() => navigate("/metrics")} 
              sx={{ bgcolor: "#f59e0b", "&:hover": { bgcolor: "#d97706" } }}
            >
              Métriques
            </Button>
            <Button 
              variant="contained" 
              startIcon={<HistoryIcon />}
              onClick={() => setShowHistory(!showHistory)} 
              sx={{ bgcolor: "#3b82f6", "&:hover": { bgcolor: "#2563eb" } }}
            >
              {showHistory ? "Masquer" : "Historique"}
            </Button>
            <Button 
              variant="contained" 
              startIcon={<Delete />}
              onClick={clearHistory}
              color="error"
            >
              Effacer
            </Button>
              </>
            )}
          </Box>
        </Box>

        {/* Boutons de test rapide */}
        <Box sx={{ display: "flex", gap: 2, mb: 3, flexWrap: "wrap" }}>
          <Typography variant="subtitle1" sx={{ color: "#94a3b8", display: "flex", alignItems: "center", gap: 1 }}>
            <Visibility /> Tests rapides :
          </Typography>
          <Chip 
            label="Transaction normale" 
            onClick={() => fillTestData("legit")}
            color="success"
            variant="outlined"
            sx={{ color: "#10b981", borderColor: "#10b981", cursor: "pointer" }}
          />
          <Chip 
            label="Transaction suspecte" 
            onClick={() => fillTestData("suspect")}
            color="warning"
            variant="outlined"
            sx={{ color: "#f59e0b", borderColor: "#f59e0b", cursor: "pointer" }}
          />
          <Chip 
            label="Haut risque" 
            onClick={() => fillTestData("highRisk")}
            color="error"
            variant="outlined"
            sx={{ color: "#ef4444", borderColor: "#ef4444", cursor: "pointer" }}
          />
        </Box>

        {/* Messages d'alerte */}
        {error && (
          <Alert severity="error" sx={{ mb: 3 }}>
            <AlertTitle>Erreur</AlertTitle>
            {error}
          </Alert>
        )}
        
        {success && (
          <Alert severity="success" sx={{ mb: 3 }}>
            {success}
          </Alert>
        )}

        {/* Formulaire de transaction */}
        <Card sx={{ bgcolor: "#2d3748", color: "white", p: 3, borderRadius: 2, mb: 4 }}>
          <CardContent>
            <Typography variant="h5" gutterBottom sx={{ color: "#22d3ee", mb: 3, display: "flex", alignItems: "center", gap: 1 }}>
              <Analytics /> Soumettre une nouvelle transaction
            </Typography>

            <form onSubmit={handleSubmit}>
              <Grid container spacing={3}>
                {/* Amount */}
                <Grid item xs={12} md={6}>
                  <TextField
                    label="Montant *"
                    name="Amount"
                    type="number"
                    value={transaction.Amount}
                    onChange={(e) => setTransaction({ ...transaction, Amount: e.target.value })}
                    required
                    fullWidth
                    InputProps={{ 
                      sx: { color: "white" },
                      inputProps: { min: "0.01", step: "0.01" }
                    }}
                    InputLabelProps={{ sx: { color: "#94a3b8" } }}
                    helperText="Montant de la transaction"
                    variant="outlined"
                  />
                </Grid>

                {/* Transaction Type */}
                <Grid item xs={12} md={6}>
                  <FormControl fullWidth required>
                    <InputLabel sx={{ color: "#94a3b8" }}>Type de transaction *</InputLabel>
                    <Select
                      value={transaction.Transaction_Type}
                      onChange={(e) => setTransaction({ ...transaction, Transaction_Type: e.target.value })}
                      sx={{ color: "white" }}
                      label="Type de transaction *"
                    >
                      <MenuItem value="TRANSFER">Transfert</MenuItem>
                      <MenuItem value="WITHDRAWAL">Retrait</MenuItem>
                      <MenuItem value="CASH_OUT">Cash Out</MenuItem>
                      <MenuItem value="CASH_IN">Cash In</MenuItem>
                      <MenuItem value="PAYMENT">Paiement</MenuItem>
                      <MenuItem value="DEBIT">Débit</MenuItem>
                    </Select>
                  </FormControl>
                </Grid>

                {/* Origin ID */}
                <Grid item xs={12} md={4}>
                  <TextField
                    label="ID Origine *"
                    name="Origin_ID"
                    type="number"
                    value={transaction.Origin_ID}
                    onChange={(e) => setTransaction({ ...transaction, Origin_ID: e.target.value })}
                    required
                    fullWidth
                    InputProps={{ 
                      sx: { color: "white" },
                      inputProps: { min: "1" }
                    }}
                    InputLabelProps={{ sx: { color: "#94a3b8" } }}
                    variant="outlined"
                  />
                </Grid>

                {/* Destination ID */}
                <Grid item xs={12} md={4}>
                  <TextField
                    label="ID Destination *"
                    name="Destination_ID"
                    type="number"
                    value={transaction.Destination_ID}
                    onChange={(e) => setTransaction({ ...transaction, Destination_ID: e.target.value })}
                    required
                    fullWidth
                    InputProps={{ 
                      sx: { color: "white" },
                      inputProps: { min: "0" }
                    }}
                    InputLabelProps={{ sx: { color: "#94a3b8" } }}
                    helperText="0 si inconnu"
                    variant="outlined"
                  />
                </Grid>

                {/* User ID */}
                <Grid item xs={12} md={4}>
                  <TextField
                    label="ID Utilisateur"
                    name="User_ID"
                    value={transaction.User_ID}
                    onChange={(e) => setTransaction({ ...transaction, User_ID: e.target.value })}
                    fullWidth
                    InputProps={{ sx: { color: "white" } }}
                    InputLabelProps={{ sx: { color: "#94a3b8" } }}
                    helperText="Pour analyse comportementale"
                    variant="outlined"
                  />
                </Grid>
              </Grid>

              {/* Bouton de soumission */}
              <Box sx={{ mt: 4, display: "flex", justifyContent: "center" }}>
                <Button 
                  type="submit" 
                  variant="contained" 
                  size="large"
                  disabled={submitting}
                  startIcon={submitting ? <CircularProgress size={20} color="inherit" /> : <Security />}
                  sx={{ 
                    bgcolor: "#2563eb", 
                    color: "white",
                    px: 6,
                    py: 1.5,
                    fontSize: "1.1rem",
                    "&:hover": { bgcolor: "#1d4ed8" },
                    "&:disabled": { bgcolor: "#4b5563" }
                  }}
                >
                  {submitting ? "Analyse en cours..." : "Analyser la transaction"}
                </Button>
              </Box>
            </form>

            {/* Résultats de l'analyse */}
            {result && (
              <Box sx={{ mt: 4 }}>
                <Typography variant="h5" sx={{ color: "#22d3ee", mb: 3, display: "flex", alignItems: "center", gap: 1 }}>
                  <Analytics /> Résultats de l'analyse
                </Typography>
                {/* Section 4: Explication intelligente */}
{result.explanation && (
  <Box sx={{ mt: 4 }}>
    <Alert severity="info" icon={<Analytics />}>
      <AlertTitle>Explication de la décision</AlertTitle>
      {result.explanation.summary && (
        <Typography sx={{ mt: 1 }}>
          {result.explanation.summary}
        </Typography>
      )}

      {result.explanation.signals && (
        <Box sx={{ mt: 2 }}>
          <Typography variant="subtitle2">Signaux détectés :</Typography>
          <ul>
            {result.explanation.signals.map((signal, idx) => (
              <li key={idx}>{signal}</li>
            ))}
          </ul>
        </Box>
      )}

      {result.explanation.reasoning && (
  <Box sx={{ mt: 2 }}>
    <Typography variant="subtitle2">AI Reasoning :</Typography>
    <ul>
      {result.explanation.reasoning.map((r, idx) => (
        <li key={idx}>{r}</li>
      ))}
    </ul>
  </Box>
)}

      {result.explanation.triggered_models && (
        <Box sx={{ mt: 1 }}>
          <Typography variant="subtitle2">
            Modèles déclenchés :
          </Typography>
          {result.explanation.triggered_models.map((m, idx) => (
            <Chip
              key={idx}
              label={m}
              sx={{ mr: 1, mt: 1 }}
              color="error"
              size="small"
            />
          ))}
        </Box>
      )}
    </Alert>
  </Box>
)}

{/* Section 5: Impact business */}
{result.business_impact && (
  <Box sx={{ mt: 4 }}>
    <Card sx={{ bgcolor: "#1e293b", borderLeft: "5px solid #f59e0b" }}>
      <CardContent>
        <Typography variant="h6" sx={{ color: "#facc15", mb: 2 }}>
          💼 Impact Business
        </Typography>

        <Grid container spacing={2}>
          <Grid item xs={12} md={3}>
            <Typography>Perte estimée</Typography>
            <Typography fontWeight="bold">
              {result.business_impact.estimated_loss.toLocaleString("fr-FR")}{" "}
              {result.business_impact.currency}
            </Typography>
          </Grid>

          <Grid item xs={12} md={3}>
            <Typography>Niveau de perte</Typography>
            <Chip
              label={result.business_impact.loss_level}
              color={
                result.business_impact.loss_level === "HIGH"
                  ? "error"
                  : result.business_impact.loss_level === "MEDIUM"
                  ? "warning"
                  : "success"
              }
            />
          </Grid>

          <Grid item xs={12} md={3}>
            <Typography>Action recommandée</Typography>
            <Typography fontWeight="bold">
              {result.business_impact.recommended_action.replace("_", " ")}
            </Typography>
          </Grid>

          <Grid item xs={12} md={3}>
            <Typography>Priorité analyste</Typography>
            <Chip
              label={result.business_impact.analyst_priority}
              color="primary"
            />
          </Grid>
        </Grid>
      </CardContent>
    </Card>
  </Box>
)}
{/* Section 1: Décision finale */}
                {result.final_decision && (
                  <Card sx={{ 
                    bgcolor: getFinalDecisionDisplay().background, 
                    mb: 3,
                    border: getFinalDecisionDisplay().border
                  }}>
                    <CardContent>
                      <Box sx={{ display: "flex", justifyContent: "space-between", alignItems: "center", mb: 2 }}>
                        <Box>
                          <Typography variant="h6" sx={{ 
                            color: getFinalDecisionDisplay().color,
                            fontWeight: "bold",
                            display: "flex",
                            alignItems: "center",
                            gap: 1
                          }}>
                            {getFinalDecisionDisplay().icon}
                            {getFinalDecisionDisplay().label}
                          </Typography>
                          <Typography sx={{ color: "#cbd5e1", mt: 1 }}>
                            {getFinalDecisionDisplay().message}
                          </Typography>
                        </Box>
                        <Box sx={{ textAlign: "center" }}>
                          <Typography sx={{ color: "#94a3b8", fontSize: "0.9rem" }}>Score de risque</Typography>
                          <Typography variant="h4" sx={{ 
                            color: result.final_decision.average_probability > 0.7 ? "#ef4444" : 
                                   result.final_decision.average_probability > 0.5 ? "#f59e0b" : "#10b981",
                            fontWeight: "bold"
                          }}>
                            {result.risk?.score?.toFixed(1)}
                          </Typography>
                        </Box>
                      </Box>
                      
                      <Box sx={{ mt: 2 }}>
  <Chip
    label={
  result.risk?.level === "CRITICAL"
    ? "🔴 CRITICAL"
    : result.risk?.level === "HIGH"
    ? "🔴 HIGH RISK"
    : result.risk?.level === "MEDIUM"
    ? "🟡 MEDIUM RISK"
    : result.risk?.level === "LOW"
    ? "🟢 LOW RISK"
    : "⚪ UNKNOWN"
}

sx={{
  fontWeight: "bold",
  fontSize: "0.9rem",
  bgcolor:
    result.risk?.level === "CRITICAL"
      ? "#7f1d1d"
      : result.risk?.level === "HIGH"
      ? "#7f1d1d"
      : result.risk?.level === "MEDIUM"
      ? "#78350f"
      : "#064e3b",
  color: "white",
  px: 2
}}
  />
</Box>
                      <Grid container spacing={2}>
                        <Grid item xs={12} md={4}>
                          <Typography sx={{ color: "#cbd5e1", fontSize: "0.9rem" }}>Confiance</Typography>
                          <Typography sx={{ 
                            color: getConfidenceColor(result.final_decision.confidence),
                            fontWeight: "bold"
                          }}>
                            {result.final_decision.confidence || "N/A"}
                          </Typography>
                        </Grid>
                        <Grid item xs={12} md={4}>
                          <Typography sx={{ color: "#cbd5e1", fontSize: "0.9rem" }}>Action</Typography>
                          <Typography sx={{ 
                            color: getFinalDecisionDisplay().color,
                            fontWeight: "bold"
                          }}>
                            {result.final_decision.action || "N/A"}
                          </Typography>
                        </Grid>
                        <Grid item xs={12} md={4}>
                          <Typography sx={{ color: "#cbd5e1", fontSize: "0.9rem" }}>Niveau de risque</Typography>
                          <Typography sx={{ 
                            color: result.final_decision.average_probability > 0.7 ? "#ef4444" : 
                                   result.final_decision.average_probability > 0.5 ? "#f59e0b" : "#10b981",
                            fontWeight: "bold"
                          }}>
                            {result.risk?.level || "N/A"}
                          </Typography>
                        </Grid>
                      </Grid>
                    </CardContent>
                  </Card>
                )}
                
                {/* Section 2: Analyse par modèle */}
<Typography
  variant="h6"
  sx={{ color: "#facc15", mb: 2, display: "flex", alignItems: "center", gap: 1 }}
>
  <Warning /> Analyse détaillée par modèle
</Typography>

<Grid container spacing={3}>
  {/* Random Forest */}
  <Grid item xs={12} md={4}>
    <Card sx={{ bgcolor: "#0f172a", height: "100%" }}>
      <CardContent>
        <Box sx={{ display: "flex", alignItems: "center", gap: 1, mb: 2 }}>
          <Box sx={{ width: 10, height: 10, bgcolor: "#facc15", borderRadius: "50%" }} />
          <Typography sx={{ color: "#facc15", fontWeight: "bold" }}>
            Random Forest
          </Typography>
        </Box>

        {(() => {
          const rf = result?.individual_predictions?.random_forest;
          const rfPrediction = rf?.prediction;
          const rfProbability = rf?.probability;

          return (
            <>
              <Typography sx={{ color: "white", mb: 1 }}>
                <strong>Verdict :</strong>
                <Chip
                  label={rfPrediction ?? "N/A"}
                  size="small"
                  sx={{
                    ml: 1,
                    bgcolor:
                      rfPrediction === "Fraud"
                        ? "#ef4444"
                        : rfPrediction === "Legitimate"
                        ? "#10b981"
                        : "#6b7280",
                    color: "white"
                  }}
                />
              </Typography>

              <Typography sx={{ color: "white" }}>
                <strong>Confiance :</strong>{" "}
                {typeof rfProbability === "number"
                  ? `${(rfProbability * 100).toFixed(1)}%`
                  : "N/A"}
              </Typography>
            </>
          );
        })()}
      </CardContent>
    </Card>
  </Grid>

  {/* XGBoost */}
  <Grid item xs={12} md={4}>
    <Card sx={{ bgcolor: "#0f172a", height: "100%" }}>
      <CardContent>
        <Box sx={{ display: "flex", alignItems: "center", gap: 1, mb: 2 }}>
          <Box sx={{ width: 10, height: 10, bgcolor: "#60a5fa", borderRadius: "50%" }} />
          <Typography sx={{ color: "#60a5fa", fontWeight: "bold" }}>
            XGBoost
          </Typography>
        </Box>

        {(() => {
          const xgb = result?.individual_predictions?.xgboost;
          const xgbPrediction = xgb?.prediction;
          const xgbProbability = xgb?.probability;

          return (
            <>
              <Typography sx={{ color: "white", mb: 1 }}>
                <strong>Verdict :</strong>
                <Chip
                  label={xgbPrediction ?? "N/A"}
                  size="small"
                  sx={{
                    ml: 1,
                    bgcolor:
                      xgbPrediction === "Fraud"
                        ? "#ef4444"
                        : xgbPrediction === "Legitimate"
                        ? "#10b981"
                        : "#6b7280",
                    color: "white"
                  }}
                />
              </Typography>

              <Typography sx={{ color: "white" }}>
                <strong>Confiance :</strong>{" "}
                {typeof xgbProbability === "number"
                  ? `${(xgbProbability * 100).toFixed(1)}%`
                  : "N/A"}
              </Typography>
            </>
          );
        })()}
      </CardContent>
    </Card>
  </Grid>

  {/* LightGBM */}
  <Grid item xs={12} md={4}>
    <Card sx={{ bgcolor: "#0f172a", height: "100%" }}>
      <CardContent>
        <Box sx={{ display: "flex", alignItems: "center", gap: 1, mb: 2 }}>
          <Box sx={{ width: 10, height: 10, bgcolor: "#34d399", borderRadius: "50%" }} />
          <Typography sx={{ color: "#34d399", fontWeight: "bold" }}>
            LightGBM
          </Typography>
        </Box>

        {(() => {
          const lgbm = result?.individual_predictions?.lightgbm;
          const lgbmPrediction = lgbm?.prediction;
          const lgbmProbability = lgbm?.probability;

          return (
            <>
              <Typography sx={{ color: "white", mb: 1 }}>
                <strong>Verdict :</strong>
                <Chip
                  label={lgbmPrediction ?? "N/A"}
                  size="small"
                  sx={{
                    ml: 1,
                    bgcolor:
                      lgbmPrediction === "Fraud"
                        ? "#ef4444"
                        : lgbmPrediction === "Legitimate"
                        ? "#10b981"
                        : "#6b7280",
                    color: "white"
                  }}
                />
              </Typography>

              <Typography sx={{ color: "white" }}>
                <strong>Confiance :</strong>{" "}
                {typeof lgbmProbability === "number"
                  ? `${(lgbmProbability * 100).toFixed(1)}%`
                  : "N/A"}
              </Typography>
            </>
          );
        })()}
      </CardContent>
    </Card>
  </Grid>
</Grid>
                
                {/* Section 3: Intelligence métier */}
                {result.business_intelligence && result.business_intelligence.alerts && result.business_intelligence.alerts.length > 0 && (
                  <Box sx={{ mt: 3 }}>
                    <Alert severity="warning" icon={<Warning />}>
                      <AlertTitle>Alertes métier détectées</AlertTitle>
                      <ul style={{ margin: 0, paddingLeft: 20 }}>
                        {result.business_intelligence.alerts.map((alert, index) => (
                          <li key={index} style={{ color: "#92400e" }}>{alert}</li>
                        ))}
                      </ul>
                    </Alert>
                  </Box>
                )}
              </Box>
            )}
          </CardContent>
        </Card>

        {/* Historique des transactions */}
        {canUseAdminFeatures && showHistory && (
          <Card sx={{ bgcolor: "#2d3748", color: "white", p: 3, borderRadius: 2 }}>
            <Typography variant="h5" gutterBottom sx={{ color: "#22d3ee", mb: 3, display: "flex", alignItems: "center", gap: 1 }}>
              <HistoryIcon /> Historique des transactions
            </Typography>
            
            {loading ? (
              <Box sx={{ textAlign: "center", py: 4 }}>
                <CircularProgress sx={{ color: "#3b82f6" }} />
                <Typography sx={{ color: "#facc15", mt: 2 }}>
                  Chargement de l'historique...
                </Typography>
              </Box>
            ) : transactionHistory.length > 0 ? (
              <Box sx={{ overflowX: "auto" }}>
                <table style={{ width: "100%", color: "white", borderCollapse: "collapse" }}>
                  <thead>
                    <tr style={{ backgroundColor: "#374151" }}>
                      <th style={{ padding: "12px", textAlign: "left" }}>Date</th>
                      <th style={{ padding: "12px", textAlign: "right" }}>Montant</th>
                      <th style={{ padding: "12px", textAlign: "center" }}>Type</th>
                      <th style={{ padding: "12px", textAlign: "center" }}>De → À</th>
                      <th style={{ padding: "12px", textAlign: "center" }}>Statut</th>
                      <th style={{ padding: "12px", textAlign: "center" }}>Score</th>
                    </tr>
                  </thead>
                  <tbody>
                    {transactionHistory
                      .filter(tx => tx && tx.amount != null)
                      .map((tx, index) => (
                        <tr key={index} style={{ 
                          backgroundColor: index % 2 === 0 ? "#1f2937" : "#111827",
                          borderBottom: "1px solid #374151"
                        }}>
                          <td style={{ padding: "12px" }}>
                            {tx.date ? new Date(tx.date).toLocaleDateString('fr-FR', {
                              day: '2-digit',
                              month: '2-digit',
                              year: 'numeric',
                              hour: '2-digit',
                              minute: '2-digit'
                            }) : "N/A"}
                          </td>
                          <td style={{ padding: "12px", textAlign: "right", fontWeight: "bold" }}>
                            {parseFloat(tx.amount).toLocaleString('fr-FR')} XOF
                          </td>
                          <td style={{ padding: "12px", textAlign: "center" }}>
                            <Chip 
                              label={tx.transaction_type || "N/A"} 
                              size="small"
                              sx={{ bgcolor: "#4b5563", color: "white" }}
                            />
                          </td>
                          <td style={{ padding: "12px", textAlign: "center" }}>
                            {tx.origin_id} → {tx.destination_id}
                          </td>
                          <td style={{ padding: "12px", textAlign: "center" }}>
                            <Chip 
                              label={tx.prediction === "Fraud" ? "Fraude" : "Légitime"}
                              size="small"
                              sx={{ 
                                bgcolor: tx.prediction === "Fraud" ? "#ef4444" : "#10b981",
                                color: "white",
                                fontWeight: "bold"
                              }}
                            />
                          </td>
                          <td style={{ padding: "12px", textAlign: "center" }}>
                            <Box sx={{ 
                              display: "inline-block",
                              px: 2,
                              py: 0.5,
                              borderRadius: 1,
                              bgcolor: tx.probability > 0.7 ? "#450a0a" : 
                                       tx.probability > 0.5 ? "#451a03" : "#052e16",
                              color: tx.probability > 0.7 ? "#fca5a5" : 
                                     tx.probability > 0.5 ? "#fdba74" : "#86efac",
                              fontWeight: "bold"
                            }}>
                              {(tx.probability * 100).toFixed(0)}%
                            </Box>
                          </td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </Box>
            ) : (
              <Box sx={{ textAlign: "center", py: 4 }}>
                <Typography sx={{ color: "#94a3b8" }}>
                  Aucune transaction dans l'historique
                </Typography>
              </Box>
            )}
          </Card>
        )}
      </Container>
    </div>
  );
}

export default UserDashboard;
