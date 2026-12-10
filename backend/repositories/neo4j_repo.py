class Neo4jRepository:
    def __init__(self, driver):
        self.driver = driver

    async def get_visual_graph(self, limit: int | None = None):
        """Récupère les nœuds et relations du graphe pour le rendu frontend."""
        nodes_query = """
        MATCH (n)
        RETURN n.id AS id, n.username AS username
        ORDER BY id
        """
        if limit is not None:
            nodes_query += "\nLIMIT $limit"
        links_query = """
        MATCH (source)-[relationship]->(target)
        WHERE source.id IN $node_ids AND target.id IN $node_ids
        RETURN DISTINCT startNode(relationship).id AS source,
                        endNode(relationship).id AS target
        """
        async with self.driver.session() as session:
            if limit is None:
                nodes_result = await session.run(nodes_query)
            else:
                nodes_result = await session.run(nodes_query, limit=limit)
            nodes = [dict(record) async for record in nodes_result]

            node_ids = [node["id"] for node in nodes]
            links_result = await session.run(links_query, node_ids=node_ids)
            links = [dict(record) async for record in links_result]

        return {"nodes": nodes, "links": links}

    async def create_user_node(self, user_id: str, username: str):
        """Crée le nœud pivot :User dans Neo4j lors de l'inscription."""
        query = """
        MERGE (u:User {id: $user_id})
        SET u.username = $username
        RETURN u.id AS id
        """
        async with self.driver.session() as session:
            result = await session.run(query, user_id=user_id, username=username)
            return await result.single()

    async def user_node_exists(self, user_id: str) -> bool:
        """Vérifie si le nœud :User existe dans Neo4j."""
        query = """
        MATCH (u:User {id: $user_id})
        RETURN count(u) > 0 AS exists
        """
        async with self.driver.session() as session:
            result = await session.run(query, user_id=user_id)
            record = await result.single()
            return record["exists"] if record else False
        
    async def create_follow_relationship(self, user_id: str, target_user_id: str):
        if await self.user_follow_exists(user_id, target_user_id):
            return  # La relation existe déjà, ne rien faire
        """Crée une relation de suivi entre deux utilisateurs dans Neo4j."""
        query = """
        MATCH (u1:User {id: $user_id}), (u2:User {id: $target_user_id})
        MERGE (u1)-[:FOLLOWS]->(u2)
        RETURN u1.id AS follower_id, u2.id AS followed_id
        """
        async with self.driver.session() as session:
            result = await session.run(query, user_id=user_id, target_user_id=target_user_id)
            return await result.single()
        
    async def user_follow_exists(self, user_id: str, target_user_id: str) -> bool:
        """Vérifie si une relation de suivi existe déjà entre deux utilisateurs."""
        query = """
        MATCH (u1:User {id: $user_id})-[r:FOLLOWS]->(u2:User {id: $target_user_id})
        RETURN count(r) > 0 AS exists
        """
        async with self.driver.session() as session:
            result = await session.run(query, user_id=user_id, target_user_id=target_user_id)
            record = await result.single()
            return record["exists"] if record else False
        
    async def delete_follow_relationship(self, user_id: str, target_user_id: str):
        if not await self.user_follow_exists(user_id, target_user_id):
            return  # La relation n'existe pas, ne rien faire
        """Supprime une relation de suivi entre deux utilisateurs dans Neo4j."""
        query = """
        MATCH (u1:User {id: $user_id})-[r:FOLLOWS]->(u2:User {id: $target_user_id})
        DELETE r
        RETURN u1.id AS follower_id, u2.id AS followed_id
        """
        async with self.driver.session() as session:
            result = await session.run(query, user_id=user_id, target_user_id=target_user_id)
            return await result.single()
        
    async def get_followers(self, user_id: str):
        """Récupère la liste des followers d'un utilisateur dans Neo4j."""
        query = """
        MATCH (follower:User)-[:FOLLOWS]->(user:User {id: $user_id})
        RETURN follower.id AS follower_id, follower.username AS follower_username
        """
        async with self.driver.session() as session:
            result = await session.run(query, user_id=user_id)
            return [record async for record in result]
        
    async def get_following(self, user_id: str):
        """Récupère la liste des utilisateurs suivis par un utilisateur dans Neo4j."""
        query = """
        MATCH (user:User {id: $user_id})-[:FOLLOWS]->(following:User)
        RETURN following.id AS following_id, following.username AS following_username
        """
        async with self.driver.session() as session:
            result = await session.run(query, user_id=user_id)
            return [record async for record in result]
        
    async def get_suggested_users(self, user_id: str):
        """Récupère une liste d'utilisateurs suggérés à suivre pour un utilisateur donné dans Neo4j."""
        query = """
        MATCH (user:User {id: $user_id})-[:FOLLOWS]->(following:User)-[:FOLLOWS]->(suggested:User)
        WHERE NOT (user)-[:FOLLOWS]->(suggested) AND user.id <> suggested.id
        RETURN DISTINCT suggested.id AS suggested_id, suggested.username AS suggested_username
        LIMIT 5
        """
        async with self.driver.session() as session:
            result = await session.run(query, user_id=user_id)
            return [record async for record in result]

    async def get_feed_graph(self, user_id: str):
        """Récupère les utilisateurs suivis (niveau 1) et leurs suggestions (niveau 2)."""
        query = """
        MATCH (user:User {id: $user_id})
        OPTIONAL MATCH (user)-[:FOLLOWS]->(following:User)
        WITH user, collect(DISTINCT following.id) AS following_ids
        OPTIONAL MATCH (user)-[:FOLLOWS]->(:User)-[:FOLLOWS]->(suggested:User)
        WHERE NOT (user)-[:FOLLOWS]->(suggested) AND user.id <> suggested.id
        RETURN following_ids,
               collect(DISTINCT suggested.id) AS suggested_ids
        """
        async with self.driver.session() as session:
            result = await session.run(query, user_id=user_id)
            record = await result.single()
            if record is None:
                return {"following_ids": [], "suggested_ids": []}
            return {
                "following_ids": record["following_ids"] or [],
                "suggested_ids": record["suggested_ids"][:5] if record["suggested_ids"] else [],
            }