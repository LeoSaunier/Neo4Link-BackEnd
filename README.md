# Neo4Link

Neo4Link est une API REST de réseau social construite autour d'une architecture polyglotte :

- **MongoDB** conserve les données métiers principales : utilisateurs, publications, commentaires, mentions J'aime et statistiques.
- **Neo4j** conserve les relations sociales : suivi entre utilisateurs, liste d'abonnés, abonnements et suggestions.
- **FastAPI** expose l'API REST, la documentation OpenAPI, les fichiers multimédias et les routes du réseau social.

Le projet est destiné à l'apprentissage des architectures utilisant plusieurs systèmes de gestion de données complémentaires.

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Technologies](#technologies)
- [Architecture](#architecture)
- [Prérequis](#prérequis)
- [Installation locale](#installation-locale)
- [Configuration](#configuration)
- [Démarrage avec Docker](#démarrage-avec-docker)
- [Données de démonstration](#données-de-démonstration)
- [API REST](#api-rest)
- [Modèles de données](#modèles-de-données)
- [Recherche et relations](#recherche-et-relations)
- [Structure du projet](#structure-du-projet)
- [Erreurs](#erreurs)

## Fonctionnalités

- Inscription et connexion des utilisateurs.
- Génération d'un jeton JWT lors de la connexion.
- Gestion des profils utilisateur.
- Gestion des abonnements et désabonnements.
- Recherche des abonnés, des abonnements et des suggestions.
- Création, consultation et suppression de publications.
- Publication de texte, de tags et de fichiers image ou vidéo.
- Mention J'aime avec activation/désactivation.
- Ajout de commentaires contenant une copie du nom de leur auteur.
- Fil d'actualité composé principalement des utilisateurs suivis, avec environ 20 % de posts issus de suggestions de niveau 2.
- Filtrage du fil d'actualité par tag, avec recherche partielle insensible à la casse.
- Visualisation des relations sous forme de graphe JSON.

## Technologies

| Domaine | Technologie |
| --- | --- |
| Langage | Python 3.11 |
| API | FastAPI |
| Serveur ASGI | Uvicorn |
| Validation | Pydantic 2 |
| Authentification | bcrypt et PyJWT |
| Base documentaire | MongoDB |
| Pilote MongoDB | PyMongo async |
| Base orientée graphe | Neo4j |
| Pilote Neo4j | neo4j Python driver |
| Configuration | python-dotenv |
| Conteneurisation | Docker |
| Documentation API | Swagger UI / OpenAPI |

## Architecture

```text
Client HTTP
    |
    v
FastAPI
    |
    +--> MongoDB
    |      - Utilisateurs
    |      - Publications
    |      - Commentaires
    |      - Likes
    |      - Compteurs
    |
    +--> Neo4j
           - Noeuds :User
           - Relations :FOLLOWS
```

MongoDB est la source principale pour les profils, les publications et leur contenu. Neo4j est la source des relations d'abonnement.

Lorsqu'un utilisateur s'inscrit :

1. FastAPI crée son document dans MongoDB.
2. FastAPI crée son nœud `:User` dans Neo4j.
3. En cas d'échec Neo4j, le document MongoDB est supprimé afin d'éviter une inscription partielle.

Lorsqu'un utilisateur suit ou ne suit plus quelqu'un :

1. FastAPI vérifie l'existence des deux utilisateurs dans MongoDB.
2. Neo4j vérifie puis crée ou supprime la relation `FOLLOWS`.
3. Les compteurs MongoDB ne sont modifiés que si la relation Neo4j a réellement changé.

## Prérequis

- Python 3.11 ou supérieur.
- MongoDB accessible localement ou à distance.
- Neo4j accessible localement ou à distance.
- Docker et Docker Compose pour la méthode recommandée sous conteneur.
- Un frontend optionnel compatible CORS.

## Installation locale

### 1. Cloner le dépôt

```bash
git clone https://github.com/LeoSaunier/Neo4Link-BackEnd.git
cd Neo4Link-BackEnd
```

### 2. Créer un environnement Python

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

Sous Windows PowerShell :

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Configurer l'environnement

Créer `backend/.env` à partir de `.env.example` :

```bash
cp backend/.env.example backend/.env
```

Puis renseigner les valeurs MongoDB, Neo4j et JWT.

### 4. Démarrer MongoDB et Neo4j

Exemple avec Docker :

```bash
docker run -d --name neo4link-mongo \
  -p 27017:27017 \
  mongo:latest

docker run -d --name neo4link-neo4j \
  -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/password123 \
  neo4j:latest
```

Avec des services déjà actifs, il suffit d'utiliser leurs URI dans `backend/.env`.

### 5. Lancer le backend

```bash
cd backend
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

L'API est disponible sur :

- API : `http://localhost:8000`
- Swagger UI : `http://localhost:8000/docs`
- OpenAPI JSON : `http://localhost:8000/openapi.json`
- Uploads : `http://localhost:8000/uploads/<nom-du-fichier>`

## Configuration

Variables prises en charge dans `backend/.env` :

| Variable | Obligatoire | Défaut | Description |
| --- | --- | --- | --- |
| `MONGO_URI` | Oui | — | URI de connexion MongoDB |
| `MONGO_DB_NAME` | Non | `social_network` | Nom de la base MongoDB |
| `NEO4J_URI` | Oui | — | URI de connexion Neo4j, exemple : `bolt://localhost:7687` |
| `NEO4J_USER` | Non | `neo4j` | Utilisateur Neo4j |
| `NEO4J_PASSWORD` | Non | `password123` | Mot de passe Neo4j |
| `JWT_SECRET` | Oui | — | Clé secrète utilisée pour signer les JWT |
| `JWT_ALGORITHM` | Oui | — | Algorithme JWT, généralement `HS256` |
| `JWT_EXPIRE_HOURS` | Oui | — | Durée de validité du jeton |
| `SEED_DEMO_DATA` | Non | `false` | Réinitialise et recrée les données de démonstration au démarrage |
| `CORS_ORIGINS` | Non | Vite, localhost | Origines autorisées, séparées par des virgules |

Exemple minimal :

```dotenv
MONGO_URI=mongodb://localhost:27017
MONGO_DB_NAME=social_network
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=password123
JWT_SECRET=change-this-secret
JWT_ALGORITHM=HS256
JWT_EXPIRE_HOURS=24
SEED_DEMO_DATA=true
CORS_ORIGINS=http://localhost:5173,http://localhost:3000
```

Ne commitez jamais un `.env` contenant des secrets. Le fichier est ignoré par Git.

## Démarrage avec Docker

Construire l'image :

```bash
docker build -t neo4link-backend .
```

Lancer l'API en reliant les deux bases :

```bash
docker run --rm \
  -p 8000:8000 \
  -e MONGO_URI=mongodb://host.docker.internal:27017 \
  -e MONGO_DB_NAME=social_network \
  -e NEO4J_URI=bolt://host.docker.internal:7687 \
  -e NEO4J_USER=neo4j \
  -e NEO4J_PASSWORD=password123 \
  -e JWT_SECRET=change-this-secret \
  -e JWT_ALGORITHM=HS256 \
  -e JWT_EXPIRE_HOURS=24 \
  -e SEED_DEMO_DATA=true \
  neo4link-backend
```

Sur Linux, `host.docker.internal` peut nécessiter la configuration du réseau Docker. Il est possible d'utiliser le nom du conteneur ou le réseau Docker partagé à la place.

## Données de démonstration

Lors du démarrage, si `SEED_DEMO_DATA=true`, MongoDB et Neo4j sont entièrement réinitialisés puis peuplés.

Utilisateurs de démonstration :

| Nom d'utilisateur | Mot de passe | ID |
| --- | --- | --- |
| `alice_g` | `password123` | `u_alice` |
| `bob_doc` | `password123` | `u_bob` |
| `claire_ai` | `password123` | `u_claire` |
| `david_ops` | `password123` | `u_david` |
| `emma_dev` | `password123` | `u_emma` |

Relations créées :

- Alice suit Bob.
- Alice suit Claire.
- Bob suit David.
- Claire suit Emma.

Les suggestions de niveau 2 d'Alice sont David et Emma.

## API REST

Toutes les réponses JSON utilisent les identifiants alphanumériques définis par le backend.

### Santé

| Méthode | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/` | Vérifier que l'API fonctionne |

### Authentification

#### Inscription

```http
POST /auth/register
Content-Type: application/json
```

```json
{
  "username": "leo_dev",
  "email": "leo@example.com",
  "password": "motdepasse",
  "full_name": "Léo Martin",
  "bio": "Développeur backend"
}
```

Contraintes :

- `username` : entre 3 et 30 caractères.
- `password` : au moins 8 caractères.
- `email` : adresse valide.
- `full_name` : obligatoire.
- `bio` : facultative, chaîne vide par défaut.

#### Connexion

```http
POST /auth/login
Content-Type: application/json
```

```json
{
  "username": "leo_dev",
  "password": "motdepasse"
}
```

Réponse :

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "user_id": "u_<identifiant>"
}
```

### Utilisateurs

| Méthode | Endpoint | Paramètres | Description |
| --- | --- | --- | --- |
| `GET` | `/users` | `limit` | Liste les utilisateurs |
| `GET` | `/users/{user_id}` | — | Consulte un profil |
| `POST` | `/users/{user_id}/follow/{target_id}` | — | Suit une personne |
| `DELETE` | `/users/{user_id}/follow/{target_id}` | — | Ne suit plus une personne |
| `GET` | `/users/{user_id}/followers` | — | Liste les abonnés |
| `GET` | `/users/{user_id}/following` | — | Liste les abonnements |
| `GET` | `/users/{user_id}/suggestions` | — | Liste jusqu'à 5 suggestions |
| `GET` | `/users/{user_id}/feed` | `limit`, `tag` | Récupère le fil d'actualité |
| `GET` | `/users/{user_id}/posts` | `limit` | Récupère les publications d'un utilisateur |

Exemple de recherche dans le fil :

```http
GET /users/u_alice/feed?limit=20&tag=neo
```

Une recherche `neo` trouve les tags `neo4j`, `neon` et toute autre valeur contenant `neo`, sans distinction majuscule/minuscule.

### Publications

| Méthode | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/posts` | Crée une publication |
| `GET` | `/posts/{post_id}` | Consulte une publication |
| `DELETE` | `/posts/{post_id}` | Supprime une publication |
| `POST` | `/posts/{post_id}/like/{user_id}` | Ajoute ou retire un J'aime |
| `POST` | `/posts/{post_id}/comments` | Ajoute un commentaire |

#### Création avec `multipart/form-data`

```http
POST /posts
Content-Type: multipart/form-data
```

Champs :

| Champ | Type | Obligatoire | Description |
| --- | --- | --- | --- |
| `author_id` | texte | Oui | ID de l'auteur |
| `text` | texte | Oui | Texte de la publication |
| `tags` | répétitions texte | Non | Tags de la publication |
| `files` | fichiers | Non | Fichiers image ou vidéo |

Exemple avec `curl` :

```bash
curl -X POST "http://localhost:8000/posts" \
  -F "author_id=u_alice" \
  -F "text=Bonjour Neo4Link !" \
  -F "tags=neo4j" \
  -F "tags=mongodb" \
  -F "files=@image.jpg"
```

Types médias autorisés :

- `image/jpeg` -> `.jpg`
- `image/png` -> `.png`
- `image/gif` -> `.gif`
- `image/webp` -> `.webp`
- `video/mp4` -> `.mp4`
- `video/webm` -> `.webm`

La taille maximale d'un fichier est de 50 Mo.

#### J'aime

```http
POST /posts/p_001/like/u_alice
```

Le même endpoint fonctionne comme interrupteur :

- première requête : `"action": "liked"` ;
- seconde requête : `"action": "unliked"`.

#### Commentaire

```http
POST /posts/p_001/comments
Content-Type: application/json
```

```json
{
  "user_id": "u_alice",
  "text": "Très intéressant."
}
```

Le commentaire stocké contient aussi une copie de `username` et `full_name` de l'auteur.

### Graphe

| Méthode | Endpoint | Paramètres | Description |
| --- | --- | --- | --- |
| `GET` | `/graph/visual` | `limit` | Graphe complet limité |
| `GET` | `/graph/visual/user/{user_id}` | `limit` | Vérifie un utilisateur puis retourne le graphe |

Format :

```json
{
  "nodes": [
    {
      "id": "u_alice",
      "username": "alice_g"
    }
  ],
  "links": [
    {
      "source": "u_alice",
      "target": "u_bob"
    }
  ]
}
```

La valeur `limit` est comprise entre 1 et 1000. Sa valeur par défaut est 500.

## Modèles de données

### Utilisateur MongoDB

```json
{
  "_id": "u_alice",
  "username": "alice_g",
  "email": "alice@demo.fr",
  "password_hash": "<hachage bcrypt>",
  "profile": {
    "full_name": "Alice Moreau",
    "bio": "Passionnée par Neo4j"
  },
  "stats": {
    "followers_count": 0,
    "following_count": 2
  },
  "created_at": "<date ISO 8601>"
}
```

Le champ `password_hash` est retiré des réponses publiques des routes utilisateur.

### Publication MongoDB

```json
{
  "_id": "p_001",
  "author_id": "u_bob",
  "author_snapshot": {
    "username": "bob_doc",
    "full_name": "Bob Martin"
  },
  "content": {
    "text": "Contenu de la publication"
  },
  "media": [],
  "tags": ["mongodb", "nosql"],
  "likes": ["u_alice"],
  "likes_count": 1,
  "comments": [],
  "created_at": "<date ISO 8601>"
}
```

### Commentaire intégré à une publication

```json
{
  "comment_id": "c_<identifiant>",
  "user_id": "u_alice",
  "author_snapshot": {
    "username": "alice_g",
    "full_name": "Alice Moreau"
  },
  "text": "Très intéressant.",
  "created_at": "<date ISO 8601>"
}
```

### Nœuds Neo4j

```cypher
(:User {
  id: "u_alice",
  username: "alice_g"
})
```

### Relations Neo4j

```cypher
(u_alice:User)-[:FOLLOWS]->(u_bob:User)
```

## Recherche et relations

### Recherche partielle de tags

MongoDB applique une regex sur le tableau `tags` :

```text
tags contient "neo"  -> correspondance
tags = "mongodb"     -> correspondance avec "mongo"
tags = "neo4j"       -> correspondance avec "neo"
```

Les caractères spéciaux de l'utilisateur sont échappés et la recherche ne tient pas compte de la casse.

### Prévention des doublons

- Une relation Neo4j déjà existante ne crée pas un second abonnement.
- Une relation inexistante ne peut pas être supprimée une seconde fois.
- Les compteurs MongoDB ne sont modifiés que lorsque Neo4j confirme une création ou une suppression effective.
- Un J'aime utilise MongoDB `$addToSet` puis `$pull` pour éviter les doublons.

## Structure du projet

```text
Neo4Link-BackEnd/
├── backend/
│   ├── main.py                 # Application FastAPI et lifespan
│   ├── databases.py            # Connexions MongoDB/Neo4j et indexes
│   ├── schemas.py              # Modèles Pydantic
│   ├── seed.py                 # Données de démonstration
│   ├── repositories/
│   │   ├── mongo_repo.py       # Accès MongoDB
│   │   └── neo4j_repo.py       # Accès Neo4j
│   ├── routers/
│   │   ├── auth.py             # Inscription et connexion
│   │   ├── users.py            # Profils, relations et fil
│   │   ├── posts.py            # Publications, likes et commentaires
│   │   └── graph.py            # Visualisation du graphe
│   ├── uploads/                # Fichiers uploadés
│   └── .env.example
├── Dockerfile
├── requirements.txt
└── README.md
```

## Erreurs

| Code HTTP | Signification |
| --- | --- |
| `400` | Requête invalide |
| `401` | Nom d'utilisateur ou mot de passe incorrect |
| `404` | Utilisateur ou publication introuvable |
| `409` | Username ou adresse e-mail déjà utilisé |
| `413` | Fichier dépassant 50 Mo |
| `415` | Type MIME non autorisé |
| `503` | MongoDB ou Neo4j temporairement indisponible |

Exemple de réponse :

```json
{
  "detail": "Utilisateur introuvable"
}
```

## Vérification rapide

Après le démarrage :

```bash
curl http://localhost:8000/
```

Réponse attendue :

```json
{
  "status": "online",
  "architecture": "MongoDB + Neo4j"
}
```
