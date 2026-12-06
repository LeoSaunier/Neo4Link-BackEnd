
import asyncio
import os
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from pymongo.errors import DuplicateKeyError, PyMongoError

from databases import db_state, hash_password
from schemas import CommentCreate, PostCreate
from repositories.mongo_repo import MongoRepository


router = APIRouter(prefix="/posts", tags=["Posts"])

@router.post("", status_code=200)
async def create_post(payload: PostCreate):
    mongo = MongoRepository(db_state["mongo"])

    # 1. Récupérer les informations de l'utilisateur
    author = await mongo.find_user_profile(payload.author_id)
    if author is None:
        raise HTTPException(
            status_code=404,
            detail=f"Auteur '{payload.author_id}' introuvable",
        )

    # 2. Construire le contenu à insérer / le document à renvoyer
    post = {
        "_id": f"p_{uuid.uuid4().hex[:8]}",
        "author_id": payload.author_id,
        "author_snapshot": {
            "username": author.get("username"),
            "full_name": author.get("profile").get("full_name"),
        },
        "content": payload.text,
        "media": [
            {
                "url": "/uploads/c4d5e6f7.png",
                "type": "image",
                "mime_type": "image/png",
                "filename": "architecture.png"
            }
        ],
        "tags": payload.tags,
        "likes": [],
        "comments": [],
        "created_at": datetime.now(timezone.utc),
    }

    # 3. Insertion dans MongoDB
    await mongo.create_post(post)

    return post


@router.get("/{post_id}", status_code=200)
async def get_post(post_id: str):
    mongo = MongoRepository(db_state["mongo"])

    try:
        post = await mongo.find_post(post_id)
        if post is None:
            raise HTTPException(status_code=404, detail="Post introuvable")


    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Service temporairement indisponible",
        )
    return post

@router.delete("/{post_id}", status_code=200)
async def delete_post(post_id: str):
    mongo = MongoRepository(db_state["mongo"])

    try:
        deleted = await mongo.delete_post(post_id)

    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Service temporairement indisponible",
        )

    if not deleted:
        raise HTTPException(status_code=404, detail="Post introuvable")

    return {"message": "Post supprimé avec succès", "post_id": post_id}


@router.post("/{post_id}/like/{user_id}", status_code=200)
async def user_like_post(post_id: str, user_id: str):
    mongo = MongoRepository(db_state["mongo"])

    try:
        # TODO : Déterminer si on met la vérification de l'existence du user/post ici ou dans mongo_repo.like_post()
        user = await mongo.find_user_profile(user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")

        post = await mongo.find_post(post_id)
        if post is None:
            raise HTTPException(status_code=404, detail="Post introuvable")

        return await mongo.like_post(post_id, user_id)


    except PyMongoError:
        raise HTTPException(
            status_code=503,
            detail="Service temporairement indisponible",
        )

@router.post("/{post_id}/comments", status_code=201)
async def add_comment(post_id: str, body: CommentCreate):
    mongo = MongoRepository(db_state["mongo"])

    # 1. Vérifier que l'auteur du commentaire existe
    user = await mongo.find_user_profile(body.user_id)
    if user is None:
        raise HTTPException(
            status_code=404,
            detail=f"Utilisateur '{body.user_id}' introuvable",
        )

    # 2. Construire le commentaire
    comment = {
        "comment_id": f"c_{uuid.uuid4().hex[:8]}",
        "user_id": body.user_id,
        "text": body.text,
        # TODO : Ajouter un created_at ?
    }

    # 3. $addToSet dans le tableau comments du post
    added = await mongo.add_comment(post_id, comment)
    if not added:
        raise HTTPException(
            status_code=404,
            detail=f"Post '{post_id}' introuvable",
        )

    return comment