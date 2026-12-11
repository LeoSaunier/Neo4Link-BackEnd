import uuid
from datetime import datetime, timezone

from fastapi import APIRouter
from pymongo.errors import PyMongoError

from databases import db_state, hash_password
from schemas import CommentCreate
from repositories.mongo_repo import MongoRepository

from pathlib import Path
from fastapi import File, Form, HTTPException, UploadFile

router = APIRouter(prefix="/posts", tags=["Posts"])

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# mime_type autorisé -> extension du fichier stocké
ALLOWED_MIME_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "video/mp4": ".mp4",
    "video/webm": ".webm",
}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 Mo


async def save_upload(file: UploadFile) -> dict:
    """Écrit le fichier sur disque sous un nom UUID et renvoie l'entrée 'media'."""
    ext = ALLOWED_MIME_TYPES.get(file.content_type)
    if ext is None:
        raise HTTPException(
            status_code=415,
            detail=f"Type de fichier non supporté : {file.content_type}",
        )

    stored_name = f"{uuid.uuid4().hex}{ext}"
    dest = UPLOAD_DIR / stored_name

    size = 0
    try:
        with dest.open("wb") as out:
            while chunk := await file.read(1024 * 1024):  # lecture par blocs de 1 Mo
                size += len(chunk)
                if size > MAX_FILE_SIZE:
                    raise HTTPException(status_code=413, detail="Fichier trop volumineux")
                out.write(chunk)
    except HTTPException:
        dest.unlink(missing_ok=True)
        raise

    return {
        "url": f"/uploads/{stored_name}",
        "type": file.content_type.split("/")[0],  # "image" ou "video"
        "mime_type": file.content_type,
        "filename": Path(file.filename or stored_name).name,
    }

@router.post("", status_code=200)
async def create_post(
    author_id: str = Form(...),
    text: str = Form(...),
    tags: list[str] = Form(default=[]),
    files: list[UploadFile] = File(default=[]),
):
    mongo = MongoRepository(db_state["mongo"])

    # 1. Récupérer les informations de l'utilisateur
    author = await mongo.find_user_profile(author_id)
    if author is None:
        raise HTTPException(
            status_code=404,
            detail=f"Auteur '{author_id}' introuvable",
        )

    media = []
    try:
        # 2. Stockage physique des fichiers + construction du tableau media
        for f in files:
            if f.filename:  # ignore les champs fichier vides (ex. Swagger UI)
                media.append(await save_upload(f))

        post = {
            "_id": f"p_{uuid.uuid4().hex[:8]}",
            "author_id": author_id,
            "author_snapshot": {
                "username": author.get("username"),
                "full_name": author.get("profile").get("full_name"),
            },
            "content": {"text": text},
            "media": media,
            "tags": tags,
            "likes": [],
            "comments": [],
            "created_at": datetime.now(timezone.utc),
        }

        # 3. Insertion dans MongoDB (Neo4j non sollicité)
        await mongo.create_post(post)
    except Exception:
        # Évite de laisser des fichiers orphelins si une étape échoue
        for m in media:
            (UPLOAD_DIR / Path(m["url"]).name).unlink(missing_ok=True)
        raise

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

        like_post = await mongo.like_post(post_id, user_id)
        return {"post_id" : post_id, "action" : like_post}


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
        "author_snapshot": {
            "username": user.get("username"),
            "full_name": user.get("profile", {}).get("full_name"),
        },
        "text": body.text,
        "created_at": datetime.now(timezone.utc),
    }

    # 3. $addToSet dans le tableau comments du post
    added = await mongo.add_comment(post_id, comment)
    if not added:
        raise HTTPException(
            status_code=404,
            detail=f"Post '{post_id}' introuvable",
        )

    return comment