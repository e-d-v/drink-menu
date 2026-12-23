"""WSGI entry point for cPanel Python Application hosting.

Configure the cPanel Python Application with:
  - Application startup file: wsgi.py
  - Application entry point:  application
"""
from a2wsgi import ASGIMiddleware
from app import app

application = ASGIMiddleware(app)
