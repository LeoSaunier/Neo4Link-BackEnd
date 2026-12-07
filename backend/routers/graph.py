from fastapi import APIRouter, HTTPException, Query

from databases import db_state
from repositories.neo4j_repo import Neo4jRepository

router = APIRouter(prefix="/graph", tags=["Graphe"])


@router.get("/visual", status_code=200)
async def get_visual_graph(limit: int = Query(default=500, ge=1, le=1000)):
	neo4j = Neo4jRepository(db_state["neo4j"])

	try:
		return await neo4j.get_visual_graph(limit)
	except Exception as e:
		raise HTTPException(
			status_code=500,
			detail=f"Erreur interne du serveur: {str(e)}",
		)

@router.get("/visual/user/{user_id}", status_code=200)
async def get_user_visual_graph(user_id: str, limit: int = Query(default=500, ge=1, le=1000)):
	neo4j = Neo4jRepository(db_state["neo4j"])

	try:
		if not await neo4j.user_node_exists(user_id):
			raise HTTPException(
				status_code=404,
				detail=f"Le nœud utilisateur avec l'ID {user_id} n'existe pas.",
			)

		return await neo4j.get_visual_graph(limit)
	except HTTPException as http_exc:
		raise http_exc
	except Exception as e:
		raise HTTPException(
			status_code=500,
			detail=f"Erreur interne du serveur: {str(e)}",
		)
