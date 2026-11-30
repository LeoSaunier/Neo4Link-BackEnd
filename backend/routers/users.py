import asyncio
import datetime
import os
import uuid
import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException
from pymongo.errors import DuplicateKeyError, PyMongoError

from databases import db_state, hash_password
from schemas import RegisterRequest, LoginRequest
from repositories.mongo_repo import MongoRepository
from repositories.neo4j_repo import Neo4jRepository

router = APIRouter(prefix="/users", tags=["Authentification"])

@router.get("", status_code=200)
async def get_users(limit : int = 50):
    mongo = MongoRepository(db_state["mongo"])

    # 1. Récupération de l'utilisateur
    try:
        return await mongo.find_users(limit=limit)

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Service temporairement indisponible",
        )

@router.get("/{user_id}", status_code=200)
async def get_user(user_id: str):
    mongo = MongoRepository(db_state["mongo"])

    try:
        print(user_id)
        user = await mongo.find_user_profile(user_id)
    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Service temporairement indisponible",
        )

    if user is None:
        raise HTTPException(status_code=404, detail="Utilisateur introuvable")

    return user