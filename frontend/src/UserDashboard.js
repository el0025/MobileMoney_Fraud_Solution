// frontend/src/UserDashboard.js

import React from "react";
import { useNavigate } from "react-router-dom";
import {
  TextField,
  Button,
  Typography,
  Container,
  Card,
  CardContent,
  Grid,
} from "@mui/material";
import axios from "axios"; // ligne à ajouter
const apiUrl = process.env.REACT_APP_API_URL || "http://127.0.0.1:5000"; // ligne à ajouter


function UserDashboard({
  transaction,
  setTransaction,
  result,
  setResult,
  handleSubmit,
  handleLogout,
  handleDownloadReport,
  transactionHistory,
  loading,
  fetchHistory
}) {
  const navigate = useNavigate();
  const [showHistory, setShowHistory] = React.useState(false);

  React.useEffect(() => {
    fetchHistory(); // ✅ Charge à l’arrivée
  }, [fetchHistory]);

  console.log("📊 Données reçues (transactionHistory):", transactionHistory);

  return (
    <div style={{ backgroundColor: "#1f2937", minHeight: "100vh", padding: "30px", color: "white" }}>
      <Container maxWidth="md">
        <Typography variant="h3" gutterBottom align="center" style={{ color: "#3b82f6" }}>
          
        </Typography>

        <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "20px", flexWrap: "wrap", gap: "10px" }}>
          <Button variant="contained" onClick={handleLogout} style={{ backgroundColor: "#9333ea", color: "white" }}>
            Logout
          </Button>
          <Button variant="contained" onClick={handleDownloadReport} style={{ backgroundColor: "#10b981", color: "white" }}>
            Download report
          </Button>
          <Button variant="contained" onClick={() => navigate("/metrics")} style={{ backgroundColor: "#f59e0b", color: "white" }}>
            View metrics
          </Button>
          <Button variant="contained" onClick={() => setShowHistory(!showHistory)} style={{ backgroundColor: "#3b82f6", color: "white" }}>
            {showHistory ? "Hide history" : "Show history"}
          </Button>
        </div>

        <Button
  variant="contained"
  color="error"
  onClick={async () => {
    if (window.confirm("Delete all history ?")) {
      try {
        await axios.delete(`${apiUrl}/delete-transactions`);
        alert("All transaction records have been permanently deleted !");
        fetchHistory(); // Recharge les données vides
      } catch (error) {
        console.error("Erreur lors de la suppression :", error);
        alert("Erreur lors de la suppression de l’historique.");
      }
    }
  }}
  style={{ marginLeft: "10px" }}
>
  Clear history
</Button>


        <Card style={{ backgroundColor: "#2d3748", color: "white", padding: "20px", borderRadius: "15px" }}>
          <CardContent>
            <Typography variant="h5" gutterBottom>
              Submit a new transaction
            </Typography>

            <form onSubmit={handleSubmit}>
              <Grid container spacing={3}>
                <Grid item xs={12} sm={6}>
                  <TextField
                    label="Amount"
                    name="Amount"
                    type="number"
                    value={transaction.Amount}
                    onChange={(e) => setTransaction({ ...transaction, Amount: parseFloat(e.target.value) || "" })}
                    required fullWidth
                    InputProps={{ style: { color: "white" } }}
                    InputLabelProps={{ style: { color: "white" } }}
                  />
                </Grid>
                <Grid item xs={12} sm={6}>
                  <TextField
                    label="Transaction Type"
                    name="Transaction_Type"
                    value={transaction.Transaction_Type}
                    onChange={(e) => setTransaction({ ...transaction, Transaction_Type: e.target.value })}
                    required fullWidth
                    InputProps={{ style: { color: "white" } }}
                    InputLabelProps={{ style: { color: "white" } }}
                  />
                </Grid>
                <Grid item xs={12} sm={6}>
                  <TextField
                    label="Origin ID"
                    name="Origin_ID"
                    type="number"
                    value={transaction.Origin_ID}
                    onChange={(e) => setTransaction({ ...transaction, Origin_ID: parseInt(e.target.value) || "" })}
                    required fullWidth
                    InputProps={{ style: { color: "white" } }}
                    InputLabelProps={{ style: { color: "white" } }}
                  />
                </Grid>
                <Grid item xs={12} sm={6}>
                  <TextField
                    label="Destination ID"
                    name="Destination_ID"
                    type="number"
                    value={transaction.Destination_ID}
                    onChange={(e) => setTransaction({ ...transaction, Destination_ID: parseInt(e.target.value) || "" })}
                    required fullWidth
                    InputProps={{ style: { color: "white" } }}
                    InputLabelProps={{ style: { color: "white" } }}
                  />
                </Grid>
              </Grid>
              <Button type="submit" variant="contained" fullWidth style={{ marginTop: "20px", backgroundColor: "#2563eb", color: "white" }}>
                Submit
              </Button>
            </form>

            {result && (
              <div style={{ marginTop: "20px" }}>
                <Typography variant="h6" style={{ color: "#facc15" }}>
                  Random Forest → Prediction : {result.random_forest?.prediction}, Probability : {(result.random_forest?.probability * 100).toFixed(2)}%
                </Typography>
                <Typography variant="h6" style={{ color: "#60a5fa" }}>
                  XGBoost → Prediction : {result.xgboost?.prediction}, Probability : {(result.xgboost?.probability * 100).toFixed(2)}%
                </Typography>
                <Typography variant="h6" style={{ color: "#34d399" }}>
                  LightGBM → Prediction : {result.lightgbm?.prediction}, Probability : {(result.lightgbm?.probability * 100).toFixed(2)}%
                </Typography>
              </div>
            )}
{showHistory && loading && (
  <div style={{ textAlign: "center", marginTop: "20px", marginBottom: "10px", color: "#facc15" }}>
    🔄 Chargement de l’historique...
  </div>
)}

            {showHistory && transactionHistory.length > 0 && (
  <div style={{ marginTop: "40px" }}>
    <Typography variant="h5" gutterBottom style={{ color: "#22d3ee" }}>
      Historique des dernières transactions
    </Typography>
    <table style={{ width: "100%", color: "white", borderCollapse: "collapse" }}>
      <thead>
        <tr style={{ backgroundColor: "#374151" }}>
          <th style={{ padding: "10px", border: "1px solid #4b5563" }}>Amount</th>
          <th style={{ padding: "10px", border: "1px solid #4b5563" }}>Origin</th>
          <th style={{ padding: "10px", border: "1px solid #4b5563" }}>Destination</th>
          <th style={{ padding: "10px", border: "1px solid #4b5563" }}>Prediction</th>
          <th style={{ padding: "10px", border: "1px solid #4b5563" }}>Date</th>
        </tr>
      </thead>
      <tbody>
        {transactionHistory
          .filter((tx) => tx && tx.amount !== null && tx.origin_id !== null && tx.destination_id !== null)
          .map((tx, index) => (
            <tr key={index} style={{ backgroundColor: index % 2 === 0 ? "#1f2937" : "#111827" }}>
              <td style={{ padding: "10px", border: "1px solid #4b5563" }}>{tx.amount}</td>
              <td style={{ padding: "10px", border: "1px solid #4b5563" }}>{tx.origin_id}</td>
              <td style={{ padding: "10px", border: "1px solid #4b5563" }}>{tx.destination_id}</td>
              <td style={{ padding: "10px", border: "1px solid #4b5563" }}>
                {tx.prediction === "Fraud" ? "Fraud" : "Legit"}
              </td>
              <td style={{ padding: "10px", border: "1px solid #4b5563" }}>
                {tx.date ? new Date(tx.date).toLocaleString() : "N/A"}
              </td>
            </tr>
          ))}
      </tbody>
    </table>
  </div>
)}

          </CardContent>
        </Card>
      </Container>
    </div>
  );
}

export default UserDashboard;
