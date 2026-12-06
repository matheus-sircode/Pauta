"""Atalho para rodar o Pauta no seu computador: python run.py"""
import os

# Chave só para desenvolvimento local. Em produção (Render), defina a SECRET_KEY de verdade.
os.environ.setdefault("SECRET_KEY", "chave-local-de-desenvolvimento")

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
