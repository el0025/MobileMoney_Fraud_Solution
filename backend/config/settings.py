# backend/config/settings.py

# ==============================
# SEUILS DE DÉTECTION FRAUDE
# ==============================

FRAUD_THRESHOLD = 0.35

THRESHOLDS = {
    "random_forest": 0.30,
    "xgboost": 0.32,
    "lightgbm": 0.30
}

# ==============================
# CONFIGURATION RÉGIONALE
# ==============================

REGIONAL_CONFIG = {
    'west_africa': {
        'currency': 'XOF',
        'high_risk_threshold': 500000,
        'medium_risk_threshold': 100000,
        'business_hours': [8, 20],
        'max_micro_transactions': 10
    },
    'east_africa': {
        'currency': 'KES',
        'high_risk_threshold': 100000,
        'medium_risk_threshold': 50000,
        'business_hours': [7, 19],
        'max_micro_transactions': 15
    }
}

def get_regional_config(country_code='SN'):
    west_africa_codes = ['SN', 'CI', 'ML', 'BF', 'NE', 'TG', 'BJ', 'GN']
    if country_code in west_africa_codes:
        return REGIONAL_CONFIG['west_africa']
    return REGIONAL_CONFIG['east_africa']
