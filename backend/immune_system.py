from __future__ import annotations
import logging
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
import hashlib
import json


class MutationEngine:
    """Moteur de mutation pour faire évoluer les anticorps"""
    
    def __init__(self, mutation_rate: float = 0.1):
        self.mutation_rate = mutation_rate
        self.mutation_history = []
    
    def mutate_antibody(self, antibody: 'DigitalAntibody') -> List['DigitalAntibody']:
        """
        Crée des variants mutants d'un anticorps
        Retourne une liste d'anticorps mutants
        """
        mutants = []
        
        # Mutation du pattern de montant
        if np.random.random() < self.mutation_rate:
            amount_mutants = self._mutate_amount_pattern(antibody)
            mutants.extend(amount_mutants)
        
        # Mutation des types de transaction
        if np.random.random() < self.mutation_rate:
            type_mutants = self._mutate_transaction_type(antibody)
            mutants.extend(type_mutants)
        
        # Mutation des patterns d'IDs
        if np.random.random() < self.mutation_rate:
            id_mutants = self._mutate_id_patterns(antibody)
            mutants.extend(id_mutants)
        
        # Enregistrement de la mutation
        if mutants:
            self.mutation_history.append({
                'original': antibody.signature,
                'mutants': [m.signature for m in mutants],
                'timestamp': datetime.now()
            })
        
        return mutants
    
    def _mutate_amount_pattern(self, antibody: 'DigitalAntibody') -> List['DigitalAntibody']:
        """Crée des mutants avec des variations de montant"""
        original_amount = antibody.pattern.get('amount', 0)
        mutants = []
        
        # Variations de ±10% à ±50%
        variations = [0.1, 0.2, 0.3, 0.4, 0.5]
        
        for variation in variations:
            for direction in [1, -1]:
                new_amount = original_amount * (1 + direction * variation)
                
                # Ne crée pas de montants négatifs
                if new_amount > 0:
                    mutant_pattern = antibody.pattern.copy()
                    mutant_pattern['amount'] = new_amount
                    
                    # Score de risque ajusté (légèrement réduit pour les mutants)
                    mutant_risk = antibody.risk_score * 0.8
                    
                    mutant = DigitalAntibody(mutant_pattern, mutant_risk)
                    mutants.append(mutant)
        
        return mutants
    
    def _mutate_transaction_type(self, antibody: 'DigitalAntibody') -> List['DigitalAntibody']:
        """Crée des mutants avec différents types de transaction"""
        original_type = antibody.pattern.get('transaction_type', '')
        mutants = []
        
        # Types de transaction alternatifs
        alternative_types = {
            'international': ['wire_transfer', 'foreign_exchange'],
            'crypto': ['digital_asset', 'blockchain'],
            'urgent': ['priority', 'express'],
            'wire_transfer': ['international', 'cross_border']
        }
        
        if original_type in alternative_types:
            for alt_type in alternative_types[original_type]:
                mutant_pattern = antibody.pattern.copy()
                mutant_pattern['transaction_type'] = alt_type
                
                mutant = DigitalAntibody(mutant_pattern, antibody.risk_score * 0.9)
                mutants.append(mutant)
        
        return mutants
    
    def _mutate_id_patterns(self, antibody: 'DigitalAntibody') -> List['DigitalAntibody']:
        """Crée des mutants avec des patterns d'ID différents"""
        mutants = []
        
        # Patterns communs d'IDs suspects
        suspicious_patterns = ['NEW', 'SUSP', 'UNKN', 'TEMP', 'FALSE', 'TEST']
        
        for pattern in suspicious_patterns:
            # Mutation de l'origin_id
            if 'origin_id' in antibody.pattern:
                mutant_pattern = antibody.pattern.copy()
                mutant_pattern['origin_id'] = pattern + 'XXXX'
                mutant = DigitalAntibody(mutant_pattern, antibody.risk_score * 0.85)
                mutants.append(mutant)
            
            # Mutation du destination_id
            if 'destination_id' in antibody.pattern:
                mutant_pattern = antibody.pattern.copy()
                mutant_pattern['destination_id'] = pattern + 'XXXX'
                mutant = DigitalAntibody(mutant_pattern, antibody.risk_score * 0.85)
                mutants.append(mutant)
        
        return mutants
    
    def get_mutation_stats(self) -> Dict:
        """Retourne les statistiques de mutation"""
        return {
            'total_mutations': len(self.mutation_history),
            'successful_mutations': sum(len(m['mutants']) for m in self.mutation_history),
            'mutation_rate': self.mutation_rate
        }

class DigitalAntibody:
    """Anticorps numérique pour reconnaître des patterns spécifiques de fraude"""
    
    def __init__(self, pattern: Dict, risk_score: float, created_at: datetime = None):
        self.pattern = pattern
        self.risk_score = risk_score
        self.created_at = created_at or datetime.now()
        self.affinity = 1.0  # Force de reconnaissance
        self.detection_count = 0
        self.signature = self._generate_signature(pattern)
    
    def _generate_signature(self, pattern: Dict) -> str:
        """Génère une signature unique pour le pattern"""
        pattern_str = json.dumps(pattern, sort_keys=True)
        return hashlib.md5(pattern_str.encode()).hexdigest()
    
    def recognize(self, transaction: Dict) -> Tuple[bool, float]:
        """
        Reconnaît si la transaction correspond au pattern
        Retourne (reconnaissance, score_similarité)
        """
        similarity = self._calculate_similarity(transaction)
        recognized = similarity > 0.7  # Seuil de reconnaissance
        
        if recognized:
            self.detection_count += 1
            # Renforce l'anticorps à chaque détection réussie
            self.affinity = min(1.0, self.affinity + 0.05)
        
        return recognized, similarity * self.risk_score * self.affinity
    
    def _calculate_similarity(self, transaction: Dict) -> float:
        """Calcule la similarité entre la transaction et le pattern de l'anticorps"""
        similarity_scores = []
        
        for key, pattern_value in self.pattern.items():
            if key in transaction:
                trans_value = transaction[key]
                score = self._compare_values(pattern_value, trans_value, key)
                similarity_scores.append(score)
        
        return np.mean(similarity_scores) if similarity_scores else 0.0
    
    def _compare_values(self, pattern_val, trans_val, key: str) -> float:
        """Compare deux valeurs selon le type de champ"""
        if key == 'amount':
            # Similarité basée sur la différence relative
            amount_diff = abs(pattern_val - trans_val)
            return max(0, 1 - amount_diff / max(pattern_val, trans_val, 1))
        
        elif key == 'transaction_type':
            return 1.0 if pattern_val == trans_val else 0.0
        
        elif key in ['origin_id', 'destination_id']:
            # Similarité partielle pour les IDs
            return 0.5 if str(trans_val).startswith(str(pattern_val)[:5]) else 0.0
        
        else:
            return 1.0 if pattern_val == trans_val else 0.0

class ImmuneMemory:
    """Système de mémoire immunitaire avec capacité de mutation"""
    
    def __init__(self, max_antibodies: int = 1000, enable_mutations: bool = True):
        self.antibodies: List[DigitalAntibody] = []
        self.max_antibodies = max_antibodies
        self.attack_patterns = {}
        self.mutation_engine = MutationEngine() if enable_mutations else None
        self.mutation_cycles = 0
        
        # Configuration du logging
        self.logger = logging.getLogger(__name__)
    
    def add_antibody(self, transaction: Dict, risk_score: float):
        """Crée un nouvel anticorps et potentiellement des mutants"""
        # Extrait le pattern significatif
        pattern = self._extract_pattern(transaction)
        
        # Vérifie si un anticorps similaire existe déjà
        existing_antibody = self._find_similar_antibody(pattern)
        
        if existing_antibody:
            # Renforce l'anticorps existant
            existing_antibody.risk_score = max(existing_antibody.risk_score, risk_score)
            existing_antibody.affinity = min(1.0, existing_antibody.affinity + 0.1)
        else:
            # Crée un nouvel anticorps
            new_antibody = DigitalAntibody(pattern, risk_score)
            self.antibodies.append(new_antibody)
            
            # 🔄 NOUVEAU : Crée des mutants si le score de risque est élevé
            if risk_score > 0.7 and self.mutation_engine:
                mutants = self.mutation_engine.mutate_antibody(new_antibody)
                for mutant in mutants[:3]:  # Limite à 3 mutants pour éviter l'explosion
                    self.antibodies.append(mutant)
                    self.logger.info(f"🧬 Mutant créé: {mutant.pattern}")
            
            # Gère la limite d'anticorps
            self._manage_memory_size()
    
    def recognize_attack(self, transaction: Dict) -> Tuple[bool, float, List[str]]:
        """
        Reconnaît les patterns d'attaque connus
        Retourne (est_fraude, score_total, types_détectés)
        """
        detected_types = []
        total_score = 0.0
        is_fraud = False
        
        for antibody in self.antibodies:
            recognized, score = antibody.recognize(transaction)
            
            if recognized and score > 0:
                detected_types.append(antibody.signature)
                total_score = max(total_score, score)  # Prend le score le plus élevé
        
        is_fraud = total_score > 0.6  # Seuil de détection
        return is_fraud, total_score, detected_types
    
    def _extract_pattern(self, transaction: Dict) -> Dict:
        """Extrait les caractéristiques significatives pour former un pattern"""
        pattern = {
            'amount': transaction.get('amount', 0),
            'transaction_type': transaction.get('transaction_type', ''),
            'origin_id': str(transaction.get('origin_id', ''))[:8],  # Partie significative
            'destination_id': str(transaction.get('destination_id', ''))[:8]
        }
        
        # Ajoute des métriques dérivées
        if 'amount' in transaction:
            pattern['amount_range'] = self._categorize_amount(transaction['amount'])
        
        return pattern
    
    def _categorize_amount(self, amount: float) -> str:
        """Catégorise le montant pour une reconnaissance plus flexible"""
        if amount < 1000:
            return "low"
        elif amount < 10000:
            return "medium"
        else:
            return "high"
    
    def _find_similar_antibody(self, pattern: Dict) -> Optional[DigitalAntibody]:
        """Trouve un anticorps similaire au pattern"""
        for antibody in self.antibodies:
            similarity = antibody._calculate_similarity(pattern)
            if similarity > 0.8:  # Seuil de similarité élevé
                return antibody
        return None
    
    def periodic_mutation(self):
        """Mutation périodique des anticorps peu performants"""
        if not self.mutation_engine:
            return
        
        self.mutation_cycles += 1
        
        # Mutation tous les 10 cycles ou quand la détection baisse
        if self.mutation_cycles % 10 == 0:
            self._mutate_low_performers()
    
    def _mutate_low_performers(self):
        """Mutte les anticorps avec peu de détections"""
        low_performers = [ab for ab in self.antibodies if ab.detection_count == 0]
        
        for antibody in low_performers[:5]:  # Limite à 5 pour les performances
            mutants = self.mutation_engine.mutate_antibody(antibody)
            
            # Remplace l'anticorps peu performant par le meilleur mutant
            if mutants:
                best_mutant = max(mutants, key=lambda m: m.risk_score)
                self.antibodies.remove(antibody)
                self.antibodies.append(best_mutant)
                
                self.logger.info(f"🔄 Anticorps remplacé par mutant: {best_mutant.pattern}")
    
    def _manage_memory_size(self):
        """Gère la taille de la mémoire avec priorité aux anticorps performants"""
        if len(self.antibodies) > self.max_antibodies:
            # Trie par performance (détections * affinité)
            self.antibodies.sort(key=lambda ab: ab.detection_count * ab.affinity, reverse=True)
            
            # Garde les plus performants
            self.antibodies = self.antibodies[:self.max_antibodies]
    
    def _remove_weakest_antibody(self):
        """Supprime l'anticorps le plus faible (moins utilisé)"""
        if not self.antibodies:
            return
        
        # Trouve l'anticorps avec la plus faible affinité et le moins de détections
        weakest = min(self.antibodies, 
                     key=lambda ab: (ab.affinity, -ab.detection_count))
        self.antibodies.remove(weakest)
    
    def get_memory_stats(self) -> Dict:
        """Retourne les statistiques de la mémoire incluant les mutations"""
        base_stats = {
            'total_antibodies': len(self.antibodies),
            'active_detections': sum(ab.detection_count for ab in self.antibodies),
            'avg_affinity': np.mean([ab.affinity for ab in self.antibodies]) if self.antibodies else 0,
            'recent_antibodies': len([ab for ab in self.antibodies 
                                    if ab.created_at > datetime.now() - timedelta(days=30)])
        }
        
        if self.mutation_engine:
            mutation_stats = self.mutation_engine.get_mutation_stats()
            base_stats['mutations'] = mutation_stats
            base_stats['mutation_cycles'] = self.mutation_cycles
        
        return base_stats

class AdvancedImmuneSystem:
    """Système immunitaire avancé avec réponse automatique"""
    
    def __init__(self, danger_threshold: float = 0.7, enable_mutations: bool = True):
        self.danger_threshold = danger_threshold
        self.immune_memory = ImmuneMemory(enable_mutations=enable_mutations)
        self.tolerance_system = ToleranceSystem()
        self.behavioral_analyzer = BehavioralAnalyzer()
        self.response_system = AutomatedResponseSystem()  # 🆕 SYSTÈME DE RÉPONSE
        self.fraud_count = 0
        self.false_positive_count = 0
        self.behavioral_anomalies_count = 0
        self.avg_probability = 0.0
        self.transaction_history = []
        
        # Configuration du logging
        logging.basicConfig(level=logging.INFO, 
                          format='%(asctime)s - %(levelname)s - %(message)s')
        self.logger = logging.getLogger(__name__)
        
        # Charge les patterns de fraude connus
        self._load_known_fraud_patterns()
    
    def _load_known_fraud_patterns(self):
        """Charge les patterns de fraude connus pour initialiser la mémoire"""
        known_patterns = [
            {
                'amount': 50000,
                'transaction_type': 'international',
                'origin_id': 'NEWACC',
                'destination_id': 'OFFSHORE'
            },
            {
                'amount': 100000,
                'transaction_type': 'crypto',
                'origin_id': 'SUSPECT',
                'destination_id': 'UNKNOWN'
            }
        ]
        
        for pattern in known_patterns:
            self.immune_memory.add_antibody(pattern, risk_score=0.9)
    
    def analyze_transaction(self, transaction_data: Dict) -> Tuple[bool, float, List[str], Dict, Dict]:
        """
        Analyse une transaction avec réponse automatique
        Retourne (est_fraude, probabilité, types_détectés, détails_analyse, réponse_automatique)
        """
        analysis_details = {
            'immune_response': {},
            'tolerance_check': {},
            'behavioral_analysis': {},
            'final_decision': {}
        }
        
        # Étape 1-4: Analyse existante (immunitaire + tolérance + comportemental)
        memory_fraud, memory_score, detected_types = self.immune_memory.recognize_attack(transaction_data)
        should_tolerate, tolerance_score, tolerance_reasons = self.tolerance_system.check_tolerance(transaction_data)
        behavioral_anomaly, behavioral_score, detailed_scores = self.behavioral_analyzer.analyze_behavior(transaction_data)
        behavioral_reasons = self.behavioral_analyzer.get_anomaly_reasons(detailed_scores)
        
        # Remplit les détails d'analyse
        analysis_details['immune_response'] = {
            'fraud_detected': memory_fraud,
            'score': memory_score,
            'patterns': detected_types
        }
        analysis_details['tolerance_check'] = {
            'should_tolerate': should_tolerate,
            'score': tolerance_score,
            'reasons': tolerance_reasons
        }
        analysis_details['behavioral_analysis'] = {
            'anomaly_detected': behavioral_anomaly,
            'global_score': behavioral_score,
            'detailed_scores': detailed_scores,
            'reasons': behavioral_reasons
        }
        
        if behavioral_anomaly:
            self.behavioral_anomalies_count += 1
        
        # Mutation périodique
        self.immune_memory.periodic_mutation()
        
        # Décision finale
        final_score = self._calculate_final_score(
            memory_score, tolerance_score, behavioral_score, 
            memory_fraud, should_tolerate, behavioral_anomaly
        )
        
        is_fraud = self._make_final_decision(
            final_score, memory_fraud, should_tolerate, behavioral_anomaly
        )
        
        # Combinaison des raisons de détection
        all_detected_types = detected_types + tolerance_reasons + behavioral_reasons
        
        # 🆕 ÉTAPE 5: GÉNÉRATION DE RÉPONSE AUTOMATIQUE
        response_plan = self.response_system.generate_response_plan(
            transaction_data, final_score, analysis_details
        )
        
        # 🆕 ÉTAPE 6: EXÉCUTION DE LA RÉPONSE (si fraude détectée)
        response_result = {}
        if is_fraud:
            response_result = self.response_system.execute_response_plan(
                response_plan, transaction_data, self
            )
            
            self.fraud_count += 1
            self.immune_memory.add_antibody(transaction_data, final_score)
        
        # Mise à jour des statistiques
        self._update_statistics(final_score)
        self.transaction_history.append(transaction_data)
        
        analysis_details['final_decision'] = {
            'is_fraud': is_fraud,
            'final_score': final_score,
            'components_used': ['immune', 'tolerance', 'behavioral']
        }
        
        return is_fraud, final_score, all_detected_types, analysis_details, response_result
    
    def _calculate_final_score(self, immune_score: float, tolerance_score: float, 
                             behavioral_score: float, immune_fraud: bool, 
                             should_tolerate: bool, behavioral_anomaly: bool) -> float:
        """Calcule le score final en combinant tous les composants"""
        # Logique de combinaison intelligente
        if immune_fraud and not should_tolerate:
            # Fraude claire détectée
            return max(immune_score, behavioral_score * 0.7)
        elif behavioral_anomaly and not should_tolerate:
            # Anomalie comportementale suspecte
            return max(behavioral_score, immune_score * 0.5)
        elif should_tolerate and not immune_fraud:
            # Transaction probablement légitime
            return min(immune_score, tolerance_score * 0.3)
        else:
            # Cas mixte - moyenne pondérée
            weights = [0.4, 0.3, 0.3]  # immune, behavioral, tolerance
            scores = [immune_score, behavioral_score, 1 - tolerance_score]
            return sum(s * w for s, w in zip(scores, weights))
    
    def _make_final_decision(self, final_score: float, immune_fraud: bool, 
                           should_tolerate: bool, behavioral_anomaly: bool) -> bool:
        """Prend la décision finale basée sur tous les facteurs"""
        # Règles de décision
        if immune_fraud and not should_tolerate:
            return True
        elif behavioral_anomaly and final_score > self.danger_threshold * 0.8:
            return True
        elif final_score > self.danger_threshold:
            return True
        else:
            return False
    
    def _calculate_danger_signals(self, transaction: Dict) -> float:
        """Calcule les signaux de danger basiques"""
        amount = transaction.get('amount', 0)
        trans_type = transaction.get('transaction_type', '')
        
        signals = []
        
        # Signal montant
        if amount > 10000:
            signals.append(0.7)
        elif amount > 50000:
            signals.append(0.9)
        
        # Signal type
        if trans_type in ['international', 'crypto', 'urgent']:
            signals.append(0.6)
        
        return max(signals) if signals else 0.1
    
    def _update_statistics(self, probability: float):
        """Met à jour les statistiques du système"""
        total_transactions = len(self.transaction_history)
        if total_transactions > 0:
            self.avg_probability = ((self.avg_probability * total_transactions) + probability) / (total_transactions + 1)
        else:
            self.avg_probability = probability
    
    def report_false_positive(self, user_id: str, transaction_data: Dict):
        """
        Signale un faux positif pour apprentissage du système de tolérance
        """
        self.false_positive_count += 1
        self.tolerance_system.record_false_positive(user_id, transaction_data)
        
        self.logger.info(f"📝 Faux positif signalé pour {user_id}, système de tolérance mis à jour")
    
    def add_legitimate_pattern(self, user_id: str, transaction_data: Dict):
        """
        Ajoute manuellement un pattern légitime au système de tolérance
        """
        self.tolerance_system.add_legitimate_pattern(user_id, transaction_data)
        
        self.logger.info(f"✅ Pattern légitime ajouté pour {user_id}")
    
    def get_user_behavioral_profile(self, user_id: str) -> Optional[Dict]:
        """🆕 Retourne le profil comportemental d'un utilisateur"""
        return self.behavioral_analyzer.get_user_profile(user_id)
    
    def test_known_frauds(self, test_transactions: List[Dict]) -> Dict:
        """
        Teste la reconnaissance sur des fraudes connues
        """
        results = {
            'total_tests': len(test_transactions),
            'detected_frauds': 0,
            'false_negatives': 0,
            'detection_rate': 0.0
        }
        
        for transaction in test_transactions:
            is_fraud, score, types, analysis_details, response_result = self.analyze_transaction(transaction)
            
            if is_fraud:
                results['detected_frauds'] += 1
                self.logger.info(f"✅ Fraude détectée: {types} (score: {score:.2f})")
            else:
                results['false_negatives'] += 1
                self.logger.warning(f"❌ Fraude non détectée: {transaction}")
        
        results['detection_rate'] = results['detected_frauds'] / results['total_tests']
        return results
    
    def force_mutation(self):
        """Force une cycle de mutation (pour testing)"""
        self.immune_memory.periodic_mutation()
        return {"status": "Mutation forcée exécutée"}
    
    def execute_manual_response(self, transaction_data: Dict, risk_score: float, analysis_details: Dict) -> Dict:
        """🆕 Exécute manuellement une réponse pour une transaction"""
        response_plan = self.response_system.generate_response_plan(
            transaction_data, risk_score, analysis_details
        )
        
        response_result = self.response_system.execute_response_plan(
            response_plan, transaction_data, self
        )
        
        return response_result
    
    def get_system_health(self) -> Dict:
        """Retourne la santé complète du système incluant la réponse automatique"""
        memory_stats = self.immune_memory.get_memory_stats()
        tolerance_stats = self.tolerance_system.get_tolerance_stats()
        behavioral_stats = self.behavioral_analyzer.get_analyzer_stats()
        response_stats = self.response_system.get_response_stats()  # 🆕 STATS RÉPONSE
        
        return {
            'fraud_detections': self.fraud_count,
            'false_positives': self.false_positive_count,
            'behavioral_anomalies': self.behavioral_anomalies_count,
            'avg_detection_score': self.avg_probability,
            'immune_memory': memory_stats,
            'tolerance_system': tolerance_stats,
            'behavioral_analyzer': behavioral_stats,
            'response_system': response_stats,  # 🆕 STATS RÉPONSE
            'system_effectiveness': self._calculate_effectiveness()
        }
    
    def _calculate_effectiveness(self) -> float:
        """Calcule l'efficacité globale du système"""
        total_decisions = self.fraud_count + self.false_positive_count
        if total_decisions == 0:
            return 0.0
        
        # Pénalise les faux positifs plus lourdement
        effectiveness = (self.fraud_count - self.false_positive_count * 2) / max(total_decisions, 1)
        return max(0.0, min(1.0, effectiveness))
    
class BehavioralProfile:
    """Profil comportemental d'un utilisateur avec historique temporel"""
    
    def __init__(self, user_id: str):
        self.user_id = user_id
        self.created_at = datetime.now()
        self.transaction_count = 0
        self.amount_stats = {
            'mean': 0.0,
            'std': 0.0,
            'min': float('inf'),
            'max': 0.0,
            'last_amount': 0.0
        }
        self.temporal_patterns = {
            'hourly_distribution': [0] * 24,  # Transactions par heure
            'weekly_pattern': [0] * 7,        # Transactions par jour de semaine
            'preferred_destinations': {},     # Destinataires fréquents
            'transaction_types': {}           # Types de transaction habituels
        }
        self.velocity_metrics = {
            'transactions_per_day': 0.0,
            'total_volume_7d': 0.0,
            'last_transaction_time': None
        }
        self.anomaly_scores = {
            'amount_anomaly': 0.0,
            'temporal_anomaly': 0.0,
            'velocity_anomaly': 0.0,
            'destination_anomaly': 0.0
        }
    
    def update_profile(self, transaction: Dict):
        """Met à jour le profil avec une nouvelle transaction"""
        amount = transaction.get('amount', 0)
        transaction_type = transaction.get('transaction_type', '')
        destination_id = transaction.get('destination_id', '')
        current_time = datetime.now()
        
        # Mise à jour des statistiques de montant
        self._update_amount_stats(amount)
        
        # Mise à jour des patterns temporels
        self._update_temporal_patterns(current_time)
        
        # Mise à jour des destinations et types
        self._update_preferences(destination_id, transaction_type)
        
        # Mise à jour de la vélocité
        self._update_velocity_metrics(current_time, amount)
        
        self.transaction_count += 1
    
    def _update_amount_stats(self, amount: float):
        """Met à jour les statistiques de montant (moyenne mobile)"""
        old_mean = self.amount_stats['mean']
        old_count = self.transaction_count
        
        # Nouvelle moyenne
        new_mean = (old_mean * old_count + amount) / (old_count + 1)
        
        # Nouvel écart-type (approximation)
        if old_count > 0:
            variance = ((self.amount_stats['std'] ** 2) * old_count + 
                       (amount - old_mean) * (amount - new_mean)) / (old_count + 1)
            new_std = np.sqrt(variance)
        else:
            new_std = 0.0
        
        self.amount_stats.update({
            'mean': new_mean,
            'std': max(new_std, 100),  # Évite std=0
            'min': min(self.amount_stats['min'], amount),
            'max': max(self.amount_stats['max'], amount),
            'last_amount': amount
        })
    
    def _update_temporal_patterns(self, timestamp: datetime):
        """Met à jour les patterns temporels"""
        hour = timestamp.hour
        day_of_week = timestamp.weekday()
        
        # Distribution horaire
        self.temporal_patterns['hourly_distribution'][hour] += 1
        
        # Pattern hebdomadaire
        self.temporal_patterns['weekly_pattern'][day_of_week] += 1
    
    def _update_preferences(self, destination_id: str, transaction_type: str):
        """Met à jour les préférences de destination et type"""
        # Destinations
        if destination_id:
            current_count = self.temporal_patterns['preferred_destinations'].get(destination_id, 0)
            self.temporal_patterns['preferred_destinations'][destination_id] = current_count + 1
        
        # Types de transaction
        if transaction_type:
            current_count = self.temporal_patterns['transaction_types'].get(transaction_type, 0)
            self.temporal_patterns['transaction_types'][transaction_type] = current_count + 1
    
    def _update_velocity_metrics(self, timestamp: datetime, amount: float):
        """Met à jour les métriques de vélocité"""
        # Volume sur 7 jours (simplifié)
        self.velocity_metrics['total_volume_7d'] += amount
        
        # Transactions par jour (moyenne mobile)
        if self.velocity_metrics['last_transaction_time']:
            time_diff = (timestamp - self.velocity_metrics['last_transaction_time']).total_seconds() / 86400  # jours
            if time_diff > 0:
                current_rate = self.velocity_metrics['transactions_per_day']
                new_rate = (current_rate * 0.9) + (1 / time_diff * 0.1)  # Lissage exponentiel
                self.velocity_metrics['transactions_per_day'] = new_rate
        
        self.velocity_metrics['last_transaction_time'] = timestamp
    
    def calculate_anomaly_scores(self, transaction: Dict) -> Dict[str, float]:
        """Calcule les scores d'anomalie pour une nouvelle transaction"""
        amount = transaction.get('amount', 0)
        destination_id = transaction.get('destination_id', '')
        transaction_type = transaction.get('transaction_type', '')
        current_time = datetime.now()
        
        # Anomalie de montant (score Z)
        amount_zscore = abs(amount - self.amount_stats['mean']) / self.amount_stats['std']
        self.anomaly_scores['amount_anomaly'] = min(1.0, amount_zscore / 5)  # Normalisé 0-1
        
        # Anomalie temporelle
        hour = current_time.hour
        total_hourly = sum(self.temporal_patterns['hourly_distribution'])
        if total_hourly > 0:
            hour_prob = self.temporal_patterns['hourly_distribution'][hour] / total_hourly
            self.anomaly_scores['temporal_anomaly'] = 1.0 - hour_prob  # Inverse de la probabilité
        else:
            self.anomaly_scores['temporal_anomaly'] = 0.0
        
        # Anomalie de destination
        total_destinations = sum(self.temporal_patterns['preferred_destinations'].values())
        if destination_id and total_destinations > 0:
            dest_prob = self.temporal_patterns['preferred_destinations'].get(destination_id, 0) / total_destinations
            self.anomaly_scores['destination_anomaly'] = 1.0 - dest_prob
        else:
            self.anomaly_scores['destination_anomaly'] = 0.5  # Valeur par défaut pour nouvelle destination
        
        # Anomalie de vélocité (simplifiée)
        if self.transaction_count > 10:
            expected_daily = self.velocity_metrics['transactions_per_day']
            recent_activity = 1.0  # Simplification
            self.anomaly_scores['velocity_anomaly'] = min(1.0, abs(recent_activity - expected_daily) / max(expected_daily, 1))
        else:
            self.anomaly_scores['velocity_anomaly'] = 0.0
        
        return self.anomaly_scores
    
    def get_behavioral_summary(self) -> Dict:
        """Retourne un résumé du profil comportemental"""
        return {
            'user_id': self.user_id,
            'transaction_count': self.transaction_count,
            'amount_stats': self.amount_stats,
            'preferred_hours': sorted(
                range(24), 
                key=lambda h: self.temporal_patterns['hourly_distribution'][h], 
                reverse=True
            )[:3],
            'top_destinations': dict(sorted(
                self.temporal_patterns['preferred_destinations'].items(),
                key=lambda x: x[1],
                reverse=True
            )[:5]),
            'trust_score': min(1.0, self.transaction_count / 100)  # Score basé sur l'historique
        }
    
class BehavioralAnalyzer:
    """Analyseur comportemental pour détecter les anomalies temporelles"""
    
    def __init__(self, anomaly_threshold: float = 0.8):
        self.anomaly_threshold = anomaly_threshold
        self.user_profiles: Dict[str, BehavioralProfile] = {}
        self.global_anomalies_detected = 0
        self.analyzer_start_time = datetime.now()
    
    def analyze_behavior(self, transaction: Dict) -> Tuple[bool, float, Dict[str, float]]:
        """
        Analyse le comportement pour une transaction
        Retourne (anomalie_détectée, score_global, scores_détaillés)
        """
        user_id = transaction.get('origin_id', 'unknown')
        
        # Crée ou récupère le profil utilisateur
        if user_id not in self.user_profiles:
            self.user_profiles[user_id] = BehavioralProfile(user_id)
        
        profile = self.user_profiles[user_id]
        
        # Calcule les scores d'anomalie
        anomaly_scores = profile.calculate_anomaly_scores(transaction)
        
        # Score global (moyenne pondérée)
        weights = {
            'amount_anomaly': 0.4,
            'temporal_anomaly': 0.3,
            'destination_anomaly': 0.2,
            'velocity_anomaly': 0.1
        }
        
        global_score = sum(anomaly_scores[key] * weights[key] for key in weights)
        
        # Détection d'anomalie
        is_anomaly = global_score > self.anomaly_threshold
        
        # Mise à jour du profil (après analyse)
        profile.update_profile(transaction)
        
        if is_anomaly:
            self.global_anomalies_detected += 1
        
        return is_anomaly, global_score, anomaly_scores
    
    def get_anomaly_reasons(self, anomaly_scores: Dict[str, float]) -> List[str]:
        """Retourne les raisons détaillées d'une anomalie"""
        reasons = []
        threshold = 0.7
        
        if anomaly_scores['amount_anomaly'] > threshold:
            reasons.append("montant_inhabituel")
        if anomaly_scores['temporal_anomaly'] > threshold:
            reasons.append("horaire_atypique")
        if anomaly_scores['destination_anomaly'] > threshold:
            reasons.append("nouveau_destinataire")
        if anomaly_scores['velocity_anomaly'] > threshold:
            reasons.append("activité_suspecte")
        
        return reasons if reasons else ["comportement_normal"]
    
    def get_user_profile(self, user_id: str) -> Optional[Dict]:
        """Retourne le profil comportemental d'un utilisateur"""
        if user_id in self.user_profiles:
            return self.user_profiles[user_id].get_behavioral_summary()
        return None
    
    def get_analyzer_stats(self) -> Dict:
        """Retourne les statistiques de l'analyseur comportemental"""
        active_profiles = len(self.user_profiles)
        total_transactions = sum(profile.transaction_count for profile in self.user_profiles.values())
        
        return {
            'active_user_profiles': active_profiles,
            'total_transactions_analyzed': total_transactions,
            'global_anomalies_detected': self.global_anomalies_detected,
            'anomaly_detection_rate': self.global_anomalies_detected / max(total_transactions, 1),
            'analyzer_uptime_days': (datetime.now() - self.analyzer_start_time).days
        }
    
class AlertLevel:
    """Niveaux d'alerte et actions associées"""
    
    LOW = {
        'level': 'LOW',
        'score_range': (0.5, 0.7),
        'color': '🟡',
        'actions': ['log_only', 'enhanced_monitoring'],
        'required_approval': 'none',
        'response_time': '24h'
    }
    
    MEDIUM = {
        'level': 'MEDIUM',
        'score_range': (0.7, 0.85),
        'color': '🟠',
        'actions': ['delay_transaction', 'request_verification', 'notify_user'],
        'required_approval': 'auto',
        'response_time': '1h'
    }
    
    HIGH = {
        'level': 'HIGH', 
        'score_range': (0.85, 0.95),
        'color': '🔴',
        'actions': ['block_transaction', 'notify_security', 'enhanced_kyc'],
        'required_approval': 'supervisor',
        'response_time': '15min'
    }
    
    CRITICAL = {
        'level': 'CRITICAL',
        'score_range': (0.95, 1.0),
        'color': '💀',
        'actions': ['immediate_block', 'freeze_account', 'alert_authorities'],
        'required_approval': 'immediate',
        'response_time': '5min'
    }
    
    @classmethod
    def get_level(cls, score: float) -> Dict:
        """Retourne le niveau d'alerte pour un score donné"""
        if score >= cls.CRITICAL['score_range'][0]:
            return cls.CRITICAL
        elif score >= cls.HIGH['score_range'][0]:
            return cls.HIGH
        elif score >= cls.MEDIUM['score_range'][0]:
            return cls.MEDIUM
        elif score >= cls.LOW['score_range'][0]:
            return cls.LOW
        else:
            return {
                'level': 'INFO',
                'score_range': (0.0, 0.5),
                'color': '🟢',
                'actions': ['log_only'],
                'required_approval': 'none',
                'response_time': 'none'
            }
        
class ResponseAction:
    """Action de réponse automatisée"""
    
    def __init__(self, action_type: str, parameters: Dict = None):
        self.action_type = action_type
        self.parameters = parameters or {}
        self.executed_at = None
        self.status = 'pending'  # pending, executing, completed, failed
        self.result = None
    
    def execute(self, transaction: Dict, immune_system: 'AdvancedImmuneSystem') -> Dict:
        """Exécute l'action de réponse"""
        self.executed_at = datetime.now()
        self.status = 'executing'
        
        try:
            if self.action_type == 'log_only':
                self.result = self._log_action(transaction, immune_system)
            
            elif self.action_type == 'enhanced_monitoring':
                self.result = self._enhanced_monitoring(transaction, immune_system)
            
            elif self.action_type == 'delay_transaction':
                self.result = self._delay_transaction(transaction, immune_system)
            
            elif self.action_type == 'request_verification':
                self.result = self._request_verification(transaction, immune_system)
            
            elif self.action_type == 'notify_user':
                self.result = self._notify_user(transaction, immune_system)
            
            elif self.action_type == 'block_transaction':
                self.result = self._block_transaction(transaction, immune_system)
            
            elif self.action_type == 'notify_security':
                self.result = self._notify_security(transaction, immune_system)
            
            elif self.action_type == 'enhanced_kyc':
                self.result = self._enhanced_kyc(transaction, immune_system)
            
            elif self.action_type == 'immediate_block':
                self.result = self._immediate_block(transaction, immune_system)
            
            elif self.action_type == 'freeze_account':
                self.result = self._freeze_account(transaction, immune_system)
            
            elif self.action_type == 'alert_authorities':
                self.result = self._alert_authorities(transaction, immune_system)
            
            else:
                self.result = {'error': f'Action inconnue: {self.action_type}'}
                self.status = 'failed'
                return self.result
            
            self.status = 'completed'
            return self.result
            
        except Exception as e:
            self.status = 'failed'
            self.result = {'error': str(e)}
            return self.result
    
    def _log_action(self, transaction: Dict, immune_system: 'AdvancedImmuneSystem') -> Dict:
        """Action: Journalisation seulement"""
        immune_system.logger.info(f"📝 Transaction surveillée: {transaction.get('id')}")
        return {'message': 'Transaction logged for monitoring'}
    
    def _enhanced_monitoring(self, transaction: Dict, immune_system: 'AdvancedImmuneSystem') -> Dict:
        """Action: Surveillance renforcée"""
        user_id = transaction.get('origin_id')
        immune_system.logger.warning(f"👁️ Surveillance renforcée activée pour {user_id}")
        return {
            'message': 'Enhanced monitoring activated',
            'user_id': user_id,
            'duration_hours': 24
        }
    
    def _delay_transaction(self, transaction: Dict, immune_system: 'AdvancedImmuneSystem') -> Dict:
        """Action: Retard de transaction"""
        transaction_id = transaction.get('id', 'unknown')
        immune_system.logger.warning(f"⏸️ Transaction {transaction_id} retardée pour vérification")
        return {
            'message': 'Transaction delayed for verification',
            'transaction_id': transaction_id,
            'delay_minutes': 30
        }
    
    def _request_verification(self, transaction: Dict, immune_system: 'AdvancedImmuneSystem') -> Dict:
        """Action: Demande de vérification"""
        user_id = transaction.get('origin_id')
        immune_system.logger.info(f"📞 Vérification demandée pour {user_id}")
        return {
            'message': 'Verification requested',
            'user_id': user_id,
            'method': 'sms_otp',  # ou 'email', 'call', 'biometric'
            'timeout_minutes': 10
        }
    
    def _notify_user(self, transaction: Dict, immune_system: 'AdvancedImmuneSystem') -> Dict:
        """Action: Notification utilisateur"""
        user_id = transaction.get('origin_id')
        immune_system.logger.info(f"📧 Utilisateur {user_id} notifié de l'activité suspecte")
        return {
            'message': 'User notified of suspicious activity',
            'user_id': user_id,
            'notification_type': 'suspicious_activity'
        }
    
    def _block_transaction(self, transaction: Dict, immune_system: 'AdvancedImmuneSystem') -> Dict:
        """Action: Blocage de transaction"""
        transaction_id = transaction.get('id', 'unknown')
        immune_system.logger.warning(f"🚫 Transaction {transaction_id} BLOQUÉE")
        return {
            'message': 'Transaction blocked',
            'transaction_id': transaction_id,
            'block_reason': 'suspicious_fraud_pattern'
        }
    
    def _notify_security(self, transaction: Dict, immune_system: 'AdvancedImmuneSystem') -> Dict:
        """Action: Notification sécurité"""
        transaction_id = transaction.get('id', 'unknown')
        immune_system.logger.error(f"🚨 ALERTE SÉCURITÉ - Transaction {transaction_id}")
        return {
            'message': 'Security team notified',
            'priority': 'high',
            'channel': 'security_dashboard'
        }
    
    def _enhanced_kyc(self, transaction: Dict, immune_system: 'AdvancedImmuneSystem') -> Dict:
        """Action: KYC renforcé"""
        user_id = transaction.get('origin_id')
        immune_system.logger.warning(f"🆔 KYC renforcé demandé pour {user_id}")
        return {
            'message': 'Enhanced KYC required',
            'user_id': user_id,
            'kyc_level': 'enhanced',
            'documents_required': ['id_card', 'proof_of_address', 'source_of_funds']
        }
    
    def _immediate_block(self, transaction: Dict, immune_system: 'AdvancedImmuneSystem') -> Dict:
        """Action: Blocage immédiat"""
        transaction_id = transaction.get('id', 'unknown')
        immune_system.logger.critical(f"💀 BLOCAGE IMMÉDIAT - Transaction {transaction_id}")
        return {
            'message': 'IMMEDIATE BLOCK - Critical fraud detected',
            'transaction_id': transaction_id,
            'action': 'blocked_immediately',
            'security_level': 'maximum'
        }
    
    def _freeze_account(self, transaction: Dict, immune_system: 'AdvancedImmuneSystem') -> Dict:
        """Action: Gel de compte"""
        user_id = transaction.get('origin_id')
        immune_system.logger.critical(f"❄️ COMPTE GELÉ - {user_id}")
        return {
            'message': 'Account frozen pending investigation',
            'user_id': user_id,
            'freeze_duration': 'indefinite',
            'investigation_required': True
        }
    
    def _alert_authorities(self, transaction: Dict, immune_system: 'AdvancedImmuneSystem') -> Dict:
        """Action: Alerte aux autorités"""
        transaction_id = transaction.get('id', 'unknown')
        amount = transaction.get('amount', 0)
        immune_system.logger.critical(f"🏛️ ALERTE AUTORITÉS - Transaction {transaction_id}")
        
        # Seuil de déclaration (ex: 10 000€)
        report_threshold = 10000
        should_report = amount >= report_threshold
        
        return {
            'message': 'Authorities alerted',
            'transaction_id': transaction_id,
            'amount': amount,
            'report_required': should_report,
            'authorities_notified': should_report
        }
    

class AutomatedResponseSystem:
    """Système de réponse automatique avec workflows gradués"""
    
    def __init__(self):
        self.response_history: List[Dict] = []
        self.active_workflows: Dict[str, Dict] = {}
        self.escalation_rules = self._load_escalation_rules()
        self.response_stats = {
            'total_responses': 0,
            'blocks_prevented': 0,
            'false_positives_handled': 0,
            'successful_escalations': 0
        }
    
    def generate_response_plan(self, transaction: Dict, fraud_score: float, 
                             analysis_details: Dict) -> Dict:
        """Génère un plan de réponse basé sur le score de fraude"""
        alert_level = AlertLevel.get_level(fraud_score)
        actions = []
        
        # Crée les actions basées sur le niveau d'alerte
        for action_type in alert_level['actions']:
            action = ResponseAction(action_type)
            actions.append(action)
        
        # Actions supplémentaires basées sur l'analyse détaillée
        additional_actions = self._get_additional_actions(analysis_details, fraud_score)
        actions.extend(additional_actions)
        
        response_plan = {
            'transaction_id': transaction.get('id', 'unknown'),
            'alert_level': alert_level['level'],
            'risk_score': fraud_score,
            'color': alert_level['color'],
            'actions': actions,
            'required_approval': alert_level['required_approval'],
            'response_time': alert_level['response_time'],
            'generated_at': datetime.now(),
            'workflow_id': f"WF_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{transaction.get('id', 'unknown')}"
        }
        
        return response_plan
    
    def execute_response_plan(self, response_plan: Dict, transaction: Dict,
                            immune_system: 'AdvancedImmuneSystem') -> Dict:
        """Exécute le plan de réponse"""
        workflow_id = response_plan['workflow_id']
        executed_actions = []
        
        immune_system.logger.info(f"🔧 Exécution du workflow {workflow_id} - Niveau: {response_plan['alert_level']}")
        
        # Enregistre le workflow actif
        self.active_workflows[workflow_id] = {
            'started_at': datetime.now(),
            'transaction': transaction,
            'plan': response_plan,
            'status': 'executing'
        }
        
        # Exécute chaque action
        for action in response_plan['actions']:
            action_result = action.execute(transaction, immune_system)
            executed_actions.append({
                'action_type': action.action_type,
                'status': action.status,
                'result': action.result,
                'executed_at': action.executed_at
            })
            
            # Met à jour les statistiques
            self._update_response_stats(action.action_type, action.status)
        
        # Finalise le workflow
        workflow_result = {
            'workflow_id': workflow_id,
            'alert_level': response_plan['alert_level'],
            'risk_score': response_plan['risk_score'],
            'executed_actions': executed_actions,
            'total_actions': len(executed_actions),
            'successful_actions': len([a for a in executed_actions if a['status'] == 'completed']),
            'completion_time': datetime.now()
        }
        
        self.response_history.append(workflow_result)
        self.active_workflows[workflow_id]['status'] = 'completed'
        self.active_workflows[workflow_id]['completed_at'] = datetime.now()
        
        self.response_stats['total_responses'] += 1
        
        immune_system.logger.info(f"✅ Workflow {workflow_id} terminé - {len(executed_actions)} actions exécutées")
        
        return workflow_result
    
    def _get_additional_actions(self, analysis_details: Dict, fraud_score: float) -> List[ResponseAction]:
        """Détermine les actions supplémentaires basées sur l'analyse détaillée"""
        additional_actions = []
        
        # Actions basées sur l'analyse comportementale
        behavioral_analysis = analysis_details.get('behavioral_analysis', {})
        if behavioral_analysis.get('anomaly_detected', False):
            detailed_scores = behavioral_analysis.get('detailed_scores', {})
            
            if detailed_scores.get('temporal_anomaly', 0) > 0.8:
                additional_actions.append(ResponseAction('notify_user'))
            
            if detailed_scores.get('velocity_anomaly', 0) > 0.8:
                additional_actions.append(ResponseAction('enhanced_monitoring'))
        
        # Actions basées sur la tolérance immunitaire
        tolerance_check = analysis_details.get('tolerance_check', {})
        if not tolerance_check.get('should_tolerate', True) and fraud_score > 0.7:
            additional_actions.append(ResponseAction('request_verification'))
        
        return additional_actions
    
    def _update_response_stats(self, action_type: str, status: str):
        """Met à jour les statistiques de réponse"""
        if action_type == 'block_transaction' and status == 'completed':
            self.response_stats['blocks_prevented'] += 1
        elif action_type == 'log_only' and status == 'completed':
            self.response_stats['false_positives_handled'] += 1
    
    def _load_escalation_rules(self) -> Dict:
        """Charge les règles d'escalade"""
        return {
            'repeated_offenses': {
                'threshold': 3,
                'time_window_hours': 24,
                'escalation_action': 'freeze_account'
            },
            'high_amount_rapid_sequence': {
                'threshold_amount': 50000,
                'transactions_count': 5,
                'time_window_minutes': 60,
                'escalation_action': 'immediate_block'
            },
            'geographic_anomaly': {
                'action': 'enhanced_kyc',
                'conditions': ['new_country', 'unusual_timezone']
            }
        }
    
    def get_response_stats(self) -> Dict:
        """Retourne les statistiques du système de réponse"""
        return {
            **self.response_stats,
            'active_workflows': len(self.active_workflows),
            'total_workflows_completed': len(self.response_history),
            'recent_success_rate': self._calculate_success_rate(),
            'average_response_time': self._calculate_avg_response_time()
        }
    
    def _calculate_success_rate(self) -> float:
        """Calcule le taux de succès des workflows récents"""
        if not self.response_history:
            return 0.0
        
        recent_workflows = [w for w in self.response_history 
                          if w['completion_time'] > datetime.now() - timedelta(days=7)]
        
        if not recent_workflows:
            return 0.0
        
        successful = sum(1 for w in recent_workflows 
                        if w['successful_actions'] == w['total_actions'])
        
        return successful / len(recent_workflows)
    
    def _calculate_avg_response_time(self) -> float:
        """Calcule le temps de réponse moyen"""
        if not self.response_history:
            return 0.0
        
        total_time = 0
        count = 0
        
        for workflow_id, workflow in self.active_workflows.items():
            if workflow['status'] == 'completed' and 'completed_at' in workflow:
                time_diff = (workflow['completed_at'] - workflow['started_at']).total_seconds()
                total_time += time_diff
                count += 1
        
        return total_time / count if count > 0 else 0.0
    

# TESTS de reconnaissance sur fraudes connues
if __name__ == "__main__":
    # Initialisation du système
    immune_system = AdvancedImmuneSystem()
    
    # Transactions de test (fraudes connues)
    known_frauds = [
        {
            'amount': 50000,
            'transaction_type': 'international',
            'origin_id': 'NEWACC123',
            'destination_id': 'OFFSHORE456'
        },
        {
            'amount': 100000,
            'transaction_type': 'crypto',
            'origin_id': 'SUSPECT789',
            'destination_id': 'UNKNOWN999'
        },
        {
            'amount': 75000,
            'transaction_type': 'urgent',
            'origin_id': 'NEWUSER111',
            'destination_id': 'SUSPECT222'
        }
    ]

class RegulatoryTCell:
    """Cellule T régulatrice - Supprime les fausses alertes et apprend les patterns légitimes"""
    
    def __init__(self, user_id: str, pattern: Dict, confidence: float = 1.0):
        self.user_id = user_id
        self.pattern = pattern
        self.confidence = confidence
        self.created_at = datetime.now()
        self.successful_approvals = 0
        self.signature = self._generate_signature(pattern)
    
    def _generate_signature(self, pattern: Dict) -> str:
        """Génère une signature unique pour le pattern légitime"""
        pattern_str = json.dumps(pattern, sort_keys=True)
        return hashlib.md5(f"regulatory_{pattern_str}".encode()).hexdigest()
    
    def should_suppress_alert(self, transaction: Dict) -> Tuple[bool, float]:
        """
        Détermine si une alerte devrait être supprimée car la transaction est légitime
        Retourne (supprimer_alerte, niveau_confiance)
        """
        similarity = self._calculate_similarity(transaction)
        
        # Seuil plus bas que les anticorps pour être plus permissif
        should_suppress = similarity > 0.6 and self.confidence > 0.7
        
        if should_suppress:
            self.successful_approvals += 1
            # Augmente la confiance avec les approbations réussies
            self.confidence = min(1.0, self.confidence + 0.02)
        
        return should_suppress, similarity * self.confidence
    
    def _calculate_similarity(self, transaction: Dict) -> float:
        """Calcule la similarité avec le pattern légitime"""
        scores = []
        
        for key, pattern_value in self.pattern.items():
            if key in transaction:
                trans_value = transaction[key]
                
                if key == 'amount':
                    # Plus permissif sur les montants
                    amount_diff = abs(pattern_value - trans_value)
                    score = max(0, 1 - amount_diff / max(pattern_value, trans_value, 1) * 0.5)
                elif key == 'transaction_type':
                    score = 1.0 if pattern_value == trans_value else 0.3  # Même partiellement différent
                else:
                    score = 1.0 if str(pattern_value) == str(trans_value) else 0.0
                
                scores.append(score)
        
        return np.mean(scores) if scores else 0.0
    
    class ToleranceSystem:
        """Système de tolérance immunitaire pour gérer les faux positifs"""
    
    def __init__(self, max_regulatory_cells: int = 500):
        self.regulatory_cells: List[RegulatoryTCell] = []
        self.max_regulatory_cells = max_regulatory_cells
        self.false_positives_count = 0
        self.suppressed_alerts_count = 0
        self.trusted_users: Dict[str, float] = {}  # user_id -> trust_score
    
    def add_legitimate_pattern(self, user_id: str, transaction: Dict, initial_confidence: float = 0.8):
        """Ajoute un pattern de transaction légitime pour un utilisateur"""
        pattern = self._extract_legitimate_pattern(transaction)
        
        # Vérifie si un pattern similaire existe déjà
        existing_cell = self._find_similar_regulatory_cell(user_id, pattern)
        
        if existing_cell:
            # Renforce la cellule existante
            existing_cell.confidence = min(1.0, existing_cell.confidence + 0.1)
            existing_cell.successful_approvals += 1
        else:
            # Crée une nouvelle cellule régulatrice
            new_cell = RegulatoryTCell(user_id, pattern, initial_confidence)
            self.regulatory_cells.append(new_cell)
            
            # Gère la limite de cellules
            if len(self.regulatory_cells) > self.max_regulatory_cells:
                self._remove_weakest_regulatory_cell()
    
    def check_tolerance(self, transaction: Dict) -> Tuple[bool, float, List[str]]:
        """
        Vérifie si la transaction devrait être tolérée (non bloquée)
        Retourne (tolérée, score_confiance, raisons)
        """
        user_id = transaction.get('origin_id', 'unknown')
        suppression_reasons = []
        max_suppression_score = 0.0
        should_suppress = False
        
        # Vérifie les cellules régulatrices spécifiques à l'utilisateur
        user_cells = [cell for cell in self.regulatory_cells if cell.user_id == user_id]
        
        for cell in user_cells:
            suppress, score = cell.should_suppress_alert(transaction)
            if suppress and score > max_suppression_score:
                should_suppress = True
                max_suppression_score = score
                suppression_reasons.append(f"pattern_legitime_{len(suppression_reasons)}")
        
        # Vérifie la confiance générale de l'utilisateur
        user_trust = self.trusted_users.get(user_id, 0.0)
        if user_trust > 0.8 and not should_suppress:
            should_suppress = True
            max_suppression_score = max(max_suppression_score, user_trust)
            suppression_reasons.append("utilisateur_de_confiance")
        
        if should_suppress:
            self.suppressed_alerts_count += 1
        
        return should_suppress, max_suppression_score, suppression_reasons
    
    def record_false_positive(self, user_id: str, transaction: Dict):
        """Enregistre un faux positif pour apprentissage futur"""
        self.false_positives_count += 1
        
        # Ajoute le pattern comme légitime
        self.add_legitimate_pattern(user_id, transaction, initial_confidence=0.9)
        
        # Augmente le score de confiance de l'utilisateur
        current_trust = self.trusted_users.get(user_id, 0.0)
        self.trusted_users[user_id] = min(1.0, current_trust + 0.1)
        
        logging.info(f"⚖️ Faux positif enregistré pour {user_id}, confiance augmentée")
    
    def _extract_legitimate_pattern(self, transaction: Dict) -> Dict:
        """Extrait les caractéristiques d'une transaction légitime"""
        return {
            'amount': transaction.get('amount', 0),
            'transaction_type': transaction.get('transaction_type', ''),
            'destination_id': transaction.get('destination_id', ''),
            'time_of_day': datetime.now().hour,  # Apprentissage temporel basique
            'amount_range': self._categorize_amount(transaction.get('amount', 0))
        }
    
    def _categorize_amount(self, amount: float) -> str:
        """Catégorise le montant pour l'apprentissage"""
        if amount < 1000:
            return "small"
        elif amount < 10000:
            return "medium"
        else:
            return "large"
    
    def _find_similar_regulatory_cell(self, user_id: str, pattern: Dict) -> Optional[RegulatoryTCell]:
        """Trouve une cellule régulatrice similaire"""
        user_cells = [cell for cell in self.regulatory_cells if cell.user_id == user_id]
        
        for cell in user_cells:
            similarity = cell._calculate_similarity(pattern)
            if similarity > 0.8:
                return cell
        return None
    
    def _remove_weakest_regulatory_cell(self):
        """Supprime la cellule régulatrice la moins efficace"""
        if not self.regulatory_cells:
            return
        
        # Trouve la cellule avec la plus faible confiance et le moins d'approbations
        weakest = min(self.regulatory_cells, 
                     key=lambda cell: (cell.confidence, -cell.successful_approvals))
        self.regulatory_cells.remove(weakest)
    
    def get_tolerance_stats(self) -> Dict:
        """Retourne les statistiques du système de tolérance"""
        return {
            'total_regulatory_cells': len(self.regulatory_cells),
            'false_positives_prevented': self.suppressed_alerts_count,
            'total_false_positives': self.false_positives_count,
            'trusted_users_count': len([uid for uid, score in self.trusted_users.items() if score > 0.7]),
            'avg_confidence': np.mean([cell.confidence for cell in self.regulatory_cells]) if self.regulatory_cells else 0
        }
    
class ToleranceSystem:
    def __init__(self):
        self.trusted_users = {}
        self.regulatory_cells = []
    
    def get_tolerance_stats(self):
        return {
            "trusted_users_count": len(self.trusted_users),
            "regulatory_cells_count": len(self.regulatory_cells)
        }
    
class RegulatoryTCell:
    def __init__(self, pattern, user_id):
        self.pattern = pattern
        self.user_id = user_id
        self.created_at = datetime.now()
    
    # Test de reconnaissance
    print("🧪 TEST DE RECONNAISSANCE SUR FRAUDES CONNUES")
    print("=" * 50)
    
    #results = immune_system.test_known_frauds(known_frauds)
    
    #print(f"Fraudes détectées: {results['detected_frauds']}/{results['total_tests']}")
    #print(f"Taux de détection: {results['detection_rate']:.1%}")
    #print(f"Faux négatifs: {results['false_negatives']}")
    
    # Santé du système
    #health = immune_system.get_system_health()
    #print(f"\n🏥 SANTÉ DU SYSTÈME IMMUNITAIRE:")
    #print(f"Anticorps actifs: {health['immune_memory']['total_antibodies']}")
    #print(f"Affinité moyenne: {health['immune_memory']['avg_affinity']:.2f}")
    #print(f"Effectivité du système: {health['system_effectiveness']:.1%}")