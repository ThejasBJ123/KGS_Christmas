"""Gunicorn production configuration tuned for Render (512MB RAM / fast port bind)."""
import os

bind = f"0.0.0.0:{os.environ.get('PORT', '10000')}"
workers = 1
threads = 4
timeout = 120
graceful_timeout = 30
keepalive = 5
max_requests = 1000
max_requests_jitter = 100

if os.path.isdir("/dev/shm"):
    worker_tmp_dir = "/dev/shm"
