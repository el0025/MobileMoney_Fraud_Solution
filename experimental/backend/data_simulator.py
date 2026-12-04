import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
import random

class DataSimulator:
    def __init__(self):
        self.user_profiles = {}
        self.fraud_patterns = [
            'card_skimming',
            'account_takeover', 
            'friendly_fraud',
            'money_laundering',
            'merchant_collusion',
            'transaction_laundering',
            'micro_charge_fraud',
            'identity_theft',
            'chargeback_fraud',
            'synthetic_identity'
        ]
        logging.info("✅ Générateur de données synthétiques initialisé")

    def generate_user_profile(self, user_id):
        """Génère un profil utilisateur réaliste"""
        if user_id not in self.user_profiles:
            self.user_profiles[user_id] = {
                'base_amount_mean': np.random.uniform(50, 5000),
                'base_amount_std': np.random.uniform(10, 1000),
                'preferred_transaction_types': random.sample(['TRANSFER', 'CASH_OUT', 'PAYMENT', 'CASH_IN'], 2),
                'activity_hours': [np.random.randint(6, 12), np.random.randint(14, 22)],
                'risk_profile': random.choice(['low', 'medium', 'high']),
                'created_at': datetime.now() - timedelta(days=np.random.randint(1, 365))
            }
        return self.user_profiles[user_id]

    def generate_normal_transaction(self, user_id):
        """Génère une transaction normale réaliste"""
        profile = self.generate_user_profile(user_id)
        
        # Montant basé sur le profil utilisateur
        amount = max(1, np.random.normal(profile['base_amount_mean'], profile['base_amount_std']))
        
        # Type de transaction préféré
        transaction_type = random.choice(profile['preferred_transaction_types'])
        
        # Heure réaliste basée sur les habitudes
        current_hour = datetime.now().hour
        if current_hour < profile['activity_hours'][0] or current_hour > profile['activity_hours'][1]:
            # Hors heures habituelles - montant plus petit
            amount = amount * 0.3
            
        return {
            'Amount': round(amount, 2),
            'Origin_ID': user_id,
            'Destination_ID': np.random.randint(1000, 9999),
            'Transaction_Type': transaction_type,
            'is_fraud': 0,
            'timestamp': datetime.now()
        }

    def generate_fraud_transaction(self, user_id, fraud_type=None):
        """Génère une transaction frauduleuse selon un pattern spécifique"""
        if fraud_type is None:
            fraud_type = random.choice(self.fraud_patterns)
            
        base_transaction = self.generate_normal_transaction(user_id)
        base_transaction['is_fraud'] = 1
        base_transaction['fraud_pattern'] = fraud_type
        
        # Appliquer le pattern de fraude
        if fraud_type == 'card_skimming':
            base_transaction['Amount'] = np.random.uniform(100, 5000)
            base_transaction['Transaction_Type'] = 'CASH_OUT'
            
        elif fraud_type == 'account_takeover':
            base_transaction['Amount'] = base_transaction['Amount'] * 10  # Spike
            base_transaction['Transaction_Type'] = 'TRANSFER'
            
        elif fraud_type == 'friendly_fraud':
            base_transaction['Amount'] = np.random.uniform(50, 500)
            base_transaction['Transaction_Type'] = 'PAYMENT'
            
        elif fraud_type == 'money_laundering':
            # Montants structurés pour éviter les seuils
            amount = np.random.randint(900, 950)  # Juste en dessous de 1000
            base_transaction['Amount'] = amount
            base_transaction['Transaction_Type'] = 'TRANSFER'
            
        elif fraud_type == 'merchant_collusion':
            base_transaction['Amount'] = np.random.uniform(100, 1000)
            base_transaction['Transaction_Type'] = 'PAYMENT'
            
        elif fraud_type == 'transaction_laundering':
            # Transaction normale mais pour un merchant frauduleux
            base_transaction['Amount'] = np.random.uniform(50, 2000)
            base_transaction['Transaction_Type'] = 'PAYMENT'
            
        elif fraud_type == 'micro_charge_fraud':
            # Petits montants répétés
            base_transaction['Amount'] = np.random.uniform(1, 10)
            base_transaction['Transaction_Type'] = 'PAYMENT'
            
        elif fraud_type == 'identity_theft':
            base_transaction['Amount'] = np.random.uniform(1000, 10000)
            base_transaction['Transaction_Type'] = 'CASH_OUT'
            
        elif fraud_type == 'chargeback_fraud':
            base_transaction['Amount'] = np.random.uniform(100, 5000)
            base_transaction['Transaction_Type'] = 'PAYMENT'
            
        elif fraud_type == 'synthetic_identity':
            # Comportement normal au début puis grosse fraude
            base_transaction['Amount'] = np.random.uniform(5000, 50000)
            base_transaction['Transaction_Type'] = 'TRANSFER'
            
        return base_transaction

    def generate_dataset(self, num_transactions=10000, fraud_ratio=0.03):
        """Génère un dataset complet avec transactions normales et fraudes"""
        transactions = []
        num_frauds = int(num_transactions * fraud_ratio)
        num_normal = num_transactions - num_frauds
        
        logging.info(f"🧪 Génération de {num_normal} transactions normales et {num_frauds} fraudes")
        
        # Générer transactions normales
        for i in range(num_normal):
            user_id = np.random.randint(1, 1000)
            transaction = self.generate_normal_transaction(user_id)
            transactions.append(transaction)
            
        # Générer transactions frauduleuses
        fraud_users = random.sample(range(1, 1000), min(100, num_frauds))
        for i in range(num_frauds):
            user_id = random.choice(fraud_users)
            fraud_type = random.choice(self.fraud_patterns)
            transaction = self.generate_fraud_transaction(user_id, fraud_type)
            transactions.append(transaction)
            
        # Mélanger le dataset
        random.shuffle(transactions)
        
        df = pd.DataFrame(transactions)
        logging.info(f"✅ Dataset généré : {len(df)} transactions, {df['is_fraud'].sum()} fraudes")
        
        return df

    def generate_continuous_stream(self, duration_minutes=60, transactions_per_minute=10):
        """Génère un flux continu de transactions pour tests temps réel"""
        import time
        from datetime import datetime
        
        end_time = datetime.now() + timedelta(minutes=duration_minutes)
        
        while datetime.now() < end_time:
            # Générer un batch de transactions
            batch_size = np.random.poisson(transactions_per_minute)
            
            for _ in range(batch_size):
                if np.random.random() < 0.03:  # 3% de fraudes
                    user_id = np.random.randint(1, 1000)
                    transaction = self.generate_fraud_transaction(user_id)
                else:
                    user_id = np.random.randint(1, 1000)
                    transaction = self.generate_normal_transaction(user_id)
                    
                yield transaction
                
            # Attendre jusqu'à la prochaine minute
            time.sleep(60)

    def save_dataset(self, df, filename="synthetic_fraud_data.csv"):
        """Sauvegarde le dataset généré"""
        df.to_csv(filename, index=False)
        logging.info(f"💾 Dataset sauvegardé : {filename}")
        return filename