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

router = APIRouter(prefix="/users", tags=["Utilisateurs"])

# Partie MongoDB
@router.get("", status_code=200)
async def get_users(limit : int = 50):
    mongo = MongoRepository(db_state["mongo"])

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
        user = await mongo.find_user_profile(user_id)
    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Service temporairement indisponible",
        )

    if user is None:
        raise HTTPException(status_code=404, detail="Utilisateur introuvable")

    return user

# Partie MongoDB + Neo4J

@router.post("/{user_id}/follow/{target_user_id}", status_code=200)
async def follow_user(user_id: str, target_user_id: str):
    mongo = MongoRepository(db_state["mongo"])
    neo4j = Neo4jRepository(db_state["neo4j"])

    try:
        # Vérifier si les deux utilisateurs existent dans MongoDB
        user = await mongo.find_user_profile(user_id)
        target_user = await mongo.find_user_profile(target_user_id)

        if user is None or target_user is None:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")

        # Créer la relation de suivi dans Neo4J
        await neo4j.create_follow_relationship(user_id, target_user_id)
        await mongo.follower_count_modification(target_user_id, 1)
        await mongo.following_count_modification(user_id, 1)

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Service temporairement indisponible",
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Erreur interne du serveur: {str(e)}",
        )

    return {"status": f"following", "follower": f"{user_id}", "following": f"{target_user_id}"}

@router.delete("/{user_id}/follow/{target_user_id}", status_code=200)
async def unfollow_user(user_id: str, target_user_id: str):
    mongo = MongoRepository(db_state["mongo"])
    neo4j = Neo4jRepository(db_state["neo4j"])

    try:
        # Vérifier si les deux utilisateurs existent dans MongoDB
        user = await mongo.find_user_profile(user_id)
        target_user = await mongo.find_user_profile(target_user_id)

        if user is None or target_user is None:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")

        # Supprimer la relation de suivi dans Neo4J
        await neo4j.delete_follow_relationship(user_id, target_user_id)
        await mongo.follower_count_modification(target_user_id, -1)
        await mongo.following_count_modification(user_id, -1)

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Service temporairement indisponible",
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Erreur interne du serveur: {str(e)}",
        )

    return {"status": f"unfollowed", "follower": f"{user_id}", "unfollowed": f"{target_user_id}"}

@router.get("/{user_id}/followers", status_code=200)
async def get_followers(user_id: str):
    mongo = MongoRepository(db_state["mongo"])
    neo4j = Neo4jRepository(db_state["neo4j"])

    try:
        # Vérifier si l'utilisateur existe dans MongoDB
        user = await mongo.find_user_profile(user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")

        # Récupérer les followers depuis Neo4J
        followers = await neo4j.get_followers(user_id)

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Service temporairement indisponible",
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Erreur interne du serveur: {str(e)}",
        )

    return {"user_id": user_id, "followers": followers}

@router.get("/{user_id}/following", status_code=200)
async def get_following(user_id: str):
    mongo = MongoRepository(db_state["mongo"])
    neo4j = Neo4jRepository(db_state["neo4j"])

    try:
        # Vérifier si l'utilisateur existe dans MongoDB
        user = await mongo.find_user_profile(user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")

        # Récupérer les utilisateurs suivis depuis Neo4J
        following = await neo4j.get_following(user_id)
        print(f"Following for user {user_id}: {following}")

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Service temporairement indisponible",
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Erreur interne du serveur: {str(e)}",
        )

    return {"user_id": user_id, "following": following}

@router.get("/{user_id}/suggestions", status_code=200)
async def get_suggested_users(user_id: str):
    mongo = MongoRepository(db_state["mongo"])
    neo4j = Neo4jRepository(db_state["neo4j"])

    try:
        # Vérifier si l'utilisateur existe dans MongoDB
        user = await mongo.find_user_profile(user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")

        # Récupérer les suggestions d'utilisateurs depuis Neo4J (max 5)
        suggestions = await neo4j.get_suggested_users(user_id)
        print(f"Suggestions pour l'utilisateur {user_id}: {suggestions}")

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Service temporairement indisponible",
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Erreur interne du serveur: {str(e)}",
        )

    return {"user_id": user_id, "suggestions": suggestions}


@router.get("/{user_id}/feed", status_code=200)
async def get_user_feed(user_id: str):
    mongo = MongoRepository(db_state["mongo"])
    neo4j = Neo4jRepository(db_state["neo4j"])

    try:
        user = await mongo.find_user_profile(user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")

        graph = await neo4j.get_feed_graph(user_id)
        following_ids = graph["following_ids"]
        suggested_ids = graph["suggested_ids"]

        feed = await mongo.find_feed_posts(following_ids)
        friend_suggestions = await mongo.find_users_by_ids(suggested_ids)

    except HTTPException:
        raise
    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Service temporairement indisponible",
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Erreur interne du serveur: {str(e)}",
        )

    return {
        "user_id": user_id,
        "feed": feed,
        "friend_suggestions": friend_suggestions,
    }