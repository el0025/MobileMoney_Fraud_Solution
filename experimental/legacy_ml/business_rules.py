# backend/business_rules.py
from datetime import datetime
import logging

def african_business_rules(transaction_data, user_history=None):
    """
    Règles métiers spécifiques au contexte africain
    """
    alerts = []
    
    if user_history is None:
        user_history = {}
    
    try:
        amount = transaction_data.get('amount', 0)
        transaction_type = transaction_data.get('transaction_type', '').upper()
        
        # Règle 1: Transactions nocturnes suspectes (22h-6h)
        current_hour = datetime.now().hour
        if current_hour >= 22 or current_hour <= 6:
            if amount > 50000:  # FCFA
                alerts.append("🚨 Transaction nocturne importante détectée")
        
        # Règle 2: Patterns de micro-transactions (mobile money)
        if amount <= 1000:
            micro_count = user_history.get('micro_transactions_24h', 0)
            if micro_count > 10:
                alerts.append("⚠️ Suspicion de micro-fraude mobile")
            elif micro_count > 5:
                alerts.append("ℹ️ Nombre élevé de micro-transactions")
        
        # Règle 3: Montants anormalement élevés
        if amount > 1000000:  # 1 million FCFA
            alerts.append("🚨 Transaction très importante")
        elif amount > 500000:
            alerts.append("⚠️ Transaction importante - vérification recommandée")
        
        # Règle 4: Types de transaction spécifiques
        if transaction_type in ['CASH_OUT', 'WITHDRAWAL'] and amount > 200000:
            alerts.append("ℹ️ Retrait important détecté")
            
        # Règle 5: Comportement utilisateur
        avg_amount = user_history.get('average_amount_30d', 0)
        if avg_amount > 0 and amount > avg_amount * 3:
            alerts.append(f"⚠️ Montant anormal (+{((amount/avg_amount)-1)*100:.0f}% vs moyenne)")
        
        logging.info(f"🔧 Règles métiers analysées: {len(alerts)} alertes")
        return alerts
        
    except Exception as e:
        logging.error(f"❌ Erreur dans les règles métiers: {e}")
        return ["Erreur analyse règles métiers"]