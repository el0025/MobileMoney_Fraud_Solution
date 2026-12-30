import React, { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  MenuItem,
  Select,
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

function UsersPanel() {
  const [users, setUsers] = useState([]);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("user");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [credentials, setCredentials] = useState(null);
  const currentEmail = authService.getCurrentUser();

  const loadUsers = useCallback(async () => {
    try {
      const response = await apiClient.get("/v2/users");
      setUsers(response.data);
    } catch (loadError) {
      setError(
        loadError.response?.data?.error ||
          "Erreur de chargement des utilisateurs"
      );
    }
  }, []);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const handleCreate = async (event) => {
    event.preventDefault();
    setError("");
    setCredentials(null);
    if (!email.trim()) {
      setError("Email requis");
      return;
    }

    setBusy(true);
    try {
      const response = await apiClient.post("/v2/users", {
        email: email.trim(),
        role,
      });
      setEmail("");
      setRole("user");
      if (response.data.temporary_password) {
        setCredentials({
          email: response.data.email,
          password: response.data.temporary_password,
        });
      }
      await loadUsers();
    } catch (createError) {
      setError(
        createError.response?.data?.error ||
          "Erreur lors de la création de l'utilisateur"
      );
    } finally {
      setBusy(false);
    }
  };

  const updateUser = async (user, changes) => {
    setError("");
    try {
      await apiClient.patch(`/v2/users/${user.id}`, changes);
      await loadUsers();
    } catch (updateError) {
      setError(
        updateError.response?.data?.error ||
          "Erreur lors de la mise à jour de l'utilisateur"
      );
    }
  };

  const resetPassword = async (user) => {
    setError("");
    setCredentials(null);
    try {
      const response = await apiClient.post(
        `/v2/users/${user.id}/reset-password`
      );
      setCredentials({
        email: user.email,
        password: response.data.temporary_password,
      });
      await loadUsers();
    } catch (resetError) {
      setError(
        resetError.response?.data?.error ||
          "Erreur lors de la réinitialisation du mot de passe"
      );
    }
  };

  return (
    <Card>
      <CardContent>
        <Typography sx={{ color: "#0F172A", fontWeight: 800, mb: 1 }}>
          Utilisateurs
        </Typography>
        <Typography variant="body2" sx={{ color: "#64748B", mb: 2 }}>
          Créez les comptes du client. Le mot de passe temporaire est affiché
          une seule fois et doit être changé à la première connexion.
        </Typography>

        <Box
          component="form"
          onSubmit={handleCreate}
          sx={{
            display: "grid",
            gridTemplateColumns: { xs: "1fr", md: "2fr 1fr auto" },
            gap: 2,
            mb: 2,
          }}
        >
          <TextField
            label="Email"
            type="email"
            size="small"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            required
            sx={FIELD_SX}
          />
          <TextField
            select
            label="Rôle"
            size="small"
            value={role}
            onChange={(event) => setRole(event.target.value)}
            sx={FIELD_SX}
          >
            <MenuItem value="user">Utilisateur</MenuItem>
            <MenuItem value="admin">Administrateur</MenuItem>
          </TextField>
          <Button
            type="submit"
            variant="contained"
            disabled={busy}
            sx={{ bgcolor: "#2563EB", fontWeight: 700 }}
          >
            {busy ? "Création..." : "Créer l'utilisateur"}
          </Button>
        </Box>

        {credentials && (
          <Alert severity="success" sx={{ mb: 2 }}>
            Compte {credentials.email} — mot de passe temporaire :{" "}
            <strong>{credentials.password}</strong>. Communiquez-le par un canal
            sécurisé ; il devra être changé à la première connexion.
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
                <TableCell>Email</TableCell>
                <TableCell>Rôle</TableCell>
                <TableCell>Statut</TableCell>
                <TableCell>Mot de passe</TableCell>
                <TableCell>Actions</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {users.map((user) => {
                const isSelf = user.email === currentEmail;
                return (
                  <TableRow key={user.id}>
                    <TableCell sx={{ color: "#0F172A" }}>
                      {user.email}
                    </TableCell>
                    <TableCell>
                      <Select
                        size="small"
                        value={user.role}
                        disabled={isSelf}
                        onChange={(event) =>
                          updateUser(user, { role: event.target.value })
                        }
                      >
                        <MenuItem value="user">user</MenuItem>
                        <MenuItem value="admin">admin</MenuItem>
                      </Select>
                    </TableCell>
                    <TableCell>
                      <Chip
                        size="small"
                        label={user.is_active ? "Actif" : "Inactif"}
                        sx={{
                          bgcolor: user.is_active ? "#DCFCE7" : "#FEE2E2",
                          color: user.is_active ? "#15803D" : "#B91C1C",
                          fontWeight: 700,
                        }}
                      />
                    </TableCell>
                    <TableCell>
                      <Chip
                        size="small"
                        label={
                          user.must_change_password ? "À changer" : "OK"
                        }
                        sx={{
                          bgcolor: user.must_change_password
                            ? "#FEF3C7"
                            : "#DCFCE7",
                          color: user.must_change_password
                            ? "#B45309"
                            : "#15803D",
                          fontWeight: 700,
                        }}
                      />
                    </TableCell>
                    <TableCell>
                      <Stack direction="row" spacing={1}>
                        <Button
                          size="small"
                          variant="outlined"
                          onClick={() => resetPassword(user)}
                        >
                          Réinitialiser MDP
                        </Button>
                        <Button
                          size="small"
                          variant="outlined"
                          color={user.is_active ? "error" : "success"}
                          disabled={isSelf}
                          onClick={() =>
                            updateUser(user, {
                              is_active: !user.is_active,
                            })
                          }
                        >
                          {user.is_active ? "Désactiver" : "Réactiver"}
                        </Button>
                      </Stack>
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </Box>
      </CardContent>
    </Card>
  );
}

export default UsersPanel;
