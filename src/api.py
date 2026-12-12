"""Create AverIA's HTTP API."""

import logging
import os
import re
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from threading import Lock
from time import perf_counter
from typing import Annotated, Literal
from uuid import NAMESPACE_URL, UUID, uuid5

from fastapi import FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints
from starlette.datastructures import Headers
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from . import file_manager
from .auth_routes import AdminUser, CurrentUser, handle_validation_error, router as accounts_router
from .chat_context import SearchTurn, resolve_question, social_reply, technical_history
from .chunk_utils import ALL_VERSIONS, extract_document_revisions, extract_refs
from .config import DB_PATH
from .database import conversations
from .database.db import get_default_db_path, initialize_database
from .indexing import INDEX_LOCK
from .llm import MAX_SOURCES, ModelConfigurationError, ModelProviderError, generate_answer
from .search import hybrid_search
from .text_to_vect import get_embedding_model


logger = logging.getLogger("uvicorn.error").getChild("averia")

DEFAULT_ALLOWED_HOSTS = "localhost,127.0.0.1,10.0.2.2,testserver"
MAX_REQUEST_BYTES = 64 * 1024
MAX_PDF_BYTES = 20 * 1024 * 1024


VehicleVersion = Literal["V1.0", "V1.1", "V2.0"]
ConversationTitle = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]


class RequestSizeLimit:
    """Reject oversized request bodies before they reach the API."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] not in ("POST", "PUT", "PATCH"):
            await self.app(scope, receive, send)
            return

        path = scope["path"]
        is_upload = path == "/api/admin/documents" or path.startswith("/api/admin/documents/")
        limit = MAX_PDF_BYTES + MAX_REQUEST_BYTES if is_upload else MAX_REQUEST_BYTES
        headers = Headers(scope=scope)
        length = headers.get("content-length")
        if length is None and headers.get("transfer-encoding"):
            response = JSONResponse(status_code=411, content={"detail": "Indica la longitud de la petición."})
            await response(scope, receive, send)
            return
        if length is not None:
            try:
                valid_length = length.isascii() and length.isdecimal() and int(length) <= limit
            except ValueError:
                valid_length = False
            if not valid_length:
                response = JSONResponse(
                    status_code=413, content={"detail": "La petición supera el tamaño permitido."},
                )
                await response(scope, receive, send)
                return

        received = 0

        async def receive_limited() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise HTTPException(413, "La petición supera el tamaño permitido.")
            return message

        await self.app(scope, receive_limited, send)


class CreateConversationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: ConversationTitle | None = None
    vehicle_version: VehicleVersion | None = None


class SendMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ]


class UpdateConversationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: ConversationTitle | None = None
    is_archived: StrictBool = False


class ConversationResponse(BaseModel):
    id: int
    title: str | None
    vehicle_version: VehicleVersion | None
    created_at: str
    last_activity_at: str
    is_archived: bool
    is_deleted: bool


class SourceResponse(BaseModel):
    chunk_id: str
    doc_code: str
    document_version: str | None = None
    page_start: int | None
    page_end: int | None
    excerpt: str | None
    score: float | None
    position: int


class MessageResponse(BaseModel):
    id: int
    sender: Literal["user", "assistant"]
    content: str
    created_at: str
    reply_to_message_id: int | None
    model: str | None
    latency_ms: int | None
    error: str | None
    is_useful: bool | None = None
    comment: str | None = None
    sources: list[SourceResponse] = Field(default_factory=list)


class SendMessageResponse(BaseModel):
    user_message: MessageResponse
    assistant_message: MessageResponse
    status: Literal["answered", "needs_clarification", "insufficient_evidence"]


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_useful: StrictBool
    comment: str | None = Field(default=None, max_length=1000)


class AdminConversationResponse(ConversationResponse):
    email: str


class DocumentResponse(BaseModel):
    file_id: UUID
    name: str
    chunk_count: int


class UploadedPDF:
    """Adapt a multipart upload to the document manager's file interface."""

    def __init__(self, upload: UploadFile):
        self.name = (upload.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
        self.file = upload.file
        if not self.name.lower().endswith(".pdf") or not 5 <= len(self.name) <= 180 or "\0" in self.name:
            raise HTTPException(422, "Selecciona un archivo con extensión .pdf y nombre válido.")
        if upload.size is None or upload.size > MAX_PDF_BYTES:
            raise HTTPException(413, "El PDF supera el máximo de 20 MiB.")
        if self.file.read(5) != b"%PDF-":
            raise HTTPException(422, "El archivo no es un PDF válido.")
        self.file.seek(0)

    def getvalue(self) -> bytes:
        return self.file.read()


def _public_document(file_id: str, chunk_count: int) -> DocumentResponse:
    return DocumentResponse(
        file_id=uuid5(NAMESPACE_URL, file_id),
        name=Path(file_id).name,
        chunk_count=chunk_count,
    )


def _pdf_response(pdf: bytes) -> Response:
    return Response(pdf, media_type="application/pdf", headers={"Cache-Control": "private, no-store"})


def _find_sources(
    content: str, *, vehicle_version: VehicleVersion | None, index_path: str | Path,
    top_k: int = MAX_SOURCES,
) -> list[dict]:
    with INDEX_LOCK:
        results = hybrid_search(
            content,
            top_k=top_k,
            db_path=index_path,
            version=vehicle_version,
            max_distance=0.75,
        )

    sources = []
    for result in results:
        source = result["source"]
        sources.append({
            "chunk_id": source["chunk_id"],
            "doc_code": source["doc_code"],
            "document_version": source.get("document_version"),
            "document_status": source.get("status"),
            "applicable_versions": source.get("applicable_versions"),
            "page_start": source["page_start"],
            "page_end": source["page_end"],
            "excerpt": result["text"],
            "score": source["score"],
        })
    return sources


def _retrieve_turn(turn: SearchTurn, *, index_path: str | Path, top_k: int = MAX_SOURCES) -> list[dict]:
    scopes = turn.versions or (None,)
    per_scope, extra = divmod(top_k, len(scopes))
    sources = {}
    with INDEX_LOCK:
        for index, scope in enumerate(scopes):
            limit = per_scope + (index < extra)
            if not limit:
                break
            for source in _find_sources(
                turn.question, vehicle_version=scope, index_path=index_path, top_k=limit,
            ):
                chunk_id = source["chunk_id"]
                if chunk_id not in sources:
                    sources[chunk_id] = source
                    continue
                previous = sources[chunk_id]
                covered = set(previous.get("applicable_versions", ())) | set(source.get("applicable_versions", ()))
                sources[chunk_id] = {
                    **previous,
                    "applicable_versions": [version for version in ALL_VERSIONS if version in covered],
                }
    return list(sources.values())


def _check_revision_scope(turn: SearchTurn, sources: list[dict]) -> dict | None:
    sources_by_doc = {}
    for source in sources:
        if revision := source.get("document_version"):
            revisions = sources_by_doc.setdefault(source["doc_code"], {})
            revisions.setdefault(revision, set()).update(source.get("applicable_versions", ()))

    requested = extract_document_revisions(turn.question)
    for code, revisions in requested.items():
        if missing := revisions - sources_by_doc.get(code, {}).keys():
            return {
                "status": "insufficient_evidence",
                "text": f"No encontré las revisiones solicitadas de {code} "
                        f"({', '.join(sorted(missing))}) para la versión consultada.",
            }

    if turn.versions or re.search(
        r"\b(?:compara\w*|diferencias|qu[eé] cambia|cada versi[oó]n)\b", turn.question, re.I,
    ):
        return None
    for reference in extract_refs(turn.question):
        code = reference.split(">", 1)[0]
        revisions = sources_by_doc.get(code, {})
        if len(revisions) > 1:
            choices = [
                f"rev. {revision} para {', '.join(v for v in ALL_VERSIONS if v in versions)}"
                for revision, versions in sorted(revisions.items())
            ]
            return {
                "status": "needs_clarification",
                "text": f"{code} tiene distintas revisiones según el vehículo ({'; '.join(choices)}). "
                        "¿Tu vehículo es V1.0, V1.1 o V2.0?",
            }
    return None


@contextmanager
def _reserve_turn(state, conversation_id: int):
    with state.turns_lock:
        if conversation_id in state.active_turns:
            raise HTTPException(409, "Ya hay un mensaje en curso en esta conversación.")
        state.active_turns.add(conversation_id)
    try:
        yield
    finally:
        with state.turns_lock:
            state.active_turns.remove(conversation_id)


def _prepare_reply(
    content: str, history: list[dict], *, vehicle_version: VehicleVersion | None,
    index_path: str | Path,
) -> tuple[dict, int]:
    if text := social_reply(content):
        return {"text": text, "status": "answered"}, 201

    history = technical_history(history)
    turn = resolve_question(content, history, vehicle_version)
    if turn.clarification:
        return {"text": turn.clarification, "status": "needs_clarification"}, 201

    started = perf_counter()
    try:
        sources = _retrieve_turn(turn, index_path=index_path)
    except Exception as error:
        logger.warning("Document search failed (%s)", type(error).__name__)
        return {
            "text": "No se pudo consultar el índice documental.",
            "error": "search_unavailable",
        }, 503

    retrieved = perf_counter()
    try:
        if reply := _check_revision_scope(turn, sources):
            return reply, 201
        if not sources:
            return {
                "text": "No he encontrado información suficiente en la documentación para responder con seguridad.",
                "status": "insufficient_evidence",
            }, 201
        version = turn.versions[0] if len(turn.versions) == 1 else None
        return generate_answer(turn.question, sources, history, vehicle_version=version), 201
    except ModelConfigurationError:
        return {
            "text": "El servicio de respuestas no está disponible.",
            "error": "model_not_configured",
        }, 503
    except ModelProviderError as error:
        status_code, text = {
            "provider_timeout": (504, "El modelo tardó demasiado en responder."),
            "provider_rate_limited": (503, "El servicio de respuestas está ocupado. Inténtalo más tarde."),
            "provider_configuration_rejected": (503, "El servicio de respuestas no está disponible."),
        }.get(error.code, (502, "No se pudo obtener una respuesta del modelo."))
        return {"text": text, "error": error.code}, status_code
    finally:
        logger.info(
            "answer_timing retrieval_ms=%d generation_ms=%d sources=%d",
            round((retrieved - started) * 1000), round((perf_counter() - retrieved) * 1000),
            len(sources),
        )


def create_app(
    *, app_db: str | Path | None = None, index_path: str | Path = DB_PATH,
    storage_dir: str | Path = file_manager.STORAGE_DIR,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        path = get_default_db_path() if app_db is None else Path(app_db)
        application.state.app_db = initialize_database(path)
        if os.getenv("AVERIA_WARM_EMBEDDINGS") == "1":
            started = perf_counter()
            get_embedding_model().encode("ThermoDrive")
            logger.info("embeddings_warmup_ms=%d", round((perf_counter() - started) * 1000))
        yield

    application = FastAPI(title="AverIA", lifespan=lifespan)
    application.state.turns_lock = Lock()
    application.state.active_turns = set()
    application.include_router(accounts_router)
    application.add_exception_handler(RequestValidationError, handle_validation_error)

    application.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=[
            host.strip() for host in os.getenv("AVERIA_ALLOWED_HOSTS", DEFAULT_ALLOWED_HOSTS).split(",")
            if host.strip()
        ],
    )

    application.add_middleware(RequestSizeLimit)

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/api/conversations", response_model=list[ConversationResponse])
    def list_chats(request: Request, user: CurrentUser) -> list[dict]:
        return conversations.list_conversations(user["id"], path=request.app.state.app_db)

    @application.post(
        "/api/conversations", status_code=201, response_model=ConversationResponse,
    )
    def create_chat(data: CreateConversationRequest, request: Request, user: CurrentUser) -> dict:
        path = request.app.state.app_db
        user_id = user["id"]
        chat_id = conversations.create_conversation(
            user_id,
            title=data.title,
            vehicle_version=data.vehicle_version,
            path=path,
        )
        chat = conversations.get_visible_conversation(chat_id, user_id, path=path)
        if chat is None:
            raise HTTPException(404, "La conversación no está disponible.")
        return chat

    @application.get(
        "/api/conversations/{conversation_id}/messages",
        response_model=list[MessageResponse],
    )
    def list_messages(conversation_id: int, request: Request, user: CurrentUser) -> list[dict]:
        history = conversations.get_history(
            conversation_id,
            user_id=user["id"],
            path=request.app.state.app_db,
        )
        if history is None:
            raise HTTPException(404, "La conversación no está disponible.")
        return history

    @application.get(
        "/api/conversations/{conversation_id}/messages/{message_id}/sources/{position}/pdf",
        response_class=Response,
    )
    def cited_pdf(
        conversation_id: int, message_id: int, position: int, request: Request, user: CurrentUser,
    ) -> Response:
        chunk_id = conversations.get_source_chunk(
            conversation_id, message_id, position, user["id"], path=request.app.state.app_db,
        )
        if chunk_id is None:
            raise HTTPException(404, "La fuente no está disponible.")
        try:
            pdf = file_manager.read_cited_pdf(chunk_id, db_path=index_path, storage_dir=storage_dir)
        except FileNotFoundError:
            raise HTTPException(404, "El PDF de esta cita ya no está disponible.") from None
        return _pdf_response(pdf)

    @application.post(
        "/api/conversations/{conversation_id}/messages",
        status_code=201,
        response_model=SendMessageResponse,
    )
    def send_message(
        conversation_id: int, data: SendMessageRequest, request: Request, user: CurrentUser,
    ) -> dict:
        state = request.app.state
        path = state.app_db
        user_id = user["id"]
        chat = conversations.get_visible_conversation(conversation_id, user_id, path=path)
        if chat is None:
            raise HTTPException(404, "La conversación no está disponible.")

        with _reserve_turn(state, conversation_id):
            history = conversations.get_recent_context(conversation_id, user_id, path=path)
            user_message = conversations.save_user_message(
                conversation_id, user_id, data.content, path=path,
            )
            if user_message is None:
                raise HTTPException(404, "La conversación no está disponible.")

            started_at = perf_counter()
            reply, status_code = _prepare_reply(
                data.content, history, vehicle_version=chat["vehicle_version"], index_path=index_path,
            )
            assistant_message = conversations.save_assistant_response(
                conversation_id,
                user_id,
                user_message["id"],
                reply["text"],
                sources=reply.get("sources", []),
                model=reply.get("model"),
                latency_ms=round((perf_counter() - started_at) * 1000),
                error=reply.get("error"),
                status=reply.get("status"),
                path=path,
            )
            if assistant_message is None:
                raise HTTPException(404, "La conversación no está disponible.")
            if status_code != 201:
                raise HTTPException(status_code, reply["text"])

            return {
                "user_message": user_message,
                "assistant_message": assistant_message,
                "status": reply["status"],
            }

    @application.patch(
        "/api/conversations/{conversation_id}",
        response_model=ConversationResponse,
    )
    def update_chat(
        conversation_id: int, data: UpdateConversationRequest, request: Request, user: CurrentUser,
    ) -> dict:
        if data.title is None and not data.is_archived:
            raise HTTPException(422, "Envía un título nuevo o elige archivar la conversación.")

        chat = conversations.update_conversation(
            conversation_id,
            user["id"],
            title=data.title,
            is_archived=data.is_archived,
            path=request.app.state.app_db,
        )
        if chat is None:
            raise HTTPException(404, "La conversación no está disponible.")
        return chat

    @application.delete("/api/conversations/{conversation_id}", status_code=204)
    def delete_chat(conversation_id: int, request: Request, user: CurrentUser) -> Response:
        chat = conversations.update_conversation(
            conversation_id,
            user["id"],
            is_deleted=True,
            path=request.app.state.app_db,
        )
        if chat is None:
            raise HTTPException(404, "La conversación no está disponible.")
        return Response(status_code=204)

    @application.put("/api/messages/{message_id}/feedback", status_code=204)
    def set_feedback(
        message_id: int, data: FeedbackRequest, request: Request, user: CurrentUser,
    ) -> Response:
        updated = conversations.rate_response(
            message_id, user["id"], data.is_useful,
            comment=data.comment, path=request.app.state.app_db,
        )
        if not updated:
            raise HTTPException(404, "La respuesta no está disponible.")
        return Response(status_code=204)

    @application.get("/api/admin/conversations", response_model=list[AdminConversationResponse])
    def list_audit_chats(request: Request, admin: AdminUser) -> list[dict]:
        chats = conversations.list_all_conversations(admin["id"], path=request.app.state.app_db)
        if chats is None:
            raise HTTPException(403, "Se requiere una cuenta de administrador.")
        return chats

    @application.get(
        "/api/admin/conversations/{conversation_id}/messages",
        response_model=list[MessageResponse],
    )
    def list_audit_messages(conversation_id: int, request: Request, admin: AdminUser) -> list[dict]:
        history = conversations.get_admin_history(
            conversation_id, admin_id=admin["id"], path=request.app.state.app_db,
        )
        if history is None:
            raise HTTPException(404, "La conversación no está disponible.")
        return history

    def get_document_id(file_id: UUID) -> str:
        for document in file_manager.list_documents(storage_dir=storage_dir, db_path=index_path):
            if uuid5(NAMESPACE_URL, document["file_id"]) == file_id:
                return document["file_id"]
        raise HTTPException(404, "El PDF gestionado no existe.")

    def store_pdf(file: UploadFile, file_id: str | None = None) -> DocumentResponse:
        pdf = UploadedPDF(file)
        try:
            if file_id is None:
                result = file_manager.add_document(pdf, db_path=index_path, storage_dir=storage_dir)
            else:
                result = file_manager.replace_document(
                    file_id, pdf, db_path=index_path, storage_dir=storage_dir,
                )
        except FileNotFoundError:
            raise HTTPException(404, "El PDF gestionado no existe.") from None
        except ValueError as error:
            detail = str(error)
            if detail.startswith("No se pudo extraer texto de"):
                detail = "No se pudo extraer texto del PDF."
            raise HTTPException(422, detail) from None
        return _public_document(result["file_id"], result["chunk_count"])

    @application.get("/api/admin/documents", response_model=list[DocumentResponse])
    def list_pdfs(_admin: AdminUser) -> list[DocumentResponse]:
        return [
            _public_document(document["file_id"], document["chunk_count"])
            for document in file_manager.list_documents(storage_dir=storage_dir, db_path=index_path)
        ]

    @application.post("/api/admin/documents", status_code=201, response_model=DocumentResponse)
    def upload_pdf(_admin: AdminUser, file: Annotated[UploadFile, File()]) -> DocumentResponse:
        return store_pdf(file)

    @application.get("/api/admin/documents/{file_id}/pdf", response_class=Response)
    def managed_pdf(file_id: UUID, _admin: AdminUser) -> Response:
        try:
            pdf = file_manager.read_managed_pdf(get_document_id(file_id), storage_dir=storage_dir)
        except FileNotFoundError:
            raise HTTPException(404, "El PDF gestionado no existe.") from None
        return _pdf_response(pdf)

    @application.put("/api/admin/documents/{file_id}", response_model=DocumentResponse)
    def replace_pdf(
        file_id: UUID, _admin: AdminUser, file: Annotated[UploadFile, File()],
    ) -> DocumentResponse:
        return store_pdf(file, get_document_id(file_id))

    @application.delete("/api/admin/documents/{file_id}", status_code=204)
    def delete_pdf(file_id: UUID, _admin: AdminUser) -> Response:
        file_manager.delete_document(get_document_id(file_id), db_path=index_path, storage_dir=storage_dir)
        return Response(status_code=204)

    return application


app = create_app()
