import asyncio
import datetime
import os
import uuid
import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException, Query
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

@router.post("/{user_id}/follow/{target_id}", status_code=200)
async def follow_user(user_id: str, target_id: str):
    mongo = MongoRepository(db_state["mongo"])
    neo4j = Neo4jRepository(db_state["neo4j"])

    try:
        # Vérifier si les deux utilisateurs existent dans MongoDB
        user = await mongo.find_user_profile(user_id)
        target_user = await mongo.find_user_profile(target_id)

        if user is None or target_user is None:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")

        # Créer la relation de suivi dans Neo4J
        await neo4j.create_follow_relationship(user_id, target_id)
        await mongo.follower_count_modification(target_id, 1)
        await mongo.following_count_modification(user_id, 1)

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

    return {"status": "following", "follower": user_id, "target": target_id}

@router.delete("/{user_id}/follow/{target_id}", status_code=200)
async def unfollow_user(user_id: str, target_id: str):
    mongo = MongoRepository(db_state["mongo"])
    neo4j = Neo4jRepository(db_state["neo4j"])

    try:
        # Vérifier si les deux utilisateurs existent dans MongoDB
        user = await mongo.find_user_profile(user_id)
        target_user = await mongo.find_user_profile(target_id)

        if user is None or target_user is None:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")

        # Supprimer la relation de suivi dans Neo4J
        await neo4j.delete_follow_relationship(user_id, target_id)
        await mongo.follower_count_modification(target_id, -1)
        await mongo.following_count_modification(user_id, -1)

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

    return {"status": "unfollowed", "follower": user_id, "target": target_id}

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
        follower_records = await neo4j.get_followers(user_id)
        follower_ids = [record["follower_id"] for record in follower_records]
        followers = await mongo.find_users_by_ids(follower_ids)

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
        following_records = await neo4j.get_following(user_id)
        following_ids = [record["following_id"] for record in following_records]
        following = await mongo.find_users_by_ids(following_ids)
        print(f"Following for user {user_id}: {following}")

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
        suggestion_records = await neo4j.get_suggested_users(user_id)
        suggestion_ids = [record["suggested_id"] for record in suggestion_records]
        suggestions = await mongo.find_users_by_ids(suggestion_ids)
        print(f"Suggestions pour l'utilisateur {user_id}: {suggestions}")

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

    return {"user_id": user_id, "suggestions": suggestions}


@router.get("/{user_id}/feed", status_code=200)
async def get_user_feed(
    user_id: str,
    limit: int = Query(default=50, ge=1),
    tag: str | None = None,
):
    mongo = MongoRepository(db_state["mongo"])
    neo4j = Neo4jRepository(db_state["neo4j"])

    try:
        user = await mongo.find_user_profile(user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")

        graph = await neo4j.get_feed_graph(user_id)
        following_ids = graph["following_ids"]
        suggested_ids = graph["suggested_ids"]

        tag_filter = tag.strip().lstrip("#").strip() if tag else None
        feed = await mongo.find_feed_posts(
            following_ids,
            limit=limit,
            tag=tag_filter or None,
        )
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


@router.get("/{user_id}/posts", status_code=200)
async def get_user_posts(user_id: str, limit: int = Query(default=50, ge=1)):
    mongo = MongoRepository(db_state["mongo"])

    try:
        if await mongo.find_user_profile(user_id) is None:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")

        return await mongo.find_feed_posts([user_id], limit=limit)
    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Service temporairement indisponible",
        )