// frontend/src/AdminPage.js

import React, { useEffect, useState, useCallback } from "react";
import {
  Container,
  Typography,
  Button,
  CircularProgress,
  Card,
  CardContent,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
} from "@mui/material";
import axios from "axios";
import { useNavigate } from "react-router-dom";

function AdminPage({ onLogout }) {
  const [users, setUsers] = useState([]);
  const [transactions, setTransactions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [newThreshold, setNewThreshold] = useState("");
  const [thresholdSuccess, setThresholdSuccess] = useState(false);
  const [thresholdError, setThresholdError] = useState("");
  const [currentPage, setCurrentPage] = useState(1);
  const [logContent, setLogContent] = useState("");
  const [showLogs, setShowLogs] = useState(false);
  const itemsPerPage = 10;

  const navigate = useNavigate();
  const apiUrl = process.env.REACT_APP_API_URL || "http://127.0.0.1:5000";

  const fetchUsers = useCallback(async () => {
    try {
      const response = await axios.get(`${apiUrl}/admin/users`);
      setUsers(response.data.users);
    } catch (error) {
      console.error("Erreur lors de la récupération des utilisateurs :", error);
    }
  }, [apiUrl]);

  const fetchTransactions = useCallback(async () => {
    try {
      const response = await axios.get(`${apiUrl}/transactions`);
      setTransactions(response.data.transactions);
    } catch (error) {
      console.error("Erreur lors de la récupération des transactions :", error);
    } finally {
      setLoading(false);
    }
  }, [apiUrl]);

  useEffect(() => {
    fetchUsers();
    fetchTransactions();
  }, [fetchUsers, fetchTransactions]);

  const handleDownloadLogs = async () => {
    try {
      const response = await axios.get(`${apiUrl}/admin/logs`, {
        responseType: "blob",
      });
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", "logs.txt");
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    } catch (error) {
      console.error("Erreur lors du téléchargement des logs :", error);
    }
  };

  const handleViewLogs = async () => {
    try {
      const response = await axios.get(`${apiUrl}/admin/logs/view`);
      setLogContent(response.data.logs || "Aucun contenu.");
      setShowLogs(true);
    } catch (error) {
      console.error("Erreur lors de l'affichage des logs :", error);
    }
  };

  const handleDownloadReport = async () => {
    try {
      const response = await axios.get(`${apiUrl}/download-report`, {
        responseType: "blob",
      });
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", "transactions_report.csv");
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    } catch (error) {
      console.error("Erreur lors du téléchargement du rapport :", error);
    }
  };

  const handleThresholdChange = async () => {
    try {
      const response = await axios.post(`${apiUrl}/admin/set-threshold`, {
        threshold: newThreshold,
      });
      if (response.status === 200) {
        setThresholdSuccess(true);
        setThresholdError("");
        setTimeout(() => setThresholdSuccess(false), 3000);
      }
    } catch (error) {
      console.error("❌ Erreur lors de la mise à jour du seuil :", error);
      setThresholdError("Erreur lors de la mise à jour du seuil");
    }
  };

  const paginatedTransactions = transactions.slice(
    (currentPage - 1) * itemsPerPage,
    currentPage * itemsPerPage
  );

  return (
    <Container style={{ marginTop: "30px", color: "white" }}>
      <Button
        variant="contained"
        onClick={() => navigate("/")}
        style={{
          marginBottom: "20px",
          backgroundColor: "#3b82f6",
          color: "white",
          fontWeight: "bold",
        }}
      >
        ← Back to Home
      </Button>

      <Typography variant="h4" gutterBottom>
        Admin Dashboard
      </Typography>

      <Button
        onClick={onLogout}
        variant="contained"
        color="error"
        style={{ marginBottom: "20px" }}
      >
        Log Out
      </Button>

      <Button
        onClick={handleDownloadReport}
        variant="contained"
        style={{ margin: "10px", backgroundColor: "#3b82f6", color: "white" }}
      >
        Download CSV Report
      </Button>

      <Button
        onClick={handleDownloadLogs}
        variant="contained"
        style={{ margin: "10px", backgroundColor: "#10b981", color: "white" }}
      >
        Download System Logs
      </Button>

      <Button
        onClick={handleViewLogs}
        variant="contained"
        style={{ margin: "10px", backgroundColor: "#f97316", color: "white" }}
      >
        View Logs
      </Button>

      <Card style={{ backgroundColor: "#2d3748", color: "white", padding: "20px", marginTop: "30px" }}>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            🔧 Fraud Detection Threshold Settings
          </Typography>
          <div style={{ display: "flex", gap: "10px", alignItems: "center" }}>
            <input
              type="number"
              step="0.01"
              min="0"
              max="1"
              placeholder="Ex. 0.35"
              value={newThreshold}
              onChange={(e) => setNewThreshold(e.target.value)}
              style={{ padding: "8px", borderRadius: "8px", width: "100px" }}
            />
            <Button
              variant="contained"
              style={{ backgroundColor: "#3b82f6", color: "white" }}
              onClick={handleThresholdChange}
            >
              Update
            </Button>
          </div>
          {thresholdSuccess && <p style={{ color: "green", marginTop: "10px" }}>✅ Seuil mis à jour avec succès.</p>}
          {thresholdError && <p style={{ color: "red", marginTop: "10px" }}>{thresholdError}</p>}
        </CardContent>
      </Card>

      {loading ? (
        <CircularProgress style={{ color: "white", marginTop: "20px" }} />
      ) : (
        <>
          <Card style={{ backgroundColor: "#1f2937", marginTop: "20px" }}>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Registered Users
              </Typography>
              <ul>
                {users.map((user, index) => (
                  <li key={index}>{user.email}</li>
                ))}
              </ul>
            </CardContent>
          </Card>

          <Card style={{ backgroundColor: "#2d3748", marginTop: "30px" }}>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Recent Transactions
              </Typography>
              <Table>
                <TableHead>
                  <TableRow>
                    <TableCell style={{ color: "white" }}>ID</TableCell>
                    <TableCell style={{ color: "white" }}>Montant</TableCell>
                    <TableCell style={{ color: "white" }}>Type</TableCell>
                    <TableCell style={{ color: "white" }}>Origine</TableCell>
                    <TableCell style={{ color: "white" }}>Destination</TableCell>
                    <TableCell style={{ color: "white" }}>Prédiction</TableCell>
                    <TableCell style={{ color: "white" }}>Probabilité</TableCell>
                    <TableCell style={{ color: "white" }}>Date</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {paginatedTransactions.map((tx) => (
                    <TableRow key={tx.id}>
                      <TableCell style={{ color: "white" }}>{tx.id}</TableCell>
                      <TableCell style={{ color: "white" }}>{tx.amount}</TableCell>
                      <TableCell style={{ color: "white" }}>{tx.transaction_type}</TableCell>
                      <TableCell style={{ color: "white" }}>{tx.origin_id}</TableCell>
                      <TableCell style={{ color: "white" }}>{tx.destination_id}</TableCell>
                      <TableCell style={{ color: "white" }}>{tx.prediction}</TableCell>
                      <TableCell style={{ color: "white" }}>{tx.probability}</TableCell>
                      <TableCell style={{ color: "white" }}>{tx.date}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              <div style={{ marginTop: "20px", display: "flex", justifyContent: "center", gap: "10px" }}>
                <Button
                  variant="outlined"
                  disabled={currentPage === 1}
                  onClick={() => setCurrentPage(currentPage - 1)}
                >
                  Back
                </Button>
                <Typography style={{ padding: "8px", color: "white" }}>
                  Page {currentPage}
                </Typography>
                <Button
                  variant="outlined"
                  disabled={currentPage * itemsPerPage >= transactions.length}
                  onClick={() => setCurrentPage(currentPage + 1)}
                >
                  Next
                </Button>
              </div>
            </CardContent>
          </Card>

          {showLogs && (
            <Card style={{ backgroundColor: "#111827", color: "white", marginTop: "30px", padding: "20px" }}>
              <CardContent>
                <Typography variant="h6" gutterBottom>📝 System Logs</Typography>
                <pre style={{ whiteSpace: "pre-wrap", wordWrap: "break-word", maxHeight: "300px", overflowY: "auto" }}>
                  {logContent}
                </pre>
              </CardContent>
            </Card>
          )}
        </>
      )}
    </Container>
  );
}

export default AdminPage;
