import numpy as np
import logging
import json
from datetime import datetime

class FederatedIntelligence:
    def __init__(self):
        self.shared_knowledge = []
        self.bank_simulator = BankSimulator()
        self.pattern_anonymizer = PatternAnonymizer()
        self.metrics = CollectiveIntelligenceMetrics()
        self.learning_cycles = 0
        logging.info("✅ Système Federated Learning complet initialisé")
    
    def extract_anonymous_pattern(self, fraud_transaction, model_predictions):
        """Extrait un pattern SANS données sensibles"""
        try:
            # Features anonymisées (pas de données personnelles)
            pattern = {
                'pattern_id': f"pat_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                'risk_factors': {
                    'amount_range': self._categorize_amount(fraud_transaction.get('amount', 0)),
                    'transaction_type': fraud_transaction.get('transaction_type', 'UNKNOWN'),
                    'time_of_day': datetime.now().hour,
                    'consensus_strength': model_predictions.get('fraud_count', 0),
                    'business_alerts_count': model_predictions.get('business_alerts_count', 0)
                },
                'model_consensus': {
                    'rf_confidence': model_predictions.get('random_forest', {}).get('probability', 0),
                    'xgb_confidence': model_predictions.get('xgboost', {}).get('probability', 0),
                    'lgb_confidence': model_predictions.get('lightgbm', {}).get('probability', 0)
                },
                'fraud_category': self._categorize_fraud_pattern(fraud_transaction),
                'detection_timestamp': datetime.now().isoformat(),
            }
            return pattern
        except Exception as e:
            logging.error(f"❌ Erreur extraction pattern: {e}")
            return None

    def _categorize_amount(self, amount):
        """Catégorise le montant pour anonymisation"""
        if amount < 1000: return 'low'
        elif amount < 10000: return 'medium' 
        else: return 'high'
    
    def _categorize_fraud_pattern(self, transaction):
        """Catégorise le type de fraude"""
        amount = transaction.get('amount', 0)
        tx_type = transaction.get('transaction_type', '')
        
        if amount > 50000 and tx_type == 'TRANSFER':
            return 'large_transfer_fraud'
        elif amount < 100 and tx_type == 'PAYMENT':
            return 'micro_fraud' 
        else:
            return 'suspicious_pattern'
    
    def share_pattern(self, pattern):
        """Partage un pattern avec le réseau collaboratif"""
        if pattern and pattern not in self.shared_knowledge:
            self.shared_knowledge.append(pattern)
            
            # Simuler le partage avec les banques
            self.bank_simulator.simulate_pattern_sharing(pattern)
            
            logging.info(f"🔄 Pattern partagé: {pattern['pattern_id']} - {pattern['fraud_category']}")
            
            # Limiter la taille de la connaissance partagée
            if len(self.shared_knowledge) > 1000:
                self.shared_knowledge.pop(0)
                
            return True
        return False
    
    def get_relevant_patterns(self, current_transaction):
        """Trouve les patterns similaires dans la connaissance collective"""
        relevant = []
        current_risk_factors = self._extract_risk_factors(current_transaction)
        
        for pattern in self.shared_knowledge[-100:]:
            similarity = self._calculate_pattern_similarity(current_risk_factors, pattern['risk_factors'])
            if similarity > 0.7:
                pattern['similarity'] = similarity
                relevant.append(pattern)
        
        relevant.sort(key=lambda x: x['similarity'], reverse=True)
        return relevant[:5]
    
    def _extract_risk_factors(self, transaction):
        """Extrait les facteurs de risque d'une transaction"""
        return {
            'amount_range': self._categorize_amount(transaction.get('amount', 0)),
            'transaction_type': transaction.get('transaction_type', ''),
            'time_of_day': datetime.now().hour
        }
    
    def _calculate_pattern_similarity(self, factors1, factors2):
        """Calcule la similarité entre deux patterns"""
        score = 0
        total = 0
        
        for key in factors1:
            if key in factors2:
                if factors1[key] == factors2[key]:
                    score += 1
                total += 1
        
        return score / total if total > 0 else 0
    
    def get_collective_intelligence(self):
        """Retourne des statistiques sur l'intelligence collective"""
        if not self.shared_knowledge:
            return {'status': 'no_data_yet'}
            
        categories = {}
        for pattern in self.shared_knowledge:
            cat = pattern['fraud_category']
            categories[cat] = categories.get(cat, 0) + 1
        
        return {
            'total_patterns': len(self.shared_knowledge),
            'pattern_categories': categories,
            'learning_cycles': self.learning_cycles,
            'network_stats': self.bank_simulator.get_network_stats(),
            'performance_report': self.metrics.generate_collective_report(),
            'status': 'active'
        }


class BankSimulator:
    def __init__(self):
        self.banks = {
            'bank_alpha': {
                'region': 'west_africa', 
                'pattern_count': 0,
                'specialization': 'card_fraud',
                'contribution_score': 0,
                'last_activity': datetime.now()
            },
            'bank_beta': {
                'region': 'east_africa', 
                'pattern_count': 0,
                'specialization': 'account_takeover',
                'contribution_score': 0,
                'last_activity': datetime.now()
            },
            'bank_gamma': {
                'region': 'central_africa', 
                'pattern_count': 0,
                'specialization': 'money_laundering',
                'contribution_score': 0,
                'last_activity': datetime.now()
            }
        }
        self.collaboration_network = []
    
    def simulate_pattern_sharing(self, pattern):
        """Simule le partage de patterns entre les 3 banques"""
        shared_with = []
        
        for bank_id, bank_data in self.banks.items():
            bank_data['pattern_count'] += 1
            bank_data['contribution_score'] += 1
            bank_data['last_activity'] = datetime.now()
            shared_with.append(bank_id)
            logging.info(f"📤 Pattern {pattern['pattern_id']} partagé avec {bank_id}")
        
        collaboration = {
            'pattern_id': pattern['pattern_id'],
            'timestamp': datetime.now().isoformat(),
            'shared_with': shared_with,
            'fraud_category': pattern['fraud_category']
        }
        self.collaboration_network.append(collaboration)
        
        return True
    
    def get_bank_performance(self, bank_id):
        if bank_id in self.banks:
            return self.banks[bank_id]
        return None
    
    def get_network_stats(self):
        total_patterns = sum(bank['pattern_count'] for bank in self.banks.values())
        total_contributions = sum(bank['contribution_score'] for bank in self.banks.values())
        
        return {
            'total_banks': len(self.banks),
            'total_patterns_shared': total_patterns,
            'total_contributions': total_contributions,
            'bank_performance': {
                bank_id: {
                    'patterns_received': data['pattern_count'],
                    'contribution_score': data['contribution_score'],
                    'specialization': data['specialization'],
                    'region': data['region']
                }
                for bank_id, data in self.banks.items()
            },
            'recent_collaborations': self.collaboration_network[-10:] if self.collaboration_network else []
        }
    
    def simulate_bank_contribution(self, bank_id, pattern):
        if bank_id in self.banks:
            self.banks[bank_id]['contribution_score'] += 2
            self.banks[bank_id]['pattern_count'] += 1
            logging.info(f"🏦 {bank_id} a contribué un pattern: {pattern['fraud_category']}")
            return True
        return False


class PatternAnonymizer:
    def __init__(self):
        self.anonymization_rules = {
            'amount': self._anonymize_amount,
            'location': self._anonymize_location,
            'time': self._anonymize_time,
            'user_behavior': self._anonymize_behavior
        }
    
    def anonymize_transaction(self, transaction_data):
        try:
            anonymized = {
                'technical_features': {
                    'amount_category': self._anonymize_amount(transaction_data.get('amount', 0)),
                    'transaction_type': transaction_data.get('transaction_type'),
                    'hour_of_day': self._anonymize_time(transaction_data.get('timestamp')),
                    'device_complexity': 'high' if transaction_data.get('device_fingerprint') else 'low',
                    'session_duration': self._categorize_session(transaction_data.get('session_duration', 0))
                },
                'risk_patterns': {
                    'velocity_anomaly': transaction_data.get('rapid_succession', False),
                    'amount_anomaly': transaction_data.get('amount_spike', False),
                    'behavior_anomaly': transaction_data.get('behavior_change', False),
                    'geographic_anomaly': transaction_data.get('impossible_travel', False)
                },
                'fraud_metadata': {
                    'confidence_level': transaction_data.get('confidence', 'medium'),
                    'detection_method': transaction_data.get('detection_method', 'ml_ensemble'),
                    'false_positive_risk': transaction_data.get('fp_risk', 'low')
                }
            }
            return anonymized
        except Exception as e:
            logging.error(f"❌ Erreur anonymisation: {e}")
            return None
    
    def _anonymize_amount(self, amount):
        if amount <= 100: return 'micro'
        elif amount <= 1000: return 'small'
        elif amount <= 10000: return 'medium'
        elif amount <= 50000: return 'large'
        else: return 'very_large'
    
    def _anonymize_time(self, timestamp):
        if timestamp:
            hour = datetime.fromisoformat(timestamp).hour
            if 0 <= hour < 6: return 'night'
            elif 6 <= hour < 12: return 'morning'
            elif 12 <= hour < 18: return 'afternoon'
            else: return 'evening'
        return 'unknown'
    
    def _anonymize_location(self, location_data):
        return 'region_anonymous'
    
    def _anonymize_behavior(self, behavior_data):
        return {
            'session_frequency': 'normal',
            'device_consistency': 'high',
            'transaction_habits': 'consistent'
        }
    
    def _categorize_session(self, duration_seconds):
        if duration_seconds < 60: return 'short'
        elif duration_seconds < 300: return 'medium'
        else: return 'long'


class CollectiveIntelligenceMetrics:
    def __init__(self):
        self.performance_history = []
        self.baseline_metrics = {}
        self.improvement_tracking = {}
    
    def calculate_collective_improvement(self, current_performance, baseline_performance):
        improvements = {}
        metrics_to_compare = [
            'fraud_detection_rate',
            'false_positive_rate', 
            'response_time',
            'new_fraud_detection'
        ]
        
        for metric in metrics_to_compare:
            current = current_performance.get(metric, 0)
            baseline = baseline_performance.get(metric, 0)
            
            if baseline > 0:
                improvement = ((current - baseline) / baseline) * 100
                improvements[metric] = {
                    'current': current,
                    'baseline': baseline,
                    'improvement_percent': round(improvement, 2),
                    'trend': 'positive' if improvement > 0 else 'negative'
                }
            else:
                improvements[metric] = {
                    'current': current,
                    'baseline': baseline,
                    'improvement_percent': 0,
                    'trend': 'neutral'
                }
        
        self.performance_history.append({
            'timestamp': datetime.now().isoformat(),
            'improvements': improvements,
            'overall_score': self._calculate_overall_score(improvements)
        })
        
        return improvements
    
    def _calculate_overall_score(self, improvements):
        if not improvements:
            return 0
        positive_improvements = [
            imp['improvement_percent'] 
            for imp in improvements.values() 
            if imp['trend'] == 'positive'
        ]
        if positive_improvements:
            return round(sum(positive_improvements) / len(positive_improvements), 2)
        return 0
    
    def get_performance_trends(self):
        if len(self.performance_history) < 2:
            return {'status': 'insufficient_data'}
        recent_performance = self.performance_history[-1]
        previous_performance = self.performance_history[-2] if len(self.performance_history) >= 2 else recent_performance
        trend_analysis = {
            'current_overall_score': recent_performance['overall_score'],
            'previous_overall_score': previous_performance['overall_score'],
            'trend_direction': 'improving' if recent_performance['overall_score'] > previous_performance['overall_score'] else 'declining',
            'trend_magnitude': abs(recent_performance['overall_score'] - previous_performance['overall_score']),
            'analysis_timestamp': datetime.now().isoformat()
        }
        return trend_analysis
    
    def generate_collective_report(self):
        if not self.performance_history:
            return {'status': 'no_data_available'}
        latest = self.performance_history[-1]
        return {
            'collective_intelligence_report': {
                'timestamp': datetime.now().isoformat(),
                'performance_history_count': len(self.performance_history),
                'current_overall_score': latest['overall_score'],
                'key_improvements': latest['improvements'],
                'trend_analysis': self.get_performance_trends(),
                'recommendations': self._generate_recommendations(latest['improvements'])
            }
        }
    
    def _generate_recommendations(self, improvements):
        recommendations = []
        for metric, data in improvements.items():
            if data['trend'] == 'negative':
                recommendations.append(f"Améliorer les performances sur {metric}")
            elif data['improvement_percent'] > 20:
                recommendations.append(f"Maintenir l'excellente performance sur {metric}")
        return recommendations if recommendations else ["Performances optimales - continuer la collaboration"]