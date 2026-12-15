import numpy as np
import logging
from datetime import datetime

class AdaptiveVotingSystem:
    def __init__(self):
        self.performance_history = {
            'random_forest': [],
            'xgboost': [], 
            'lightgbm': []
        }
        self.weights = {
            'random_forest': 1.0,
            'xgboost': 1.0,
            'lightgbm': 1.0
        }
        logging.info("✅ Système de voting adaptatif initialisé")

    def update_weights(self, true_labels, model_predictions):
        """Met à jour les poids basé sur performance récente"""
        for model_name in self.weights.keys():
            if model_name in model_predictions and len(model_predictions[model_name]) > 10:
                # Calcul accuracy récente (50 dernières prédictions)
                recent_true = true_labels[-50:]
                recent_pred = model_predictions[model_name][-50:]
                
                if len(recent_true) > 0:
                    accuracy = np.mean(np.array(recent_true) == np.array(recent_pred))
                    self.performance_history[model_name].append(accuracy)
                    
                    # Garder historique récent
                    if len(self.performance_history[model_name]) > 20:
                        self.performance_history[model_name].pop(0)
                    
                    # Nouveau poids = performance récente
                    if self.performance_history[model_name]:
                        self.weights[model_name] = np.mean(self.performance_history[model_name][-10:])
                        
                    logging.info(f"🔄 {model_name} weight updated: {self.weights[model_name]:.3f}")

    def get_weighted_prediction(self, predictions_dict):
        """Prédiction pondérée par les performances"""
        total_weight = 0
        weighted_sum = 0
        
        for model_name, prediction_data in predictions_dict.items():
            if model_name in self.weights:
                weight = self.weights[model_name]
                probability = prediction_data.get('probability', 0)
                
                weighted_sum += probability * weight
                total_weight += weight
        
        return weighted_sum / total_weight if total_weight > 0 else 0.5

    def get_status(self):
        return {
            'weights': self.weights.copy(),
            'performance_samples': {k: len(v) for k, v in self.performance_history.items()}
        }