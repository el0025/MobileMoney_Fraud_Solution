import React, { useEffect, useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import {
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  Container,
  Paper,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  Typography,
} from "@mui/material";
import apiClient from "./apiClient";

function AdminPage({ onLogout }) {
  const navigate = useNavigate();
  const [users, setUsers] = useState([]);
  const [transactions, setTransactions] = useState([]);
  const [reviewQueue, setReviewQueue] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [loading, setLoading] = useState(true);

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const [usersResponse, transactionsResponse, reviewResponse, logsResponse] =
        await Promise.all([
          apiClient.get("/v2/users"),
          apiClient.get("/v2/transactions", { params: { per_page: 50 } }),
          apiClient.get("/v2/transactions/review-queue"),
          apiClient.get("/v2/audit-logs", { params: { per_page: 50 } }),
        ]);
      setUsers(usersResponse.data);
      setTransactions(transactionsResponse.data.transactions || []);
      setReviewQueue(reviewResponse.data);
      setAuditLogs(logsResponse.data.logs || []);
    } catch (error) {
      console.error("Erreur de chargement de l’administration :", error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const submitReview = async (transactionId, analystVerdict) => {
    await apiClient.patch(`/v2/transactions/${transactionId}/review`, {
      analyst_verdict: analystVerdict,
    });
    setReviewQueue((current) =>
      current.filter((item) => item.transaction_id !== transactionId)
    );
    fetchData();
  };

  const handleDownloadReport = async () => {
    const response = await apiClient.get("/v2/transactions/export", {
      responseType: "blob",
    });
    const url = window.URL.createObjectURL(new Blob([response.data]));
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", "fraud_evaluations_v2.csv");
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  return (
    <Box sx={{ minHeight: "100vh", bgcolor: "#F8FAFC", pb: 6 }}>
      <Container maxWidth="xl" sx={{ pt: 4 }}>
        <Stack direction="row" justifyContent="space-between" sx={{ mb: 3 }}>
          <Box>
            <Typography sx={{ color: "#0F172A", fontWeight: 800, fontSize: 24 }}>
              Administration
            </Typography>
            <Typography sx={{ color: "#64748B" }}>
              File de revue, évaluations v2 et journal d’audit.
            </Typography>
          </Box>
          <Stack direction="row" spacing={1}>
            <Button variant="outlined" onClick={() => navigate("/")}>
              Accueil
            </Button>
            <Button variant="contained" onClick={handleDownloadReport}>
              Exporter CSV
            </Button>
            <Button variant="outlined" color="error" onClick={onLogout}>
              Déconnexion
            </Button>
          </Stack>
        </Stack>

        {loading ? (
          <Box sx={{ display: "grid", placeItems: "center", py: 8 }}>
            <CircularProgress />
          </Box>
        ) : (
          <Stack spacing={3}>
            <Card>
              <CardContent>
                <Typography sx={{ color: "#0F172A", fontWeight: 800, mb: 2 }}>
                  File de revue manuelle
                </Typography>
                {reviewQueue.length === 0 ? (
                  <Typography sx={{ color: "#64748B" }}>
                    Aucune transaction en attente.
                  </Typography>
                ) : (
                  <Stack spacing={1.5}>
                    {reviewQueue.map((item) => (
                      <Paper
                        key={item.transaction_id}
                        elevation={0}
                        sx={{
                          p: 2,
                          border: "1px solid #E2E8F0",
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                          flexWrap: "wrap",
                          gap: 1,
                        }}
                      >
                        <Box>
                          <Typography sx={{ fontWeight: 700 }}>
                            {item.transaction_id}
                          </Typography>
                          <Typography variant="body2" sx={{ color: "#64748B" }}>
                            {item.operation_type} · {item.amount} {item.currency} · score {item.score}
                          </Typography>
                        </Box>
                        <Stack direction="row" spacing={1}>
                          <Button
                            size="small"
                            variant="contained"
                            color="error"
                            onClick={() =>
                              submitReview(item.transaction_id, "CONFIRMED_FRAUD")
                            }
                          >
                            Confirmer Fraude
                          </Button>
                          <Button
                            size="small"
                            variant="contained"
                            color="success"
                            onClick={() =>
                              submitReview(item.transaction_id, "FALSE_POSITIVE")
                            }
                          >
                            Faux Positif
                          </Button>
                        </Stack>
                      </Paper>
                    ))}
                  </Stack>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardContent>
                <Typography sx={{ color: "#0F172A", fontWeight: 800, mb: 2 }}>
                  Évaluations v2
                </Typography>
                <Box sx={{ overflowX: "auto" }}>
                  <Table size="small">
                    <TableHead>
                      <TableRow>
                        <TableCell>Transaction</TableCell>
                        <TableCell>Opération</TableCell>
                        <TableCell>Montant</TableCell>
                        <TableCell>Score</TableCell>
                        <TableCell>Décision</TableCell>
                        <TableCell>Action</TableCell>
                        <TableCell>Verdict analyste</TableCell>
                        <TableCell>Date</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {transactions.map((tx) => (
                        <TableRow key={tx.transaction_id}>
                          <TableCell>{tx.transaction_id}</TableCell>
                          <TableCell>{tx.operation_type}</TableCell>
                          <TableCell>
                            {tx.amount} {tx.currency}
                          </TableCell>
                          <TableCell>{tx.score}</TableCell>
                          <TableCell>{tx.decision}</TableCell>
                          <TableCell>{tx.recommended_action}</TableCell>
                          <TableCell>{tx.analyst_verdict || "—"}</TableCell>
                          <TableCell>{tx.created_at}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </Box>
              </CardContent>
            </Card>

            <Card>
              <CardContent>
                <Typography sx={{ color: "#0F172A", fontWeight: 800, mb: 2 }}>
                  Utilisateurs
                </Typography>
                <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
                  {users.map((user) => (
                    <Chip
                      key={user.id}
                      label={`${user.email} · ${user.role}`}
                      variant="outlined"
                    />
                  ))}
                </Stack>
              </CardContent>
            </Card>

            <Card>
              <CardContent>
                <Typography sx={{ color: "#0F172A", fontWeight: 800, mb: 2 }}>
                  Journal d’audit
                </Typography>
                {auditLogs.length === 0 ? (
                  <Typography sx={{ color: "#64748B" }}>
                    Aucun événement d’audit.
                  </Typography>
                ) : (
                  <Stack spacing={1}>
                    {auditLogs.map((entry) => (
                      <Paper
                        key={entry.id}
                        elevation={0}
                        sx={{ p: 1.5, border: "1px solid #E2E8F0" }}
                      >
                        <Typography variant="body2" sx={{ fontWeight: 700 }}>
                          {entry.action}
                        </Typography>
                        <Typography variant="caption" sx={{ color: "#64748B" }}>
                          {entry.resource_type} {entry.resource_id} · {entry.created_at}
                        </Typography>
                      </Paper>
                    ))}
                  </Stack>
                )}
              </CardContent>
            </Card>
          </Stack>
        )}
      </Container>
    </Box>
  );
}

export default AdminPage;
