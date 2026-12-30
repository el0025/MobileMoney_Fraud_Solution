import os

bind = "0.0.0.0:5000"
workers = int(os.getenv("GUNICORN_WORKERS", "4"))
worker_class = "gthread"
threads = int(os.getenv("GUNICORN_THREADS", "4"))
timeout = 120
# Les accès sont journalisés en JSON par l'application Flask.
accesslog = None
errorlog = "-"
