import numpy as np
import logging
from datetime import datetime, timedelta
from collections import defaultdict, deque

class PreCrimeDetector:
    def __init__(self):
        self.user_behavior_profiles = defaultdict(lambda: {
            'transaction_patterns': deque(maxlen=100),
            'amount_distribution': [],
            'time_patterns': [],
            'device_fingerprints': set(),
            'last_password_change': None,
            'failed_attempts': 0,
            'last_failed_attempt': None
        })
        
        self.suspicious_patterns = {
            'rapid_succession': {'threshold': 3, 'time_window': 300},  # 3 transactions en 5min
            'amount_spike': {'multiplier': 10},  # Montant 10x supérieur à la moyenne
            'geographic_impossibility': {'max_speed_kmh': 800},  # Vitesse impossible
            'device_hopping': {'max_devices': 3, 'time_window': 3600},  # 3 devices en 1h
            'password_change_before_large_transfer': {'time_window': 3600},  # 1h avant grosse transaction
            'multiple_failed_logins': {'threshold': 3, 'time_window': 900}  # 3 échecs en 15min
        }
        
        logging.info("✅ Système Pre-Crime initialisé")

    def analyze_user_behavior(self, user_id, transaction_data):
        """Analyse le comportement utilisateur pour détecter des anomalies"""
        profile = self.user_behavior_profiles[user_id]
        alerts = []
        risk_score = 0
        
        # 1. Vérification succession rapide
        if self._detect_rapid_succession(profile, transaction_data):
            alerts.append("Succession rapide de transactions")
            risk_score += 25
        
        # 2. Détection spike de montant
        if self._detect_amount_spike(profile, transaction_data):
            alerts.append("Spike anormal du montant transactionnel")
            risk_score += 30
            
        # 3. Vérification changement mot de passe récent
        if self._detect_password_change_before_transfer(profile, transaction_data):
            alerts.append("Changement mot de passe avant grosse transaction")
            risk_score += 35
            
        # 4. Tentatives échouées multiples
        if self._detect_multiple_failed_logins(profile, transaction_data):
            alerts.append("Tentatives de connexion échouées multiples")
            risk_score += 20
            
        # 5. Changement d'appareil suspect
        if self._detect_device_hopping(profile, transaction_data):
            alerts.append("Utilisation multiple d'appareils en peu de temps")
            risk_score += 25
        
        # Mettre à jour le profil utilisateur
        self._update_user_profile(profile, transaction_data)
        
        return {
            'risk_score': min(risk_score, 100),
            'alerts': alerts,
            'behavior_analyzed': True,
            'profile_maturity': len(profile['transaction_patterns'])
        }

    def _detect_rapid_succession(self, profile, transaction_data):
        """Détecte les transactions en succession rapide"""
        current_time = datetime.now()
        recent_transactions = [
            t for t in profile['transaction_patterns']
            if current_time - t['timestamp'] < timedelta(seconds=self.suspicious_patterns['rapid_succession']['time_window'])
        ]
        
        return len(recent_transactions) >= self.suspicious_patterns['rapid_succession']['threshold']

    def _detect_amount_spike(self, profile, transaction_data):
        """Détecte les spikes anormaux de montant"""
        if len(profile['amount_distribution']) < 5:
            return False
            
        current_amount = transaction_data.get('amount', 0)
        avg_amount = np.mean(profile['amount_distribution'])
        threshold = avg_amount * self.suspicious_patterns['amount_spike']['multiplier']
        
        return current_amount > threshold and current_amount > 1000  # Seuil minimum

    def _detect_password_change_before_transfer(self, profile, transaction_data):
        """Détecte changement mot de passe avant grosse transaction"""
        if not profile['last_password_change']:
            return False
            
        current_amount = transaction_data.get('amount', 0)
        time_since_change = datetime.now() - profile['last_password_change']
        
        return (current_amount > 5000 and 
                time_since_change < timedelta(seconds=self.suspicious_patterns['password_change_before_large_transfer']['time_window']))

    def _detect_multiple_failed_logins(self, profile, transaction_data):
        """Détecte tentatives échouées multiples"""
        if profile['failed_attempts'] < self.suspicious_patterns['multiple_failed_logins']['threshold']:
            return False
            
        if not profile['last_failed_attempt']:
            return False
            
        time_since_last_attempt = datetime.now() - profile['last_failed_attempt']
        return time_since_last_attempt < timedelta(seconds=self.suspicious_patterns['multiple_failed_logins']['time_window'])

    def _detect_device_hopping(self, profile, transaction_data):
        """Détecte changement rapide d'appareils"""
        device_id = transaction_data.get('device_id')
        if not device_id:
            return False
            
        current_time = datetime.now()
        recent_devices = {
            dev for dev, timestamp in profile['device_fingerprints']
            if current_time - timestamp < timedelta(seconds=self.suspicious_patterns['device_hopping']['time_window'])
        }
        
        return len(recent_devices) >= self.suspicious_patterns['device_hopping']['max_devices']

    def _update_user_profile(self, profile, transaction_data):
        """Met à jour le profil comportemental de l'utilisateur"""
        current_time = datetime.now()
        
        # Ajouter la transaction actuelle
        profile['transaction_patterns'].append({
            'timestamp': current_time,
            'amount': transaction_data.get('amount'),
            'type': transaction_data.get('transaction_type')
        })
        
        # Mettre à jour la distribution des montants
        profile['amount_distribution'].append(transaction_data.get('amount', 0))
        if len(profile['amount_distribution']) > 50:  # Garder les 50 dernières
            profile['amount_distribution'].pop(0)
            
        # Mettre à jour les empreintes appareil
        device_id = transaction_data.get('device_id')
        if device_id:
            profile['device_fingerprints'].add((device_id, current_time))
            # Nettoyer les anciennes empreintes
            profile['device_fingerprints'] = {
                (dev, ts) for dev, ts in profile['device_fingerprints']
                if current_time - ts < timedelta(days=7)  # Garder 7 jours
            }

    def record_failed_login(self, user_id):
        """Enregistre une tentative de connexion échouée"""
        profile = self.user_behavior_profiles[user_id]
        profile['failed_attempts'] += 1
        profile['last_failed_attempt'] = datetime.now()

    def record_password_change(self, user_id):
        """Enregistre un changement de mot de passe"""
        profile = self.user_behavior_profiles[user_id]
        profile['last_password_change'] = datetime.now()
        profile['failed_attempts'] = 0  # Réinitialiser les tentatives échouées

    def get_user_risk_profile(self, user_id):
        """Retourne le profil de risque d'un utilisateur"""
        if user_id not in self.user_behavior_profiles:
            return {'risk_level': 'unknown', 'data_points': 0}
            
        profile = self.user_behavior_profiles[user_id]
        data_points = len(profile['transaction_patterns'])
        
        if data_points < 5:
            risk_level = 'low'
        elif data_points < 20:
            risk_level = 'medium'
        else:
            risk_level = 'high'  # Assez de données pour une analyse fiable
            
        return {
            'risk_level': risk_level,
            'data_points': data_points,
            'transaction_count': len(profile['transaction_patterns']),
            'devices_used': len(profile['device_fingerprints'])
        }