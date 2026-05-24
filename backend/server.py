"""
EDITIONS FABS-CI ERP — Backend
- JWT-based email/password auth (PyJWT + bcrypt)
- 8 roles RBAC
- Sprints 4-15 modules
"""
from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

from fastapi import FastAPI, APIRouter, Request, Response, HTTPException, Header
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List, Literal
from datetime import datetime, timezone, timedelta
import os
import uuid
import logging
import bcrypt
import jwt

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
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_HOURS = 24  # ERP usage; long-lived for convenience
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15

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


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
class LoginIn(BaseModel):
    email: EmailStr
    password: str


class CreateUserIn(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=100)
    nom_complet: str = Field(..., min_length=2, max_length=100)
    role: Role
    actif: bool = True


class ProfileOut(BaseModel):
    user_id: str
    email: EmailStr
    nom_complet: str
    picture: Optional[str] = None
    role: Role
    actif: bool


class LoginOut(BaseModel):
    user: ProfileOut
    access_token: str
    token_type: str = "bearer"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user_id: str, email: str) -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "exp": now_utc() + timedelta(hours=ACCESS_TOKEN_HOURS),
        "type": "access",
    }
    return jwt.encode(payload, os.environ["JWT_SECRET"], algorithm=JWT_ALGORITHM)


async def _resolve_user(request: Request, authorization: Optional[str]) -> dict:
    """Validate JWT from cookie or Authorization Bearer → return user dict."""
    token = request.cookies.get("access_token")
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Non authentifié")

    try:
        payload = jwt.decode(token, os.environ["JWT_SECRET"], algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Session expirée")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Token invalide")

    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Type de token invalide")

    user = await db.users.find_one({"user_id": payload["sub"]}, {"_id": 0, "password_hash": 0})
    if not user:
        raise HTTPException(status_code=401, detail="Utilisateur introuvable")
    if not user.get("actif", True):
        raise HTTPException(status_code=403, detail="Compte désactivé")
    return user


async def _check_brute_force(identifier: str) -> None:
    record = await db.login_attempts.find_one({"identifier": identifier})
    if not record:
        return
    if record.get("count", 0) >= MAX_FAILED_ATTEMPTS:
        locked_until = record.get("locked_until")
        if locked_until and isinstance(locked_until, str):
            locked_until = datetime.fromisoformat(locked_until)
        if locked_until and locked_until > now_utc():
            raise HTTPException(
                status_code=429,
                detail=f"Trop de tentatives. Réessayez dans {int((locked_until - now_utc()).total_seconds() / 60) + 1} minutes.",
            )


async def _record_failed_attempt(identifier: str) -> None:
    record = await db.login_attempts.find_one({"identifier": identifier})
    new_count = (record.get("count", 0) if record else 0) + 1
    update = {"identifier": identifier, "count": new_count, "last_attempt": now_utc().isoformat()}
    if new_count >= MAX_FAILED_ATTEMPTS:
        update["locked_until"] = (now_utc() + timedelta(minutes=LOCKOUT_MINUTES)).isoformat()
    await db.login_attempts.update_one({"identifier": identifier}, {"$set": update}, upsert=True)


async def _clear_failed_attempts(identifier: str) -> None:
    await db.login_attempts.delete_one({"identifier": identifier})


# ---------------------------------------------------------------------------
# Startup — Seed admin + collections
# ---------------------------------------------------------------------------
@app.on_event("startup")
async def startup():
    # Indexes
    await db.users.create_index("user_id", unique=True)
    await db.users.create_index("email", unique=True)
    await db.login_attempts.create_index("identifier", unique=True)
    await db.clients.create_index("client_id", unique=True)
    await db.clients.create_index("reference", unique=True)
    await db.clients.create_index([("nom", "text"), ("telephone", "text"), ("reference", "text")])

    # Seed super_admin from .env (idempotent)
    admin_email = os.environ["ADMIN_EMAIL"].lower().strip()
    admin_password = os.environ["ADMIN_PASSWORD"]
    admin_name = os.environ.get("ADMIN_NAME", "Super Admin")

    existing = await db.users.find_one({"email": admin_email})
    if existing is None:
        await db.users.insert_one({
            "user_id": f"user_{uuid.uuid4().hex[:12]}",
            "email": admin_email,
            "nom_complet": admin_name,
            "password_hash": hash_password(admin_password),
            "role": "super_admin",
            "actif": True,
            "picture": None,
            "created_at": now_utc().isoformat(),
            "updated_at": now_utc().isoformat(),
        })
        logger.info("Seeded super_admin: %s", admin_email)
    else:
        # Resync password if changed in .env
        if not verify_password(admin_password, existing.get("password_hash", "")):
            await db.users.update_one(
                {"email": admin_email},
                {"$set": {
                    "password_hash": hash_password(admin_password),
                    "role": "super_admin",
                    "nom_complet": admin_name,
                    "actif": True,
                    "updated_at": now_utc().isoformat(),
                }},
            )
            logger.info("Resynced super_admin password from .env: %s", admin_email)

    # Seed clients (idempotent) — Sprint 4
    from clients_module import seed_clients
    owner = await db.users.find_one({"email": admin_email}, {"_id": 0})
    if owner:
        n = await seed_clients(db, owner["user_id"])
        if n:
            logger.info("Seeded %d clients", n)

    # Seed produits (idempotent) — Sprint 5
    from products_module import seed_products, seed_real_products
    if owner:
        m = await seed_products(db, owner["user_id"])
        if m:
            logger.info("Seeded %d produits", m)
        n_real = await seed_real_products(db, owner["user_id"])
        if n_real:
            logger.info("Seeded %d produits réels du catalogue FABS-CI", n_real)
    await db.produits.create_index("product_id", unique=True)
    await db.produits.create_index("reference", unique=True)

    # Seed commandes — Sprint 6
    from commandes_module import seed_commandes
    if owner:
        c = await seed_commandes(db, owner["user_id"])
        if c:
            logger.info("Seeded %d commandes", c)
    await db.commandes.create_index("commande_id", unique=True)
    await db.commandes.create_index("reference", unique=True)
    await db.commande_lignes.create_index("commande_id")

    # Seed factures — Sprint 7
    from factures_module import seed_factures
    if owner:
        f = await seed_factures(db, owner["user_id"])
        if f:
            logger.info("Seeded %d factures", f)
    await db.factures.create_index("facture_id", unique=True)
    await db.factures.create_index("reference", unique=True)
    await db.facture_lignes.create_index("facture_id")

    # Seed paiements — Sprint 8
    from paiements_module import seed_paiements
    if owner:
        p = await seed_paiements(db, owner["user_id"])
        if p:
            logger.info("Seeded %d paiements", p)
    await db.paiements.create_index("paiement_id", unique=True)
    await db.paiements.create_index("reference", unique=True)
    await db.affectations_paiement.create_index("paiement_id")
    await db.affectations_paiement.create_index("facture_id")

    # Stock & BL — Sprint 9, 10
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
        n = await seed_parametres(db)
        if n:
            logger.info("Seeded %d paramètres", n)


@app.on_event("shutdown")
async def shutdown():
    client.close()


# ---------------------------------------------------------------------------
# Auth Routes
# ---------------------------------------------------------------------------
@api.get("/")
async def root():
    return {"app": "EDITIONS FABS-CI ERP", "status": "ok"}


@api.get("/health")
async def health():
    return {"status": "ok", "time": now_utc().isoformat()}


@api.post("/auth/login", response_model=LoginOut)
async def auth_login(payload: LoginIn, request: Request, response: Response):
    email = payload.email.lower().strip()
    client_ip = request.client.host if request.client else "unknown"
    identifier = f"{client_ip}:{email}"

    await _check_brute_force(identifier)

    user = await db.users.find_one({"email": email})
    if not user or not verify_password(payload.password, user.get("password_hash", "")):
        await _record_failed_attempt(identifier)
        raise HTTPException(status_code=401, detail="Email ou mot de passe incorrect")

    if not user.get("actif", True):
        raise HTTPException(status_code=403, detail="Compte désactivé")

    await _clear_failed_attempts(identifier)
    token = create_access_token(user["user_id"], user["email"])

    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=True,
        samesite="none",
        max_age=ACCESS_TOKEN_HOURS * 3600,
        path="/",
    )

    user.pop("_id", None)
    user.pop("password_hash", None)
    return LoginOut(user=ProfileOut(**user), access_token=token)


@api.post("/auth/logout")
async def auth_logout(response: Response):
    response.delete_cookie(key="access_token", path="/", samesite="none", secure=True)
    return {"ok": True}


@api.get("/auth/me", response_model=ProfileOut)
async def auth_me(request: Request, authorization: Optional[str] = Header(default=None)):
    user = await _resolve_user(request, authorization)
    return ProfileOut(**user)


@api.post("/auth/create-user", response_model=ProfileOut, status_code=201)
async def auth_create_user(
    payload: CreateUserIn,
    request: Request,
    authorization: Optional[str] = Header(default=None),
):
    """Super admin creates a new user with an initial password."""
    me = await _resolve_user(request, authorization)
    if me["role"] != "super_admin":
        raise HTTPException(status_code=403, detail="Accès réservé au super_admin")

    email = payload.email.lower().strip()
    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(status_code=409, detail="Email déjà utilisé")

    new_user = {
        "user_id": f"user_{uuid.uuid4().hex[:12]}",
        "email": email,
        "nom_complet": payload.nom_complet,
        "password_hash": hash_password(payload.password),
        "role": payload.role,
        "actif": payload.actif,
        "picture": None,
        "created_at": now_utc().isoformat(),
        "updated_at": now_utc().isoformat(),
    }
    await db.users.insert_one(new_user)
    new_user.pop("_id", None)
    new_user.pop("password_hash", None)
    return ProfileOut(**new_user)


class PasswordChangeIn(BaseModel):
    new_password: str = Field(..., min_length=6, max_length=100)


@api.post("/auth/change-password/{user_id}", response_model=ProfileOut)
async def auth_change_password(
    user_id: str,
    payload: PasswordChangeIn,
    request: Request,
    authorization: Optional[str] = Header(default=None),
):
    """Super admin resets any user's password. Other users can only change their own."""
    me = await _resolve_user(request, authorization)
    if me["role"] != "super_admin" and me["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Vous ne pouvez modifier que votre mot de passe")

    user = await db.users.find_one({"user_id": user_id})
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur introuvable")

    await db.users.update_one(
        {"user_id": user_id},
        {"$set": {"password_hash": hash_password(payload.new_password), "updated_at": now_utc().isoformat()}},
    )

    user["password_hash"] = "***"
    user.pop("_id", None)
    user.pop("password_hash", None)
    return ProfileOut(**user)


@api.get("/profiles", response_model=List[ProfileOut])
async def list_profiles(request: Request, authorization: Optional[str] = Header(default=None)):
    me = await _resolve_user(request, authorization)
    if me["role"] != "super_admin":
        raise HTTPException(status_code=403, detail="Accès réservé au super administrateur")
    docs = await db.users.find({}, {"_id": 0, "password_hash": 0}).to_list(500)
    return [ProfileOut(**d) for d in docs]


@api.get("/profiles/me", response_model=ProfileOut)
async def profile_me(request: Request, authorization: Optional[str] = Header(default=None)):
    me = await _resolve_user(request, authorization)
    return ProfileOut(**me)


# ---------------------------------------------------------------------------
# Module routers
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


api.include_router(build_clients_router(db, _resolve_user))
api.include_router(build_products_router(db, _resolve_user))
api.include_router(build_commandes_router(db, _resolve_user))
api.include_router(build_factures_router(db, _resolve_user))
api.include_router(build_paiements_router(db, _resolve_user))
api.include_router(build_stock_router(db, _resolve_user))
api.include_router(build_bons_livraison_router(db, _resolve_user))
api.include_router(build_bons_retour_router(db, _resolve_user))
api.include_router(build_comptabilite_router(db, _resolve_user))
api.include_router(build_utilisateurs_router(db, _resolve_user))
api.include_router(build_parametres_router(db, _resolve_user))
api.include_router(build_recherche_router(db, _resolve_user))


app.include_router(api)

# CORS
_cors_env = os.environ.get("CORS_ORIGINS", "*").strip()
if _cors_env == "*":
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
