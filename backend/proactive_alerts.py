from typing import List, Dict
from datetime import datetime
import logging

class ProactiveAlertSystem:
    """Système d'alertes proactives basé sur les tendances"""
    
    def __init__(self):
        self.alert_rules = self._initialize_alert_rules()
        self.sent_alerts = []
    
    def _initialize_alert_rules(self) -> List[Dict]:
        """Initialise les règles d'alertes proactives"""
        return [
            {
                'name': 'fraud_spike_alert',
                'condition': self._check_fraud_spike,
                'threshold': 0.15,  # 15% d'augmentation
                'message': 'Spike anormal détecté dans le taux de fraude',
                'severity': 'high'
            },
            {
                'name': 'new_fraud_pattern',
                'condition': self._check_new_patterns,
                'message': 'Nouveau pattern de fraude détecté',
                'severity': 'medium'
            },
            {
                'name': 'system_performance_degradation',
                'condition': self._check_performance,
                'threshold': 0.95,  # 95% de précision
                'message': 'Performance du système en degradation',
                'severity': 'high'
            },
            {
                'name': 'high_volume_alert',
                'condition': self._check_volume_spike,
                'threshold': 2.0,  # 2x volume normal
                'message': 'Volume de transactions anormalement élevé',
                'severity': 'medium'
            }
        ]
    
    def check_proactive_alerts(self, analytics_data: Dict) -> List[Dict]:
        """Vérifie toutes les règles d'alertes proactives"""
        triggered_alerts = []
        
        for rule in self.alert_rules:
            try:
                should_alert, details = rule['condition'](analytics_data, rule.get('threshold'))
                if should_alert:
                    alert = {
                        'rule_name': rule['name'],
                        'message': rule['message'],
                        'severity': rule['severity'],
                        'details': details,
                        'timestamp': datetime.now().isoformat(),
                        'alert_id': f"proactive_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                    }
                    triggered_alerts.append(alert)
                    self.sent_alerts.append(alert)
            except Exception as e:
                logging.error(f"Erreur règle alerte {rule['name']}: {e}")
        
        return triggered_alerts
    
    def _check_fraud_spike(self, analytics_data: Dict, threshold: float) -> tuple:
        """Détecte les spikes anormaux de fraude"""
        current_rate = analytics_data.get('current_fraud_rate', 0)
        historical_avg = analytics_data.get('historical_fraud_rate', 0)
        
        if historical_avg > 0 and current_rate > 0:
            increase_ratio = current_rate / historical_avg
            return increase_ratio > (1 + threshold), {
                'current_rate': current_rate,
                'historical_avg': historical_avg,
                'increase_ratio': increase_ratio
            }
        
        return False, {}
    
    def _check_new_patterns(self, analytics_data: Dict, threshold=None) -> tuple:
        """Détecte les nouveaux patterns de fraude"""
        new_patterns = analytics_data.get('new_fraud_patterns', [])
        return len(new_patterns) > 0, {'new_patterns': new_patterns}
    
    def _check_performance(self, analytics_data: Dict, threshold: float) -> tuple:
        """Vérifie la performance du système"""
        accuracy = analytics_data.get('system_accuracy', 1.0)
        return accuracy < threshold, {
            'current_accuracy': accuracy,
            'threshold': threshold
        }
    
    def _check_volume_spike(self, analytics_data: Dict, threshold: float) -> tuple:
        """Détecte les spikes de volume"""
        current_volume = analytics_data.get('current_volume', 0)
        historical_volume = analytics_data.get('historical_volume', 0)
        
        if historical_volume > 0 and current_volume > 0:
            volume_ratio = current_volume / historical_volume
            return volume_ratio > threshold, {
                'current_volume': current_volume,
                'historical_volume': historical_volume,
                'volume_ratio': volume_ratio
            }
        
        return False, {}