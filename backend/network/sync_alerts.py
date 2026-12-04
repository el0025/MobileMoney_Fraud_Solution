import requests

def share_alert(alert_data):
    peers = ["http://localhost:6000", "http://localhost:7000"]  # Autres noeuds
    for peer in peers:
        try:
            requests.post(f"{peer}/receive_alert", json=alert_data, timeout=3)
            print(f"✅ Alerte envoyée à {peer}")
        except:
            print(f"⚠️ {peer} non disponible")
