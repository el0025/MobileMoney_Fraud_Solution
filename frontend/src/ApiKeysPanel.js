import React, { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Checkbox,
  Chip,
  FormControlLabel,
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

function formatDate(value) {
  if (!value) {
    return null;
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return date.toLocaleString("fr-FR");
}

function ApiKeysPanel() {
  const [keys, setKeys] = useState([]);
  const [label, setLabel] = useState("");
  const [expiresInDays, setExpiresInDays] = useState("");
  const [predictScope, setPredictScope] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [createdKey, setCreatedKey] = useState(null);

  const loadKeys = useCallback(async () => {
    try {
      const response = await apiClient.get("/v2/api-keys");
      setKeys(response.data);
    } catch (loadError) {
      setError(
        loadError.response?.data?.error ||
          "Erreur de chargement des clés API"
      );
    }
  }, []);

  useEffect(() => {
    loadKeys();
  }, [loadKeys]);

  const handleCreate = async (event) => {
    event.preventDefault();
    setError("");
    setCreatedKey(null);

    const payload = {
      label: label.trim() || "default",
      scopes: predictScope ? ["predict"] : [],
    };
    if (expiresInDays !== "") {
      payload.expires_in_days = Number(expiresInDays);
    }

    setBusy(true);
    try {
      const response = await apiClient.post("/v2/api-keys", payload);
      setCreatedKey(response.data);
      setLabel("");
      setExpiresInDays("");
      setPredictScope(true);
      await loadKeys();
    } catch (createError) {
      setError(
        createError.response?.data?.error ||
          "Erreur lors de la création de la clé API"
      );
    } finally {
      setBusy(false);
    }
  };

  const revokeKey = async (key) => {
    setError("");
    try {
      await apiClient.post(`/v2/api-keys/${key.id}/revoke`);
      await loadKeys();
    } catch (revokeError) {
      setError(
        revokeError.response?.data?.error ||
          "Erreur lors de la révocation de la clé API"
      );
    }
  };

  const copyKey = async () => {
    if (createdKey?.api_key && navigator.clipboard) {
      try {
        await navigator.clipboard.writeText(createdKey.api_key);
      } catch (copyError) {
        // Ignore clipboard errors; the key remains visible for manual copy.
      }
    }
  };

  return (
    <Card>
      <CardContent>
        <Typography sx={{ color: "#0F172A", fontWeight: 800, mb: 1 }}>
          Clés API partenaires
        </Typography>
        <Typography variant="body2" sx={{ color: "#64748B", mb: 2 }}>
          Chaque clé est liée au tenant courant, avec des scopes et une
          expiration optionnelle. La valeur complète n'est affichée qu'à la
          création.
        </Typography>

        <Box
          component="form"
          onSubmit={handleCreate}
          sx={{
            display: "grid",
            gridTemplateColumns: {
              xs: "1fr",
              md: "1.5fr 1fr 1fr auto",
            },
            gap: 2,
            mb: 2,
            alignItems: "center",
          }}
        >
          <TextField
            label="Libellé de la clé"
            size="small"
            value={label}
            onChange={(event) => setLabel(event.target.value)}
            sx={FIELD_SX}
          />
          <TextField
            label="Expiration (jours)"
            type="number"
            size="small"
            value={expiresInDays}
            onChange={(event) => setExpiresInDays(event.target.value)}
            inputProps={{ min: 1, max: 3650 }}
            sx={FIELD_SX}
          />
          <FormControlLabel
            control={
              <Checkbox
                checked={predictScope}
                onChange={(event) => setPredictScope(event.target.checked)}
              />
            }
            label="Scope predict"
            sx={{ color: "#334155" }}
          />
          <Button
            type="submit"
            variant="contained"
            disabled={busy || !predictScope}
            sx={{ bgcolor: "#2563EB", fontWeight: 700 }}
          >
            {busy ? "Création..." : "Créer une clé API"}
          </Button>
        </Box>

        {createdKey && (
          <Alert severity="success" sx={{ mb: 2 }}>
            <Typography variant="body2" sx={{ fontWeight: 700, mb: 1 }}>
              Clé créée — copiez-la maintenant, elle ne sera plus affichée.
            </Typography>
            <Stack
              direction={{ xs: "column", sm: "row" }}
              spacing={1}
              alignItems={{ xs: "stretch", sm: "center" }}
            >
              <Box
                component="code"
                sx={{
                  p: 1,
                  bgcolor: "#FFFFFF",
                  border: "1px solid #CBD5E1",
                  borderRadius: 1,
                  wordBreak: "break-all",
                  fontFamily: "Consolas, Menlo, monospace",
                  fontSize: 12,
                  color: "#0F172A",
                }}
              >
                {createdKey.api_key}
              </Box>
              <Button size="small" variant="outlined" onClick={copyKey}>
                Copier
              </Button>
            </Stack>
          </Alert>
        )}
        {error && (
          <Alert severity="error" sx={{ mb: 2 }}>
            {error}
          </Alert>
        )}

        <Box sx={{ overflowX: "auto" }}>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Préfixe</TableCell>
                <TableCell>Libellé</TableCell>
                <TableCell>Scopes</TableCell>
                <TableCell>Expiration</TableCell>
                <TableCell>Utilisations</TableCell>
                <TableCell>Statut</TableCell>
                <TableCell>Actions</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {keys.map((key) => (
                <TableRow key={key.id}>
                  <TableCell
                    sx={{
                      fontFamily: "Consolas, Menlo, monospace",
                      color: "#0F172A",
                    }}
                  >
                    {key.key_prefix}…
                  </TableCell>
                  <TableCell sx={{ color: "#0F172A" }}>
                    {key.label}
                  </TableCell>
                  <TableCell>
                    <Stack direction="row" spacing={0.5}>
                      {(key.scopes || []).map((scope) => (
                        <Chip
                          key={scope}
                          size="small"
                          label={scope}
                          sx={{
                            bgcolor: "#EFF6FF",
                            color: "#1D4ED8",
                            fontWeight: 700,
                          }}
                        />
                      ))}
                    </Stack>
                  </TableCell>
                  <TableCell>
                    {key.expires_at
                      ? formatDate(key.expires_at)
                      : "Illimitée"}
                  </TableCell>
                  <TableCell>
                    <Typography variant="body2" sx={{ color: "#0F172A" }}>
                      {key.usage_count ?? 0}
                    </Typography>
                    <Typography
                      variant="caption"
                      sx={{ color: "#64748B" }}
                    >
                      Dernière : {formatDate(key.last_used_at) || "—"}
                    </Typography>
                  </TableCell>
                  <TableCell>
                    <Chip
                      size="small"
                      label={key.is_active ? "Active" : "Révoquée"}
                      sx={{
                        bgcolor: key.is_active ? "#DCFCE7" : "#FEE2E2",
                        color: key.is_active ? "#15803D" : "#B91C1C",
                        fontWeight: 700,
                      }}
                    />
                  </TableCell>
                  <TableCell>
                    <Button
                      size="small"
                      variant="outlined"
                      color="error"
                      disabled={!key.is_active}
                      onClick={() => revokeKey(key)}
                    >
                      Révoquer
                    </Button>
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

export default ApiKeysPanel;
