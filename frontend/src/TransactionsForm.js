import React, { useState } from 'react';
import axios from 'axios';

function TransactionForm() {
    const [amount, setAmount] = useState('');
    const [transactionType, setTransactionType] = useState('');
    const [originId, setOriginId] = useState('');
    const [destinationId, setDestinationId] = useState('');
    const [results, setResults] = useState(null);

    const handleSubmit = async (e) => {
        e.preventDefault();
        console.log("📨 handleSubmit déclenché");
        try {
            const response = await axios.post('http://127.0.0.1:5000/predict', {
                Amount: parseFloat(amount),
                Transaction_Type: transactionType,
                Origin_ID: parseInt(originId),
                Destination_ID: parseInt(destinationId),
            });

            if (response.status === 200) {
                console.log("🔍 Résultat API brut :", JSON.stringify(response.data, null, 2));

                setResults(response.data);
                if (response.status === 200) {
    console.log("🎯 Résultat API reçu :", response.data);
    setResults(response.data);
}


            } else {
                alert("Erreur : " + (response.data.error || "Problème inconnu."));
            }
        } catch (error) {
            console.error("Erreur lors de la soumission :", error.response || error.message);
            alert("Erreur : " + (error.response ? error.response.data.error : error.message));
        }
    };

    return (
        <div>
            <h2>Vérification de la Fraude</h2>
            <form onSubmit={handleSubmit}>
                <div>
                    <label>Montant:</label>
                    <input
                        type="number"
                        value={amount}
                        onChange={(e) => setAmount(e.target.value)}
                        placeholder="Montant"
                        required
                    />
                </div>
                <div>
                    <label>Type de Transaction:</label>
                    <input
                        type="text"
                        value={transactionType}
                        onChange={(e) => setTransactionType(e.target.value)}
                        placeholder="Type de Transaction"
                        required
                    />
                </div>
                <div>
                    <label>ID d'Origine:</label>
                    <input
                        type="number"
                        value={originId}
                        onChange={(e) => setOriginId(e.target.value)}
                        placeholder="ID d'Origine"
                        required
                    />
                </div>
                <div>
                    <label>ID de Destination:</label>
                    <input
                        type="number"
                        value={destinationId}
                        onChange={(e) => setDestinationId(e.target.value)}
                        placeholder="ID de Destination"
                        required
                    />
                </div>
                <button type="submit">Vérifier</button>
            </form>

           {results && (
    <div>
        <h3>Résultats des modèles :</h3>

        {results.random_forest && (
            <p>
                <strong>Random Forest:</strong> {results.random_forest.prediction}
                {results.random_forest.probability !== null && results.random_forest.probability !== undefined && (
                    <> ({parseFloat(results.random_forest.probability).toFixed(2)}%)</>
                )}
            </p>
        )}

        {results.xgboost && (
            <p>
                <strong>XGBoost:</strong> {results.xgboost.prediction}
                {results.xgboost.probability !== null && results.xgboost.probability !== undefined && (
                    <> ({parseFloat(results.xgboost.probability).toFixed(2)}%)</>
                )}
            </p>
        )}

        {results.lightgbm && (
            <p>
                <strong>LightGBM:</strong> {results.lightgbm.prediction}
                {results.lightgbm.probability !== null && results.lightgbm.probability !== undefined && (
                    <> ({parseFloat(results.lightgbm.probability).toFixed(2)}%)</>
                )}
            </p>
        )}
    </div>
)}

        </div>
    );
}

export default TransactionForm;
