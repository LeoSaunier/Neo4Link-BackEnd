from datetime import datetime, timezone
import re
import uuid
from pymongo.errors import DuplicateKeyError
from pymongo import AsyncMongoClient


class MongoRepository:
    def __init__(self, db):
        self.users = db["users"]
        self.posts = db["posts"]

    async def create_user(
        self,
        user_id: str,
        username: str,
        email: str,
        password_hash: str,
        full_name: str,
        bio: str,
    ):
        doc = {
            "_id": user_id,
            "username": username,
            "email": email,
            "password_hash": password_hash,
            "profile": {
                "full_name": full_name,
                "bio": bio,
            },
            "stats": {"followers_count": 0, "following_count": 0},
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await self.users.insert_one(doc)

        # On retire le hash avant de renvoyer le document à l'API
        public_doc = {k: v for k, v in doc.items() if k != "password_hash"}
        return public_doc

    async def delete_user(self, user_id: str):
        """Utilisé uniquement pour le rollback si Neo4j échoue lors du register."""
        await self.users.delete_one({"_id": user_id})

    async def find_user_by_username(
        self,
        username: str,
    ):
        """
        Recherche l'utilisateur dans la base de données uniquement via son nom d'utilisateur (Unique).
        Renvoie l'identifiant de l'utilisateur et le mot de passe hash stocké dans la base, mais pas le reste des informations.
        """
        return await self.users.find_one({"username": username},{"password_hash": 1, "disabled": 1})

    async def find_users(self, limit : int = 50):
        cursor = self.users.find({}, {"password_hash": 0}).sort("_id", 1).limit(limit)
        return await cursor.to_list(length=limit)

    async def find_user_profile(self, user_id: str):
        return await self.users.find_one(
            {"_id": user_id},
            {"password_hash": 0},  # profil complet, sauf le hash
        )

    async def find_users_by_ids(self, user_ids: list[str]):
        if not user_ids:
            return []

        cursor = self.users.find(
            {"_id": {"$in": user_ids}},
            {"password_hash": 0},
        )
        users = await cursor.to_list(length=len(user_ids))
        users_by_id = {user["_id"]: user for user in users}
        return [users_by_id[user_id] for user_id in user_ids if user_id in users_by_id]

    async def find_feed_posts(
        self,
        author_ids: list[str],
        limit: int = 50,
        tag: str | None = None,
        discovery_author_ids: list[str] | None = None,
    ):
        discovery_author_ids = discovery_author_ids or []
        if not author_ids and not discovery_author_ids:
            return []

        if tag:
            tag_query = {"$regex": re.escape(tag), "$options": "i"}
        else:
            tag_query = None

        async def fetch(author_ids_to_fetch: list[str], fetch_limit: int):
            if not author_ids_to_fetch or fetch_limit <= 0:
                return []
            query = {"author_id": {"$in": author_ids_to_fetch}}
            if tag_query:
                query["tags"] = tag_query
            cursor = self.posts.find(query).sort("created_at", -1).limit(fetch_limit)
            return await cursor.to_list(length=fetch_limit)

        if author_ids:
            discovery_limit = max(1, round(limit * 0.2)) if discovery_author_ids else 0
            discovery_limit = min(discovery_limit, limit)
            followed_limit = limit - discovery_limit
            followed_posts = await fetch(author_ids, followed_limit)
            discovery_posts = await fetch(discovery_author_ids, discovery_limit)
        else:
            discovery_posts = await fetch(discovery_author_ids, limit)
            followed_posts = []

        posts_by_id = {}
        for post in followed_posts + discovery_posts:
            posts_by_id[post["_id"]] = post

        def created_at_sort(post):
            value = post.get("created_at")
            if isinstance(value, datetime):
                if value.tzinfo is None:
                    value = value.replace(tzinfo=timezone.utc)
                return value.timestamp()
            if isinstance(value, str):
                try:
                    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                    if parsed.tzinfo is None:
                        parsed = parsed.replace(tzinfo=timezone.utc)
                    return parsed.timestamp()
                except ValueError:
                    return 0
            return 0

        posts = sorted(posts_by_id.values(), key=created_at_sort, reverse=True)[:limit]
        return [self._normalize_post(post) for post in posts]

    async def find_post(self, post_id: str):
        post = await self.posts.find_one({"_id": post_id})
        if post is None:
            return None
        return self._normalize_post(post)

    @staticmethod
    def _normalize_post(post: dict):
        if isinstance(post.get("content"), str):
            post["content"] = {"text": post["content"]}
        post["likes_count"] = len(post.get("likes", []))
        return post

    async def delete_post(self, post_id: str):
        result = await self.posts.delete_one({"_id": post_id})
        return result.deleted_count > 0

    # Attention /!\ Ici aucune protection
    async def like_post(self, post_id: str, user_id: str) :
        # Ajout : ne matche que si l'utilisateur n'a pas encore liké
        result = await self.posts.update_one(
            {"_id": post_id, "likes": {"$ne": user_id}},
            {"$addToSet": {"likes": user_id}},
        )
        if result.modified_count:
            return "liked"

        # Retrait : ne matche que si l'utilisateur a déjà liké
        result = await self.posts.update_one(
            {"_id": post_id, "likes": user_id},
            {"$pull": {"likes": user_id}},
        )
        if result.modified_count:
            return "unliked"

        return None  # aucun post avec cet ID

    async def create_post(self, post: dict):
        result = await self.posts.insert_one(post)
        return result.inserted_id

    async def add_comment(self, post_id, comment):
        result = await self.posts.update_one(
            {"_id": post_id},
            {"$push": {"comments": comment}},
        )
        return result.modified_count
      
    
    async def follower_count_modification(self, user_id: str, increment: int):
        """
        Incrémente ou décrémente le compteur de followers d'un utilisateur.
        L'incrément peut être positif (pour un nouveau follower) ou négatif (pour un unfollow).
        """
        await self.users.update_one(
            {"_id": user_id},
            {"$inc": {"stats.followers_count": increment}}
        )
    
    async def following_count_modification(self, user_id: str, increment: int):
        """
        Incrémente ou décrémente le compteur de following d'un utilisateur.
        L'incrément peut être positif (pour un nouveau following) ou négatif (pour un unfollow).
        """
        await self.users.update_one(
            {"_id": user_id},
            {"$inc": {"stats.following_count": increment}}
        )
