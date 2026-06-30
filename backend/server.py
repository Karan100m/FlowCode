from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Header, Cookie
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import uuid
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone, timedelta
import httpx

from traces import get_trace, list_demo_traces
from python_tracer import trace_python
from cpp_tracer import trace_cpp
from flow_builder import build_flow_graph

# Load env
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

EMERGENT_LLM_KEY = os.environ.get('EMERGENT_LLM_KEY')
EMERGENT_AUTH_SESSION_URL = "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data"

# Mongo
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

app = FastAPI(title="FlowCode AI")
api = APIRouter(prefix="/api")


# ---------- Models ----------
class User(BaseModel):
    user_id: str
    email: str
    name: str
    picture: Optional[str] = None


class Project(BaseModel):
    project_id: str
    user_id: str
    name: str
    language: str
    code: str
    created_at: str
    updated_at: str


class ProjectCreate(BaseModel):
    name: str
    language: str = "python"
    code: str = ""


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    language: Optional[str] = None
    code: Optional[str] = None


class ExecuteRequest(BaseModel):
    language: Optional[str] = "python"
    code: Optional[str] = ""
    demo: Optional[str] = None  # demo key for pre-built traces
    stdin: Optional[str] = ""   # input piped to the user program


class ExplainRequest(BaseModel):
    language: str
    code: str
    line: int
    line_text: str
    context: Optional[str] = None


# ---------- Auth helpers ----------
async def get_current_user(
    request: Request,
    session_token: Optional[str] = Cookie(default=None),
    authorization: Optional[str] = Header(default=None),
) -> User:
    token = session_token
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    sess = await db.user_sessions.find_one({"session_token": token}, {"_id": 0})
    if not sess:
        raise HTTPException(status_code=401, detail="Invalid session")

    expires_at = sess["expires_at"]
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Session expired")

    user_doc = await db.users.find_one({"user_id": sess["user_id"]}, {"_id": 0})
    if not user_doc:
        raise HTTPException(status_code=401, detail="User not found")
    return User(**user_doc)


# ---------- Auth endpoints ----------
@api.post("/auth/session")
async def auth_session(payload: Dict[str, Any], response: Response):
    """Exchange Emergent session_id for an app session cookie."""
    session_id = payload.get("session_id")
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id required")

    async with httpx.AsyncClient(timeout=15.0) as http:
        r = await http.get(EMERGENT_AUTH_SESSION_URL, headers={"X-Session-ID": session_id})
    if r.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid OAuth session")

    data = r.json()
    email = data["email"]
    name = data.get("name", email.split("@")[0])
    picture = data.get("picture")
    session_token = data["session_token"]

    # upsert user by email
    existing = await db.users.find_one({"email": email}, {"_id": 0})
    if existing:
        user_id = existing["user_id"]
        await db.users.update_one(
            {"user_id": user_id},
            {"$set": {"name": name, "picture": picture}},
        )
    else:
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        await db.users.insert_one({
            "user_id": user_id,
            "email": email,
            "name": name,
            "picture": picture,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })

    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    await db.user_sessions.insert_one({
        "user_id": user_id,
        "session_token": session_token,
        "expires_at": expires_at.isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    })

    response.set_cookie(
        key="session_token",
        value=session_token,
        max_age=7 * 24 * 60 * 60,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
    )
    return {
        "user": {"user_id": user_id, "email": email, "name": name, "picture": picture}
    }


@api.get("/auth/me")
async def auth_me(request: Request,
                  session_token: Optional[str] = Cookie(default=None),
                  authorization: Optional[str] = Header(default=None)):
    user = await get_current_user(request, session_token, authorization)
    return user


@api.post("/auth/logout")
async def auth_logout(response: Response,
                      session_token: Optional[str] = Cookie(default=None),
                      authorization: Optional[str] = Header(default=None)):
    token = session_token
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    if token:
        await db.user_sessions.delete_one({"session_token": token})
    response.delete_cookie("session_token", path="/")
    return {"ok": True}


# ---------- Projects ----------
@api.get("/projects")
async def list_projects(request: Request,
                        session_token: Optional[str] = Cookie(default=None),
                        authorization: Optional[str] = Header(default=None)):
    user = await get_current_user(request, session_token, authorization)
    docs = await db.projects.find({"user_id": user.user_id}, {"_id": 0}).sort("updated_at", -1).to_list(200)
    return docs


@api.post("/projects")
async def create_project(payload: ProjectCreate, request: Request,
                         session_token: Optional[str] = Cookie(default=None),
                         authorization: Optional[str] = Header(default=None)):
    user = await get_current_user(request, session_token, authorization)
    now = datetime.now(timezone.utc).isoformat()
    proj = {
        "project_id": f"proj_{uuid.uuid4().hex[:12]}",
        "user_id": user.user_id,
        "name": payload.name,
        "language": payload.language,
        "code": payload.code,
        "created_at": now,
        "updated_at": now,
    }
    await db.projects.insert_one(proj)
    proj.pop("_id", None)
    return proj


@api.get("/projects/{project_id}")
async def get_project(project_id: str, request: Request,
                      session_token: Optional[str] = Cookie(default=None),
                      authorization: Optional[str] = Header(default=None)):
    user = await get_current_user(request, session_token, authorization)
    doc = await db.projects.find_one({"project_id": project_id, "user_id": user.user_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Project not found")
    return doc


@api.patch("/projects/{project_id}")
async def update_project(project_id: str, payload: ProjectUpdate, request: Request,
                         session_token: Optional[str] = Cookie(default=None),
                         authorization: Optional[str] = Header(default=None)):
    user = await get_current_user(request, session_token, authorization)
    update = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not update:
        raise HTTPException(status_code=400, detail="No fields to update")
    update["updated_at"] = datetime.now(timezone.utc).isoformat()
    res = await db.projects.update_one(
        {"project_id": project_id, "user_id": user.user_id},
        {"$set": update},
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Project not found")
    doc = await db.projects.find_one({"project_id": project_id}, {"_id": 0})
    return doc


@api.delete("/projects/{project_id}")
async def delete_project(project_id: str, request: Request,
                         session_token: Optional[str] = Cookie(default=None),
                         authorization: Optional[str] = Header(default=None)):
    user = await get_current_user(request, session_token, authorization)
    res = await db.projects.delete_one({"project_id": project_id, "user_id": user.user_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"ok": True}


@api.post("/projects/{project_id}/share")
async def share_project(project_id: str, request: Request,
                        session_token: Optional[str] = Cookie(default=None),
                        authorization: Optional[str] = Header(default=None)):
    user = await get_current_user(request, session_token, authorization)
    doc = await db.projects.find_one({"project_id": project_id, "user_id": user.user_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Project not found")
    token = doc.get("share_token") or f"shr_{uuid.uuid4().hex[:14]}"
    await db.projects.update_one(
        {"project_id": project_id},
        {"$set": {"share_token": token,
                  "updated_at": datetime.now(timezone.utc).isoformat()}},
    )
    return {"share_token": token}


@api.get("/replay/{share_token}")
async def replay(share_token: str):
    doc = await db.projects.find_one({"share_token": share_token}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Shared project not found")
    return {
        "name": doc.get("name"),
        "language": doc.get("language"),
        "code": doc.get("code"),
        "owner_name": None,  # privacy: don't expose owner
    }


# ---------- Execution traces ----------
@api.get("/demos")
async def get_demos():
    return list_demo_traces()


@api.post("/execute")
async def execute(payload: ExecuteRequest):
    """Phase-2 execution.
    - If `demo` matches a known key, return the pre-built demo trace.
    - If language == 'python' and code is non-empty, run it through the real sys.settrace tracer.
    - Otherwise, fall back to demo trace by language.
    """
    logger.info(
        "execute lang=%s demo=%s code_len=%d stdin_len=%d stdin_preview=%r",
        payload.language, payload.demo, len(payload.code or ""),
        len(payload.stdin or ""), (payload.stdin or "")[:80],
    )
    if payload.demo:
        trace = get_trace(payload.demo, payload.language or "python", payload.code or "")
        # Attach flow graph for python demos so the cinematic engine has nodes to render
        if trace.get("language") == "python" and "flow_graph" not in trace:
            trace = {**trace, "flow_graph": build_flow_graph(trace.get("code", ""))}
        return trace
    code = (payload.code or "").strip()
    lang = (payload.language or "python").lower()
    user_stdin = payload.stdin or ""
    if lang == "python" and code:
        return trace_python(payload.code or "", stdin=user_stdin)
    if lang == "cpp" and code:
        return trace_cpp(payload.code or "", stdin=user_stdin)
    return get_trace("auto", lang, payload.code or "")


# ---------- Explain via Claude Sonnet 4.5 ----------
@api.post("/explain")
async def explain_line(payload: ExplainRequest):
    if not EMERGENT_LLM_KEY:
        raise HTTPException(status_code=500, detail="LLM key missing")
    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage  # local import
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"emergentintegrations not available: {e}")

    system = (
        "You are FlowCode AI's line-by-line code explainer for interview-prep beginners. "
        "Given a single line from a snippet, output a tight markdown answer with these sections:\n"
        "**What it does** (1-2 sentences)\n"
        "**Why it runs now** (control flow reason)\n"
        "**Complexity impact** (e.g. O(1), O(n), 'inside a loop -> multiplies outer cost')\n"
        "**Common mistakes** (1-3 bullets)\n"
        "Be concise. No fluff. Plain markdown only."
    )
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"explain_{uuid.uuid4().hex[:8]}",
        system_message=system,
    ).with_model("anthropic", "claude-sonnet-4-5-20250929")

    user_text = (
        f"Language: {payload.language}\n"
        f"Line {payload.line}: `{payload.line_text}`\n"
        f"Full snippet:\n```\n{payload.code}\n```"
    )

    async def gen():
        try:
            from emergentintegrations.llm.chat import TextDelta, StreamDone
            async for ev in chat.stream_message(UserMessage(text=user_text)):
                if isinstance(ev, TextDelta):
                    yield ev.content
                elif isinstance(ev, StreamDone):
                    break
        except Exception as exc:
            yield f"\n\n_Error: {exc}_"

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------- Health ----------
@api.get("/")
async def root():
    return {"app": "FlowCode AI", "ok": True}


app.include_router(api)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
