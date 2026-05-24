"""
EDITIONS FABS-CI ERP — Backend (Sprint 0 + Sprint 1)
- Emergent-managed Google Auth (session_id exchange → session_token cookie)
- Pre-seeded profiles (super_admin AKE APPIA YVES DORIS, directeur_general ALI MAMIN)
- Roles RBAC (super_admin, directeur_general, comptable, directeur_commercial,
  gestionnaire_stock, responsable_magasinier, secretariat, service_logistique)

REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
"""
from fastapi import FastAPI, APIRouter, Request, Response, HTTPException, Header
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List, Literal
from datetime import datetime, timezone, timedelta
from pathlib import Path
import os
import uuid
import logging
import httpx

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ["DB_NAME"]]

app = FastAPI(title="EDITIONS FABS-CI ERP API")
api = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("fabsci")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
EMERGENT_SESSION_URL = "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data"
SESSION_TTL_DAYS = 7

ROLES = (
    "super_admin",
    "directeur_general",
    "comptable",
    "directeur_commercial",
    "gestionnaire_stock",
    "responsable_magasinier",
    "secretariat",
    "service_logistique",
)
Role = Literal[
    "super_admin",
    "directeur_general",
    "comptable",
    "directeur_commercial",
    "gestionnaire_stock",
    "responsable_magasinier",
    "secretariat",
    "service_logistique",
]

# Pre-assigned roles by email — applied on first Google login or via seed
PRESEED_PROFILES = [
    {
        "email": "pissken@editionsfabsci.com",
        "nom_complet": "AKE APPIA YVES DORIS",
        "role": "super_admin",
    },
    {
        "email": "ali.mamin@editionsfabsci.com",
        "nom_complet": "ALI MAMIN",
        "role": "directeur_general",
    },
]
EMAIL_TO_ROLE = {p["email"].lower(): p for p in PRESEED_PROFILES}


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
class Profile(BaseModel):
    user_id: str
    email: EmailStr
    nom_complet: str
    picture: Optional[str] = None
    role: Role
    actif: bool = True
    created_at: datetime
    updated_at: datetime


class ProfileOut(BaseModel):
    user_id: str
    email: EmailStr
    nom_complet: str
    picture: Optional[str] = None
    role: Role
    actif: bool


class SessionExchangeIn(BaseModel):
    session_id: str


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def now_utc() -> datetime:
    return datetime.now(timezone.utc)


async def _get_token_from_request(request: Request, authorization: Optional[str]) -> Optional[str]:
    """Cookie first, then Authorization Bearer as fallback."""
    token = request.cookies.get("session_token")
    if token:
        return token
    if authorization and authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip()
    return None


async def _resolve_user(request: Request, authorization: Optional[str]) -> dict:
    """Validate session_token → return user profile dict (sans MongoDB _id)."""
    token = await _get_token_from_request(request, authorization)
    if not token:
        raise HTTPException(status_code=401, detail="Non authentifié")

    session = await db.user_sessions.find_one({"session_token": token}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=401, detail="Session invalide")

    expires_at = session["expires_at"]
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now_utc():
        raise HTTPException(status_code=401, detail="Session expirée")

    user = await db.users.find_one({"user_id": session["user_id"]}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=401, detail="Utilisateur introuvable")
    if not user.get("actif", True):
        raise HTTPException(status_code=403, detail="Compte désactivé")
    return user


# ---------------------------------------------------------------------------
# Startup — Seed profiles
# ---------------------------------------------------------------------------
@app.on_event("startup")
async def seed_profiles():
    await db.users.create_index("user_id", unique=True)
    await db.users.create_index("email", unique=True)
    await db.user_sessions.create_index("session_token", unique=True)
    await db.user_sessions.create_index("expires_at")
    await db.clients.create_index("client_id", unique=True)
    await db.clients.create_index("reference", unique=True)
    await db.clients.create_index([("nom", "text"), ("telephone", "text"), ("reference", "text")])

    for p in PRESEED_PROFILES:
        existing = await db.users.find_one({"email": p["email"].lower()}, {"_id": 0})
        if existing:
            # Make sure role stays in sync if the seed list changes
            if existing.get("role") != p["role"] or existing.get("nom_complet") != p["nom_complet"]:
                await db.users.update_one(
                    {"email": p["email"].lower()},
                    {"$set": {
                        "role": p["role"],
                        "nom_complet": p["nom_complet"],
                        "updated_at": now_utc().isoformat(),
                    }},
                )
            continue
        await db.users.insert_one({
            "user_id": f"user_{uuid.uuid4().hex[:12]}",
            "email": p["email"].lower(),
            "nom_complet": p["nom_complet"],
            "role": p["role"],
            "actif": True,
            "picture": None,
            "created_at": now_utc().isoformat(),
            "updated_at": now_utc().isoformat(),
        })
        logger.info("Seeded profile: %s (%s)", p["email"], p["role"])

    # Seed clients (idempotent) — Sprint 4
    from clients_module import seed_clients
    owner = await db.users.find_one({"email": "pissken@editionsfabsci.com"}, {"_id": 0})
    if owner:
        n = await seed_clients(db, owner["user_id"])
        if n:
            logger.info("Seeded %d clients", n)

    # Seed produits (idempotent) — Sprint 5
    from products_module import seed_products
    if owner:
        m = await seed_products(db, owner["user_id"])
        if m:
            logger.info("Seeded %d produits", m)
    await db.produits.create_index("product_id", unique=True)
    await db.produits.create_index("reference", unique=True)

    # Seed commandes (idempotent) — Sprint 6
    from commandes_module import seed_commandes
    if owner:
        c = await seed_commandes(db, owner["user_id"])
        if c:
            logger.info("Seeded %d commandes", c)
    await db.commandes.create_index("commande_id", unique=True)
    await db.commandes.create_index("reference", unique=True)
    await db.commande_lignes.create_index("commande_id")

    # Seed factures (idempotent) — Sprint 7
    from factures_module import seed_factures
    if owner:
        f = await seed_factures(db, owner["user_id"])
        if f:
            logger.info("Seeded %d factures", f)
    await db.factures.create_index("facture_id", unique=True)
    await db.factures.create_index("reference", unique=True)
    await db.facture_lignes.create_index("facture_id")

    # Seed paiements (idempotent) — Sprint 8
    from paiements_module import seed_paiements
    if owner:
        p = await seed_paiements(db, owner["user_id"])
        if p:
            logger.info("Seeded %d paiements", p)
    await db.paiements.create_index("paiement_id", unique=True)
    await db.paiements.create_index("reference", unique=True)
    await db.affectations_paiement.create_index("paiement_id")
    await db.affectations_paiement.create_index("facture_id")

    # Stock & BL indexes — Sprint 9 & 10
    from stock_module import seed_mouvements_stock
    from bons_livraison_module import seed_bons_livraison
    if owner:
        await seed_mouvements_stock(db, owner["user_id"])
        await seed_bons_livraison(db, owner["user_id"])

    # BR, Comptabilité, Paramètres — Sprint 11, 12, 13
    from bons_retour_module import seed_bons_retour
    from comptabilite_module import seed_comptabilite
    from administration_module import seed_parametres
    if owner:
        await seed_bons_retour(db, owner["user_id"])
        await seed_comptabilite(db, owner["user_id"])
        p = await seed_parametres(db)
        if p:
            logger.info("Seeded %d paramètres", p)


@app.on_event("shutdown")
async def shutdown():
    client.close()


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@api.get("/")
async def root():
    return {"app": "EDITIONS FABS-CI ERP", "status": "ok"}


@api.get("/health")
async def health():
    return {"status": "ok", "time": now_utc().isoformat()}


@api.post("/auth/session")
async def auth_session(payload: SessionExchangeIn, response: Response):
    """
    Exchange session_id (from #session_id=... URL fragment) for a session_token.
    Calls Emergent's session-data endpoint server-side ONLY.
    """
    if not payload.session_id:
        raise HTTPException(status_code=400, detail="session_id manquant")

    async with httpx.AsyncClient(timeout=15.0) as http:
        try:
            r = await http.get(
                EMERGENT_SESSION_URL,
                headers={"X-Session-ID": payload.session_id},
            )
        except httpx.HTTPError as exc:
            logger.exception("Emergent auth failed: %s", exc)
            raise HTTPException(status_code=502, detail="Auth provider unreachable")

    if r.status_code != 200:
        logger.warning("Emergent auth rejected: %s %s", r.status_code, r.text)
        raise HTTPException(status_code=401, detail="Session Google invalide")

    data = r.json()
    email = (data.get("email") or "").lower().strip()
    name = data.get("name") or email.split("@")[0]
    picture = data.get("picture")
    session_token = data["session_token"]

    if not email:
        raise HTTPException(status_code=400, detail="Email Google manquant")

    # Upsert user, preserving pre-seeded role if it exists
    existing = await db.users.find_one({"email": email}, {"_id": 0})
    if existing:
        await db.users.update_one(
            {"email": email},
            {"$set": {
                "picture": picture or existing.get("picture"),
                "updated_at": now_utc().isoformat(),
            }},
        )
        user = await db.users.find_one({"email": email}, {"_id": 0})
    else:
        # Default role for unknown Google users: secretariat (lowest privilege).
        # Pre-seed list override (in case the seed runs after first login)
        seed_match = EMAIL_TO_ROLE.get(email)
        new_user = {
            "user_id": f"user_{uuid.uuid4().hex[:12]}",
            "email": email,
            "nom_complet": seed_match["nom_complet"] if seed_match else name,
            "role": seed_match["role"] if seed_match else "secretariat",
            "actif": True,
            "picture": picture,
            "created_at": now_utc().isoformat(),
            "updated_at": now_utc().isoformat(),
        }
        await db.users.insert_one(new_user)
        user = new_user

    expires_at = now_utc() + timedelta(days=SESSION_TTL_DAYS)
    await db.user_sessions.insert_one({
        "user_id": user["user_id"],
        "session_token": session_token,
        "created_at": now_utc().isoformat(),
        "expires_at": expires_at.isoformat(),
    })

    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
        max_age=SESSION_TTL_DAYS * 24 * 60 * 60,
    )

    return {
        "user_id": user["user_id"],
        "email": user["email"],
        "nom_complet": user["nom_complet"],
        "role": user["role"],
        "actif": user.get("actif", True),
        "picture": user.get("picture"),
        "session_token": session_token,
    }


@api.get("/auth/me", response_model=ProfileOut)
async def auth_me(request: Request, authorization: Optional[str] = Header(default=None)):
    user = await _resolve_user(request, authorization)
    return ProfileOut(**user)


@api.post("/auth/logout")
async def auth_logout(request: Request, response: Response, authorization: Optional[str] = Header(default=None)):
    token = await _get_token_from_request(request, authorization)
    if token:
        await db.user_sessions.delete_one({"session_token": token})
    response.delete_cookie(key="session_token", path="/", samesite="none", secure=True)
    return {"ok": True}


@api.get("/profiles", response_model=List[ProfileOut])
async def list_profiles(request: Request, authorization: Optional[str] = Header(default=None)):
    """Super admin only — list all profiles."""
    me = await _resolve_user(request, authorization)
    if me["role"] != "super_admin":
        raise HTTPException(status_code=403, detail="Accès réservé au super administrateur")
    docs = await db.users.find({}, {"_id": 0}).to_list(500)
    return [ProfileOut(**d) for d in docs]


@api.get("/profiles/me", response_model=ProfileOut)
async def profile_me(request: Request, authorization: Optional[str] = Header(default=None)):
    me = await _resolve_user(request, authorization)
    return ProfileOut(**me)


# ---------------------------------------------------------------------------
# Sprint 3 — Dashboard dynamique (mocked demo data, role-aware)
# ---------------------------------------------------------------------------
from dashboard_data import build_dashboard_payload  # noqa: E402
from clients_module import build_clients_router  # noqa: E402
from products_module import build_products_router  # noqa: E402
from commandes_module import build_commandes_router  # noqa: E402
from factures_module import build_factures_router  # noqa: E402
from paiements_module import build_paiements_router  # noqa: E402
from stock_module import build_stock_router  # noqa: E402
from bons_livraison_module import build_bons_livraison_router  # noqa: E402
from bons_retour_module import build_bons_retour_router  # noqa: E402
from comptabilite_module import build_comptabilite_router  # noqa: E402
from administration_module import build_utilisateurs_router, build_parametres_router  # noqa: E402
from recherche_module import build_recherche_router  # noqa: E402


@api.get("/dashboard/stats")
async def dashboard_stats(request: Request, authorization: Optional[str] = Header(default=None)):
    me = await _resolve_user(request, authorization)
    return build_dashboard_payload(me["role"])


# Sprint 4 — Module Clients
api.include_router(build_clients_router(db, _resolve_user))

# Sprint 5 — Module Produits
api.include_router(build_products_router(db, _resolve_user))

# Sprint 6 — Module Commandes
api.include_router(build_commandes_router(db, _resolve_user))

# Sprint 7 — Module Factures
api.include_router(build_factures_router(db, _resolve_user))

# Sprint 8 — Module Paiements
api.include_router(build_paiements_router(db, _resolve_user))

# Sprint 9 — Module Stock
api.include_router(build_stock_router(db, _resolve_user))

# Sprint 10 — Module Bons de Livraison
api.include_router(build_bons_livraison_router(db, _resolve_user))

# Sprint 11 — Module Bons de Retour
api.include_router(build_bons_retour_router(db, _resolve_user))

# Sprint 12 — Module Comptabilité
api.include_router(build_comptabilite_router(db, _resolve_user))

# Sprint 13 — Module Administration (Utilisateurs + Paramètres)
api.include_router(build_utilisateurs_router(db, _resolve_user))
api.include_router(build_parametres_router(db, _resolve_user))

# Sprint 15 — Recherche Globale
api.include_router(build_recherche_router(db, _resolve_user))


# Register router & CORS
app.include_router(api)

_cors_env = os.environ.get("CORS_ORIGINS", "*").strip()
if _cors_env == "*":
    # Credentials + wildcard is rejected by browsers; use a permissive regex.
    app.add_middleware(
        CORSMiddleware,
        allow_credentials=True,
        allow_origin_regex=".*",
        allow_methods=["*"],
        allow_headers=["*"],
    )
else:
    app.add_middleware(
        CORSMiddleware,
        allow_credentials=True,
        allow_origins=[o.strip() for o in _cors_env.split(",") if o.strip()],
        allow_methods=["*"],
        allow_headers=["*"],
    )
