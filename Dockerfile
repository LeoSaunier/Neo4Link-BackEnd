FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MONGO_DB_NAME=social_network \
    NEO4J_USER=neo4j \
    SEED_DEMO_DATA=true \
    JWT_ALGORITHM=HS256 \
    JWT_EXPIRE_HOURS=24 \
    CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://localhost

WORKDIR /app

# Installation des dépendances depuis la racine
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copie du code du dossier backend dans /app/backend
COPY ./backend /app/backend

# On se place dans /app/backend pour préserver la résolution des imports locaux
WORKDIR /app/backend

EXPOSE 8000

# Fournir MONGO_URI, NEO4J_URI, NEO4J_PASSWORD et JWT_SECRET au lancement.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]