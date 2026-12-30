import React, { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  MenuItem,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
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

const ACTIONS = [
  "user.created",
  "user.updated",
  "user.password_reset",
  "user.password_changed",
  "api_key.created",
  "api_key.revoked",
  "transaction.reviewed",
  "transaction.label_imported",
];

const RESOURCE_TYPES = ["user", "api_key", "transaction"];

const EMPTY_FILTERS = {
  action: "",
  resource_type: "",
  date_from: "",
  date_to: "",
};

function AuditLogsPanel() {
  const [logs, setLogs] = useState([]);
  const [pagination, setPagination] = useState({
    page: 1,
    per_page: 20,
    total: 0,
    pages: 0,
  });
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [appliedFilters, setAppliedFilters] = useState(EMPTY_FILTERS);
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const loadLogs = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { page, per_page: 20 };
      Object.entries(appliedFilters).forEach(([key, value]) => {
        if (value) {
          params[key] = value;
        }
      });
      const response = await apiClient.get("/v2/audit-logs", { params });
      setLogs(response.data.logs || []);
      setPagination(response.data.pagination || {
        page,
        per_page: 20,
        total: 0,
        pages: 0,
      });
    } catch (loadError) {
      setError(
        loadError.response?.data?.error ||
          "Erreur de chargement du journal d'audit"
      );
    } finally {
      setLoading(false);
    }
  }, [appliedFilters, page]);

  useEffect(() => {
    loadLogs();
  }, [loadLogs]);

  const applyFilters = (event) => {
    event.preventDefault();
    setPage(1);
    setAppliedFilters({ ...filters });
  };

  const resetFilters = () => {
    setFilters(EMPTY_FILTERS);
    setAppliedFilters(EMPTY_FILTERS);
    setPage(1);
  };

  const exportLogs = async () => {
    setError("");
    try {
      const params = {};
      Object.entries(appliedFilters).forEach(([key, value]) => {
        if (value) {
          params[key] = value;
        }
      });
      const response = await apiClient.get("/v2/audit-logs/export", {
        params,
        responseType: "blob",
      });
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", "audit_logs.csv");
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    } catch (exportError) {
      setError(
        exportError.response?.data?.error ||
          "Erreur lors de l'export du journal d'audit"
      );
    }
  };

  return (
    <Card>
      <CardContent>
        <Typography sx={{ color: "#0F172A", fontWeight: 800, mb: 1 }}>
          Journal d'audit
        </Typography>
        <Typography variant="body2" sx={{ color: "#64748B", mb: 2 }}>
          Actions de l'administration et des analystes pour le tenant courant.
        </Typography>

        <Box
          component="form"
          onSubmit={applyFilters}
          sx={{
            display: "grid",
            gridTemplateColumns: {
              xs: "1fr",
              md: "1.2fr 1fr 1fr 1fr auto",
            },
            gap: 1.5,
            mb: 2,
          }}
        >
          <TextField
            select
            label="Action"
            size="small"
            value={filters.action}
            onChange={(event) =>
              setFilters((current) => ({
                ...current,
                action: event.target.value,
              }))
            }
            sx={FIELD_SX}
          >
            <MenuItem value="">Toutes</MenuItem>
            {ACTIONS.map((action) => (
              <MenuItem key={action} value={action}>
                {action}
              </MenuItem>
            ))}
          </TextField>
          <TextField
            select
            label="Ressource"
            size="small"
            value={filters.resource_type}
            onChange={(event) =>
              setFilters((current) => ({
                ...current,
                resource_type: event.target.value,
              }))
            }
            sx={FIELD_SX}
          >
            <MenuItem value="">Toutes</MenuItem>
            {RESOURCE_TYPES.map((resourceType) => (
              <MenuItem key={resourceType} value={resourceType}>
                {resourceType}
              </MenuItem>
            ))}
          </TextField>
          <TextField
            label="Du"
            type="date"
            size="small"
            value={filters.date_from}
            onChange={(event) =>
              setFilters((current) => ({
                ...current,
                date_from: event.target.value,
              }))
            }
            InputLabelProps={{ shrink: true }}
            sx={FIELD_SX}
          />
          <TextField
            label="Au"
            type="date"
            size="small"
            value={filters.date_to}
            onChange={(event) =>
              setFilters((current) => ({
                ...current,
                date_to: event.target.value,
              }))
            }
            InputLabelProps={{ shrink: true }}
            sx={FIELD_SX}
          />
          <Stack direction="row" spacing={1}>
            <Button type="submit" variant="contained" disabled={loading}>
              Filtrer
            </Button>
            <Button type="button" variant="outlined" onClick={resetFilters}>
              Réinitialiser
            </Button>
          </Stack>
        </Box>

        <Stack
          direction="row"
          justifyContent="space-between"
          alignItems="center"
          sx={{ mb: 2 }}
          flexWrap="wrap"
          gap={1}
        >
          <Typography variant="body2" sx={{ color: "#334155" }}>
            {pagination.total} événement(s) — page {pagination.page} /{" "}
            {Math.max(pagination.pages, 1)}
          </Typography>
          <Stack direction="row" spacing={1}>
            <Button
              size="small"
              variant="outlined"
              disabled={loading || page <= 1}
              onClick={() => setPage((current) => Math.max(1, current - 1))}
            >
              Précédent
            </Button>
            <Button
              size="small"
              variant="outlined"
              disabled={loading || page >= Math.max(pagination.pages, 1)}
              onClick={() => setPage((current) => current + 1)}
            >
              Suivant
            </Button>
            <Button
              size="small"
              variant="contained"
              onClick={exportLogs}
              sx={{ bgcolor: "#2563EB" }}
            >
              Exporter CSV
            </Button>
          </Stack>
        </Stack>

        {error && (
          <Alert severity="error" sx={{ mb: 2 }}>
            {error}
          </Alert>
        )}

        <Box sx={{ overflowX: "auto" }}>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Date</TableCell>
                <TableCell>Action</TableCell>
                <TableCell>Acteur</TableCell>
                <TableCell>Ressource</TableCell>
                <TableCell>Métadonnées</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {logs.map((entry) => (
                <TableRow key={entry.id}>
                  <TableCell>{entry.created_at}</TableCell>
                  <TableCell sx={{ color: "#0F172A", fontWeight: 700 }}>
                    {entry.action}
                  </TableCell>
                  <TableCell>
                    {entry.actor_email || entry.actor_id || "—"}
                  </TableCell>
                  <TableCell>
                    {entry.resource_type || "—"}
                    {entry.resource_id ? ` #${entry.resource_id}` : ""}
                  </TableCell>
                  <TableCell
                    sx={{
                      fontFamily: "Consolas, Menlo, monospace",
                      fontSize: 12,
                    }}
                  >
                    {entry.metadata
                      ? JSON.stringify(entry.metadata)
                      : "—"}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Box>
      </CardContent>
    </Card>
  );
}

export default AuditLogsPanel;
