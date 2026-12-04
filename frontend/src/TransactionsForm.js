import React, { useState } from "react";
import apiClient from "./apiClient";

function TransactionsForm({ onResult }) {
  const [amount, setAmount] = useState("");
  const [transactionType, setTransactionType] = useState("TRANSFER");
  const [originId, setOriginId] = useState("");
  const [destinationId, setDestinationId] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);

    try {
      const response = await apiClient.post("/predict", {
        Amount: parseFloat(amount),
        Transaction_Type: transactionType,
        Origin_ID: parseInt(originId),
        Destination_ID: parseInt(destinationId)
      });

      console.log("📦 Résultat API :", response.data);

      onResult(response.data); // 🔥 on remonte le résultat
    } catch (error) {
      console.error("❌ Erreur API :", error);
      alert("Erreur lors de l’analyse de la transaction");
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit}>
      <h2>Soumettre une transaction</h2>

      <input
        type="number"
        placeholder="Montant"
        value={amount}
        onChange={(e) => setAmount(e.target.value)}
        required
      />

      <select
        value={transactionType}
        onChange={(e) => setTransactionType(e.target.value)}
      >
        <option value="TRANSFER">TRANSFER</option>
        <option value="CASH_OUT">CASH_OUT</option>
        <option value="PAYMENT">PAYMENT</option>
      </select>

      <input
        type="number"
        placeholder="ID Origine"
        value={originId}
        onChange={(e) => setOriginId(e.target.value)}
        required
      />

      <input
        type="number"
        placeholder="ID Destination"
        value={destinationId}
        onChange={(e) => setDestinationId(e.target.value)}
        required
      />

      <button type="submit" disabled={loading}>
        {loading ? "Analyse en cours..." : "Analyser la transaction"}
      </button>
    </form>
  );
}

export default TransactionsForm;
