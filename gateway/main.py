"""Service HTTP du gateway : endpoint `/chat` (tâches T1 et T2).

Lancement local :

    uvicorn gateway.main:app --reload

`gateway.main:app` est celui que lance l'image Docker (`APP_MODULE`). L'objet
`app` n'est construit qu'au premier accès : importer ce module dans les tests
ne crée aucun fichier. On peut aussi lancer `uvicorn gateway.main:create_app
--factory`.

La documentation interactive est servie sur `/docs`, et la description OpenAPI
sur `/openapi.json`.

Configuration (variables d'environnement) :

    DB_PATH   fichier SQLite des sessions et du journal d'appels
              (par défaut `socrate.db` ; `/data/socrate.db` dans Docker)
    APP_DIR   dossier de l'interface web servie à la racine `/`
              (par défaut le dossier `app/` à la racine du dépôt)

Par défaut le service utilise le `FakeProvider` du contrat : il démarre donc
sans GPU ni clé d'API. Les vrais providers et le moteur de l'équipe A se
branchent par les paramètres de `create_app`.
"""
from __future__ import annotations

import inspect
import os
import uuid
from pathlib import Path
from typing import Callable, Optional

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from contracts import CONTRACT_VERSION, ChatRequest, ChatResponse, FakeProvider
from contracts.interfaces import Engine, Provider
from contracts.models import Message, SessionState

from .cost import Cost
from .logging_provider import LoggingProvider, session_scope
from .placeholder_engine import PlaceholderEngine
from .providers.errors import ProviderError, ProviderRateLimited, ProviderTimeout
from .store import SessionStore

DEFAULT_DB_PATH = "socrate.db"
DEFAULT_APP_DIR = Path(__file__).resolve().parent.parent / "app"

_DESCRIPTION = """
Service de l'équipe B. Reçoit le message d'un étudiant (avec son code et ses
tests au début d'une session), le transmet au moteur socratique et renvoie la
question à afficher.

**Début de session** : `session_id` absent, `code` et `tests` obligatoires.
**Suite de session** : `session_id` obligatoire ; `code` optionnel quand
l'étudiant envoie une nouvelle version de son code.
"""

_CHAT_RESPONSES = {
    404: {"description": "`session_id` inconnu."},
    422: {
        "description": (
            "Requête invalide : message vide, `code` ou `tests` manquant au début "
            "d'une session, ou champ inconnu."
        )
    },
    429: {"description": "Quota ou limite de débit atteint chez le provider."},
    502: {"description": "Le provider est injoignable ou a renvoyé une réponse inexploitable."},
    504: {"description": "Le provider n'a pas répondu dans le délai imparti."},
}


def _provider_http_error(exc: ProviderError) -> HTTPException:
    """Traduit une erreur de provider en erreur HTTP."""
    if isinstance(exc, ProviderRateLimited):
        return HTTPException(status_code=429, detail=str(exc))
    if isinstance(exc, ProviderTimeout):
        return HTTPException(status_code=504, detail=str(exc))
    return HTTPException(status_code=502, detail=str(exc))


def _fastapi_options() -> dict:
    """Options propres à la version de FastAPI installée.

    Depuis FastAPI 0.165, la télémétrie OpenTelemetry intégrée plante à chaque
    requête avec opentelemetry-api 1.46 (`get_logger() takes 1 positional
    argument`). Le gateway n'envoie pas de télémétrie : on désactive la partie
    logs quand la version de FastAPI le permet.
    """
    if "telemetry" in inspect.signature(FastAPI.__init__).parameters:
        return {"telemetry": {"logs": False}}
    return {}


def create_app(
    engine_factory: Optional[Callable[[Provider], Engine]] = None,
    provider: Optional[Provider] = None,
    db_path: Optional[str] = None,
) -> FastAPI:
    """Construit l'application.

    Paramètres :
        engine_factory: reçoit le provider (déjà journalisé) et renvoie un `Engine`.
                        Par défaut, le moteur provisoire. L'équipe A fournira le sien.
        provider:       provider à utiliser. Par défaut, `FakeProvider`.
        db_path:        fichier SQLite. Par défaut `DB_PATH` ou `socrate.db`.

    Un seul provider est injecté ici : le choix entre SLM et API (routeur
    SLM-first) est du ressort du module 2 et se branchera à cet endroit.
    """
    path = db_path or os.environ.get("DB_PATH", DEFAULT_DB_PATH)
    store = SessionStore(path)
    logged_provider = LoggingProvider(provider or FakeProvider(), store)
    engine = (engine_factory or PlaceholderEngine)(logged_provider)

    app = FastAPI(
        title="SOCRATE gateway",
        version=CONTRACT_VERSION,
        description=_DESCRIPTION,
        **_fastapi_options(),
    )
    app.state.store = store
    app.state.engine = engine

    @app.get("/health", tags=["service"], summary="État du service")
    def health() -> dict:
        return {"status": "ok", "contract_version": CONTRACT_VERSION}

    @app.post(
        "/chat",
        response_model=ChatResponse,
        tags=["chat"],
        summary="Envoyer un message au tuteur",
        description=(
            "Démarre une session (sans `session_id`, avec `code` et `tests`) ou "
            "poursuit une session existante. Renvoie la question du tuteur, le "
            "niveau d'indice et l'identifiant de session."
        ),
        responses=_CHAT_RESPONSES,
    )
    def chat(request: ChatRequest) -> ChatResponse:
        message = request.message.strip()
        if not message:
            raise HTTPException(status_code=422, detail="message must not be empty")

        code_submitted = False
        if request.session_id is None:
            if not request.code or not request.tests:
                raise HTTPException(
                    status_code=422,
                    detail="code and tests are required to start a session",
                )
            state = SessionState(
                session_id=uuid.uuid4().hex, code=request.code, tests=request.tests
            )
        else:
            state = store.get_session(request.session_id)
            if state is None:
                raise HTTPException(status_code=404, detail="unknown session_id")
            updates: dict = {}
            if request.code is not None:
                updates["code"] = request.code
                code_submitted = True
            if request.tests is not None:
                updates["tests"] = request.tests
            if updates:
                state = state.model_copy(update=updates)

        try:
            with session_scope(state.session_id):
                turn = engine.respond(state, message)
        except ProviderError as exc:
            raise _provider_http_error(exc) from exc

        failed_attempt = (
            code_submitted and turn.test_report is not None and not turn.test_report.all_passed
        )
        state = state.model_copy(
            update={
                "history": [
                    *state.history,
                    Message(role="user", content=message),
                    Message(role="assistant", content=turn.reply),
                ],
                "hint_level": turn.hint_level,
                "attempts": state.attempts + (1 if failed_attempt else 0),
                "last_report": turn.test_report or state.last_report,
            }
        )
        store.save_session(state)

        return ChatResponse(
            session_id=state.session_id, turn=turn, escalated=state.escalated
        )

    @app.get(
        "/sessions/{session_id}/cost",
        response_model=Cost,
        tags=["chat"],
        summary="Coût cumulé d'une session",
        responses={404: {"description": "`session_id` inconnu."}},
    )
    def session_cost(session_id: str) -> Cost:
        if store.get_session(session_id) is None:
            raise HTTPException(status_code=404, detail="unknown session_id")
        return store.session_cost(session_id)

    # Interface web : servie à la racine, après toutes les routes de l'API,
    # pour que la page et `/chat` partagent la même adresse (pas de CORS).
    # Montée seulement si le dossier contient un `index.html`.
    app_dir = Path(os.environ.get("APP_DIR", DEFAULT_APP_DIR))
    if (app_dir / "index.html").is_file():
        app.mount("/", StaticFiles(directory=app_dir, html=True), name="web")

    return app


_default_app: Optional[FastAPI] = None


def __getattr__(name: str):
    """Construit `app` au premier accès (utile pour `uvicorn gateway.main:app`)."""
    global _default_app
    if name == "app":
        if _default_app is None:
            _default_app = create_app()
        return _default_app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
