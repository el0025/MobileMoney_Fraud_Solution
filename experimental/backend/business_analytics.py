import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List
import logging

class BusinessMetrics:
    """Calcul des métriques business et ROI"""
    
    def __init__(self):
        self.transaction_history = []
        self.fraud_costs = {
            'average_fraud_loss': 5000,  # Perte moyenne par fraude
            'investigation_cost': 200,   # Coût investigation par alerte
            'false_positive_cost': 50,   # Coût client faux positif
            'operational_cost_per_tx': 0.10  # Coût opérationnel par transaction
        }
        
    def calculate_roi(self, detection_data: Dict) -> Dict:
        """Calcule le ROI du système de détection"""
        total_transactions = len(self.transaction_history)
        detected_frauds = detection_data.get('detected_frauds', 0)
        prevented_losses = detected_frauds * self.fraud_costs['average_fraud_loss']
        
        # Coûts du système
        investigation_costs = detection_data.get('investigations', 0) * self.fraud_costs['investigation_cost']
        false_positive_costs = detection_data.get('false_positives', 0) * self.fraud_costs['false_positive_cost']
        operational_costs = total_transactions * self.fraud_costs['operational_cost_per_tx']
        
        total_costs = investigation_costs + false_positive_costs + operational_costs
        total_savings = prevented_losses
        
        roi = ((total_savings - total_costs) / total_costs * 100) if total_costs > 0 else 0
        
        return {
            'roi_percentage': round(roi, 2),
            'total_savings': total_savings,
            'total_costs': total_costs,
            'prevented_losses': prevented_losses,
            'investigation_costs': investigation_costs,
            'false_positive_costs': false_positive_costs,
            'operational_costs': operational_costs,
            'net_savings': total_savings - total_costs
        }
    
    def calculate_fraud_trends(self, period_days: int = 30) -> Dict:
        """Analyse les tendances de fraude"""
        cutoff_date = datetime.now() - timedelta(days=period_days)
        recent_tx = [tx for tx in self.transaction_history 
                    if tx['timestamp'] > cutoff_date]
        
        if not recent_tx:
            return {}
        
        df = pd.DataFrame(recent_tx)
        
        # Taux de fraude par jour
        daily_fraud = df.groupby(df['timestamp'].dt.date)['is_fraud'].mean()
        
        # Patterns par type de transaction
        fraud_by_type = df.groupby('transaction_type')['is_fraud'].mean()
        
        # Montants moyens des fraudes
        fraud_amounts = df[df['is_fraud'] == True]['amount']
        
        return {
            'avg_daily_fraud_rate': daily_fraud.mean(),
            'fraud_trend': 'increasing' if daily_fraud.iloc[-1] > daily_fraud.iloc[0] else 'decreasing',
            'high_risk_transaction_types': fraud_by_type[fraud_by_type > 0.1].to_dict(),
            'avg_fraud_amount': fraud_amounts.mean() if len(fraud_amounts) > 0 else 0,
            'total_fraud_prevented': fraud_amounts.sum() if len(fraud_amounts) > 0 else 0
        }
    
class PerformanceReports:
    """Génération de rapports de performance"""
    
    def __init__(self):
        self.report_history = []
    
    def generate_daily_report(self) -> Dict:
        """Génère un rapport quotidien de performance"""
        from datetime import datetime, date
        
        today = date.today()
        daily_transactions = [tx for tx in self.transaction_history 
                             if tx['timestamp'].date() == today]
        
        if not daily_transactions:
            return {'error': 'No transactions today'}
        
        df = pd.DataFrame(daily_transactions)
        
        report = {
            'report_date': today.isoformat(),
            'total_transactions': len(daily_transactions),
            'fraudulent_transactions': df['is_fraud'].sum(),
            'fraud_rate': df['is_fraud'].mean(),
            'total_volume': df['amount'].sum(),
            'avg_transaction_amount': df['amount'].mean(),
            'peak_hour': df['timestamp'].dt.hour.mode().iloc[0] if len(df) > 0 else 0,
            'system_uptime': '99.9%',  # À connecter avec monitoring système
            'false_positive_rate': self._calculate_false_positive_rate(daily_transactions),
            'top_alert_categories': self._get_top_alert_categories(daily_transactions)
        }
        
        # Sauvegarde du rapport
        self.report_history.append({
            'timestamp': datetime.now(),
            'report': report
        })
        
        return report
    
    def _calculate_false_positive_rate(self, transactions: List) -> float:
        """Calcule le taux de faux positifs"""
        # Logique simplifiée - à adapter avec les vrais données
        flagged_transactions = [tx for tx in transactions if tx.get('flagged', False)]
        false_positives = [tx for tx in flagged_transactions if not tx['is_fraud']]
        
        return len(false_positives) / len(flagged_transactions) if flagged_transactions else 0
    
    def _get_top_alert_categories(self, transactions: List) -> List:
        """Retourne les catégories d'alertes les plus fréquentes"""
        alert_categories = []
        for tx in transactions:
            if 'alerts' in tx:
                alert_categories.extend(tx['alerts'])
        
        from collections import Counter
        return Counter(alert_categories).most_common(5)