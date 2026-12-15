import json
import logging
from datetime import datetime, timedelta
from collections import defaultdict, deque
import numpy as np
from flask_socketio import SocketIO, emit

class RealTimeDashboard:
    """Système de dashboard temps réel pour monitoring complet"""
    
    def __init__(self, socketio: SocketIO):
        self.socketio = socketio
        self.metrics_history = {
            'adaptive_weights': deque(maxlen=100),
            'predictions': deque(maxlen=200),
            'pre_crime_scores': deque(maxlen=150),
            'immune_responses': deque(maxlen=100),
            'federated_patterns': deque(maxlen=50),
            'response_actions': deque(maxlen=100)
        }
        
        self.live_metrics = {
            'current_weights': {},
            'active_alerts': [],
            'system_health': {},
            'throughput': 0,
            'fraud_rate': 0.0
        }
        
        self.alert_system = AlertSystem()
        self.latest_model_explanations = {}

        logging.info("✅ Dashboard temps réel initialisé")


    def update_model_explanations(self, explanations: dict):
        """Met à jour les explications SHAP et les envoie au dashboard"""

        self.latest_model_explanations = explanations

        try:
            self.socketio.emit(
                "model_explanations_update",
                explanations
            )
        except Exception as e:
            logging.error(f"Dashboard SHAP emit error: {e}")
    
    def update_adaptive_weights(self, weights: dict, transaction_id: str):
        """Met à jour les poids adaptatifs en temps réel"""
        timestamp = datetime.now()
        
        weight_data = {
            'timestamp': timestamp.isoformat(),
            'weights': weights,
            'transaction_id': transaction_id
        }
        
        self.metrics_history['adaptive_weights'].append(weight_data)
        self.live_metrics['current_weights'] = weights
        
        # Émission temps réel
        self.socketio.emit('adaptive_weights_update', {
            'weights': weights,
            'transaction_id': transaction_id,
            'timestamp': timestamp.isoformat()
        })
    
    def record_prediction(self, transaction_data: dict, predictions: dict, final_decision: dict):
        """Enregistre une prédiction pour l'historique"""
        timestamp = datetime.now()
        
        prediction_record = {
            'timestamp': timestamp.isoformat(),
            'transaction': {
                'amount': transaction_data.get('amount'),
                'type': transaction_data.get('transaction_type'),
                'origin': transaction_data.get('origin_id')
            },
            'model_predictions': predictions,
            'final_decision': final_decision,
            'pre_crime_score': transaction_data.get('pre_crime_risk', 0)
        }
        
        self.metrics_history['predictions'].append(prediction_record)
        
        # Mise à jour des métriques en temps réel
        self._update_live_metrics(prediction_record)
        
        # Émission pour le frontend
        self.socketio.emit('new_prediction', prediction_record)
    
    def update_pre_crime_metrics(self, user_id: str, risk_score: float, alerts: list):
        """Met à jour les métriques Pre-Crime"""
        timestamp = datetime.now()
        
        pre_crime_data = {
            'timestamp': timestamp.isoformat(),
            'user_id': user_id,
            'risk_score': risk_score,
            'alerts': alerts,
            'alert_count': len(alerts)
        }
        
        self.metrics_history['pre_crime_scores'].append(pre_crime_data)
        
        # Vérifie les alertes critiques
        if risk_score > 0.8:
            self.alert_system.add_alert('pre_crime_high_risk', {
                'user_id': user_id,
                'risk_score': risk_score,
                'alerts': alerts
            })
        
        self.socketio.emit('pre_crime_update', pre_crime_data)
    
    def update_immune_system_metrics(self, antibody_data: dict, recognition_result: dict):
        """Met à jour les métriques du système immunitaire"""
        timestamp = datetime.now()
        
        immune_data = {
            'timestamp': timestamp.isoformat(),
            'antibody_created': antibody_data is not None,
            'recognition_result': recognition_result,
            'similar_attack_detected': recognition_result.get('similar_attack', False)
        }
        
        if antibody_data:
            immune_data.update({
                'antibody_id': antibody_data.get('antibody_id'),
                'fraud_pattern': antibody_data.get('fraud_pattern'),
                'risk_score': antibody_data.get('risk_score')
            })
        
        self.metrics_history['immune_responses'].append(immune_data)
        self.socketio.emit('immune_system_update', immune_data)
    
    def update_federated_intelligence(self, pattern_shared: bool, pattern_data: dict, network_stats: dict):
        """Met à jour les métriques d'intelligence collective"""
        timestamp = datetime.now()
        
        federated_data = {
            'timestamp': timestamp.isoformat(),
            'pattern_shared': pattern_shared,
            'pattern_category': pattern_data.get('fraud_category') if pattern_data else None,
            'network_stats': network_stats,
            'total_patterns': network_stats.get('total_patterns', 0)
        }
        
        self.metrics_history['federated_patterns'].append(federated_data)
        self.socketio.emit('federated_intelligence_update', federated_data)
    
    def record_response_action(self, action_type: str, transaction_data: dict, result: dict):
        """Enregistre les actions de réponse automatique"""
        timestamp = datetime.now()
        
        response_data = {
            'timestamp': timestamp.isoformat(),
            'action_type': action_type,
            'transaction_id': transaction_data.get('id'),
            'amount': transaction_data.get('amount'),
            'result': result,
            'status': result.get('status', 'unknown')
        }
        
        self.metrics_history['response_actions'].append(response_data)
        
        # Alerte pour les actions critiques
        if action_type in ['block_transaction', 'immediate_block', 'freeze_account']:
            self.alert_system.add_alert('critical_action_taken', response_data)
        
        self.socketio.emit('response_action_taken', response_data)
    
    def _update_live_metrics(self, prediction_record: dict):
        """Met à jour les métriques en temps réel"""
        # Calcul du débit
        recent_predictions = [p for p in self.metrics_history['predictions'] 
                            if datetime.fromisoformat(p['timestamp']) > datetime.now() - timedelta(minutes=1)]
        self.live_metrics['throughput'] = len(recent_predictions)
        
        # Taux de fraude
        recent_frauds = [p for p in recent_predictions 
                        if p['final_decision'].get('prediction') == 'Fraud']
        self.live_metrics['fraud_rate'] = len(recent_frauds) / max(len(recent_predictions), 1)
        
        # Mise à jour santé système
        self._update_system_health()
    
    def _update_system_health(self):
        """Calcule la santé globale du système"""
        health_metrics = {}
        
        # Santé adaptative (variation des poids)
        if self.metrics_history['adaptive_weights']:
            recent_weights = list(self.metrics_history['adaptive_weights'])[-10:]
            weight_variation = self._calculate_weight_variation(recent_weights)
            health_metrics['adaptive_health'] = max(0, 1 - weight_variation)
        
               # Santé Pre-Crime
        if self.metrics_history['pre_crime_scores']:
            recent_scores = []
            if 'pre_crime_scores' in self.metrics_history and isinstance(self.metrics_history['pre_crime_scores'], list):
                recent_scores = [p['risk_score'] for p in self.metrics_history['pre_crime_scores'][-20:]]
            
            avg_pre_crime = np.mean(recent_scores) if recent_scores else 0.0
            health_metrics['pre_crime_health'] = 1 - avg_pre_crime  # Plus bas = meilleur
        
        # Santé immunitaire
        if self.metrics_history['immune_responses']:
            recent_immune = list(self.metrics_history['immune_responses'])[-10:]
            recognition_rate = sum(1 for r in recent_immune if r['similar_attack_detected']) / len(recent_immune)
            health_metrics['immune_health'] = recognition_rate
        
        self.live_metrics['system_health'] = health_metrics
        
        # Émission santé système
        self.socketio.emit('system_health_update', {
            'health_metrics': health_metrics,
            'overall_score': np.mean(list(health_metrics.values())) if health_metrics else 0.5,
            'timestamp': datetime.now().isoformat()
        })
    
    def _calculate_weight_variation(self, weight_data: list) -> float:
        """Calcule la variation des poids adaptatifs"""
        if len(weight_data) < 2:
            return 0.0
        
        variations = []
        for i in range(1, len(weight_data)):
            current = weight_data[i]['weights']
            previous = weight_data[i-1]['weights']
            
            for model in current:
                if model in previous:
                    variation = abs(current[model] - previous[model])
                    variations.append(variation)
        
        return np.mean(variations) if variations else 0.0
    
    def get_dashboard_data(self) -> dict:
        """Retourne toutes les données pour le dashboard"""
        return {
            'live_metrics': self.live_metrics,
            'recent_activity': {
                'last_predictions': list(self.metrics_history['predictions'])[-10:],
                'last_weights': list(self.metrics_history['adaptive_weights'])[-5:],
                'active_alerts': self.alert_system.get_active_alerts(),
                'recent_responses': list(self.metrics_history['response_actions'])[-5:]
            },
            'historical_stats': self._get_historical_stats(),
            'timestamp': datetime.now().isoformat()
        }
    
    def _get_historical_stats(self) -> dict:
        """Calcule les statistiques historiques"""
        stats = {}
        
        # Statistiques prédictions
        if self.metrics_history['predictions']:
            predictions = list(self.metrics_history['predictions'])
            fraud_count = sum(1 for p in predictions if p['final_decision'].get('prediction') == 'Fraud')
            stats['total_predictions'] = len(predictions)
            stats['fraud_percentage'] = fraud_count / len(predictions)
            stats['avg_confidence'] = np.mean([p['final_decision'].get('probability', 0) for p in predictions])
        
        # Statistiques Pre-Crime
        if self.metrics_history['pre_crime_scores']:
            pre_crime_scores = [p['risk_score'] for p in self.metrics_history['pre_crime_scores']]
            stats['avg_pre_crime_risk'] = np.mean(pre_crime_scores)
            stats['high_risk_alerts'] = sum(1 for score in pre_crime_scores if score > 0.7)
        
        return stats

class AlertSystem:
    """Système de gestion des alertes temps réel"""
    
    def __init__(self, alert_ttl: int = 3600):  # 1 heure par défaut
        self.active_alerts = []
        self.alert_ttl = alert_ttl
        self.alert_types = {
            'pre_crime_high_risk': {'priority': 'medium', 'color': 'orange'},
            'critical_action_taken': {'priority': 'high', 'color': 'red'},
            'system_anomaly': {'priority': 'high', 'color': 'red'},
            'performance_degradation': {'priority': 'medium', 'color': 'yellow'},
            'new_fraud_pattern': {'priority': 'low', 'color': 'blue'}
        }
    
    def add_alert(self, alert_type: str, data: dict):
        """Ajoute une nouvelle alerte"""
        if alert_type not in self.alert_types:
            logging.warning(f"Type d'alerte inconnu: {alert_type}")
            return
        
        alert_config = self.alert_types[alert_type]
        
        alert = {
            'id': f"alert_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            'type': alert_type,
            'priority': alert_config['priority'],
            'color': alert_config['color'],
            'data': data,
            'timestamp': datetime.now().isoformat(),
            'acknowledged': False
        }
        
        self.active_alerts.append(alert)
        
        # Nettoyage des anciennes alertes
        self._cleanup_old_alerts()
        
        logging.info(f"🚨 Nouvelle alerte: {alert_type} (priorité: {alert_config['priority']})")
    
    def acknowledge_alert(self, alert_id: str):
        """Marque une alerte comme acquittée"""
        for alert in self.active_alerts:
            if alert['id'] == alert_id:
                alert['acknowledged'] = True
                break
    
    def get_active_alerts(self) -> list:
        """Retourne les alertes actives non acquittées"""
        self._cleanup_old_alerts()
        return [alert for alert in self.active_alerts if not alert['acknowledged']]
    
    def _cleanup_old_alerts(self):
        """Supprime les alertes expirées"""
        now = datetime.now()
        self.active_alerts = [
            alert for alert in self.active_alerts
            if datetime.fromisoformat(alert['timestamp']) > now - timedelta(seconds=self.alert_ttl)
        ]