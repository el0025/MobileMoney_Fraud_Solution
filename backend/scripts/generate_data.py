from faker import Faker
import pandas as pd
import random

# Initialisation de Faker
fake = Faker()
Faker.seed(42)  # Fixer une graine pour des résultats reproductibles

# Fonction pour générer des données synthétiques équilibrées
def generate_transaction_data(num_samples=1000):
    data = []
    transaction_types = ["Debit", "Credit", "Transfer"]  # Types de transactions

    for _ in range(num_samples):
        amount = round(random.uniform(10, 5000), 2)  # Montant de transaction entre 10 et 5000
        transaction_type = random.choice(transaction_types)
        origin_id = fake.random_int(min=1000, max=9999)
        destination_id = fake.random_int(min=1000, max=9999)
        is_fraud = random.choice([0, 1])  # 0 = légitime, 1 = fraude
        
        data.append({
            "Amount": amount,
            "Transaction_Type": transaction_type,
            "Origin_ID": origin_id,
            "Destination_ID": destination_id,
            "is_fraud": is_fraud
        })
    
    return pd.DataFrame(data)

# Génération de 2000 lignes de données synthétiques équilibrées
print("Génération de données synthétiques...")
df_synthetic = generate_transaction_data(2000)

# Sauvegarde dans un fichier CSV
output_file = "synthetic_transaction_data.csv"
df_synthetic.to_csv(output_file, index=False)
print(f"Données synthétiques sauvegardées dans '{output_file}'.")

# Affichage des premières lignes
print(df_synthetic.head())
