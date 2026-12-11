import os
from contextlib import asynccontextmanager
import bcrypt
from fastapi import FastAPI
from pymongo import AsyncMongoClient
from neo4j import AsyncGraphDatabase
from dotenv import load_dotenv

from seed import seed_databases

env_path = os.path.join(os.path.dirname(__file__), ".env")
load_dotenv(env_path)  # Charge les variables d'environnement depuis le fichier .env


db_state = {}


MONGO_URI = os.getenv("MONGO_URI")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "social_network")
NEO4J_URI = os.getenv("NEO4J_URI")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password123")

SEED_DEMO_DATA = os.getenv("SEED_DEMO_DATA", "false").lower() == "true" # Modifier cette valeur pour recréer la base ou non à chaque démarrage

def hash_password(plain_password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")

@asynccontextmanager
async def lifespan(app: FastAPI):
    mongo_client = AsyncMongoClient(MONGO_URI, tz_aware=True)
    neo4j_driver = AsyncGraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    try:
        await mongo_client.admin.command("ping")
        await neo4j_driver.verify_connectivity()

        db = mongo_client[MONGO_DB_NAME]
        await db["users"].create_index("username", unique=True)
        await db["users"].create_index("email", unique=True)
        await db["posts"].create_index([("author_id", 1), ("created_at", -1)])
        async with neo4j_driver.session() as session:
            await session.run(
                "CREATE CONSTRAINT user_id IF NOT EXISTS "
                "FOR (u:User) REQUIRE u.id IS UNIQUE"
            )

        if SEED_DEMO_DATA:
            await seed_databases(db, neo4j_driver)

        db_state["mongo"] = db
        db_state["neo4j"] = neo4j_driver

        yield

    finally:
        await mongo_client.close()
        await neo4j_driver.close()