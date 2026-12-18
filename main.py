import logging
from dotenv import load_dotenv
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from agno.agent import Agent
from agno.models.google import Gemini
from agno.run.base import RunStatus

from db import engine, Base, User, Conversation, ToolCall
from auth import hash_password, verify_password, create_token, get_current_user
from permissions import AGENT_TOOLS, can_use_agent, tools_for, tool_guard

load_dotenv()

logging.basicConfig(
    filename="server.log",
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
log = logging.getLogger("agent-team")

Base.metadata.create_all(engine)

app = FastAPI()

INSTRUCTIONS = {
    "researcher": "Sen kısa ve net cevap veren bir araştırma asistanısın",
    "writer": "Sen kullanıcının istediği notları kaydeden bir yazı asistanısın",
}


def build_agent(name: str) -> Agent:
    return Agent(
        name=name,
        # Zaman sınırı olmayan bir model çağrısı sunucuyu sonsuza kadar bekletebilir
        model=Gemini(id="gemini-3.6-flash", timeout=45, retries=1),
        instructions=INSTRUCTIONS[name],
        tools=tools_for(name),
        tool_hooks=[tool_guard],
    )


AGENTS = {name: build_agent(name) for name in AGENT_TOOLS}


class RegisterRequest(BaseModel):
    username: str
    password: str


class AskRequest(BaseModel):
    question: str


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Bu işlem için admin olmalısın")
    return current_user


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest):
    if len(body.password) < 8:
        raise HTTPException(status_code=400, detail="Şifre en az 8 karakter olmalı")

    with Session(engine) as session:
        existing = session.scalar(select(User).where(User.username == body.username))
        if existing:
            raise HTTPException(status_code=409, detail="Bu kullanıcı adı alınmış")

        user = User(username=body.username, password_hash=hash_password(body.password))
        session.add(user)
        session.commit()
        return {"id": user.id, "username": user.username, "role": user.role}


@app.post("/login")
def login(form: OAuth2PasswordRequestForm = Depends()):
    with Session(engine) as session:
        user = session.scalar(select(User).where(User.username == form.username))

    if user is None or not verify_password(form.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Kullanıcı adı ya da şifre yanlış")

    return {"access_token": create_token(user.id), "token_type": "bearer"}


@app.get("/me")
def me(current_user: User = Depends(get_current_user)):
    return {"id": current_user.id, "username": current_user.username, "role": current_user.role}


@app.get("/agents")
def list_agents(current_user: User = Depends(get_current_user)):
    return [
        {"name": name, "tools": sorted(tools)}
        for name, tools in AGENT_TOOLS.items()
        if can_use_agent(current_user.role, name)
    ]


@app.post("/agents/{agent_name}/ask")
def ask_agent(agent_name: str, body: AskRequest, current_user: User = Depends(get_current_user)):
    if agent_name not in AGENTS:
        raise HTTPException(status_code=404, detail="Böyle bir ajan yok")
    if not can_use_agent(current_user.role, agent_name):
        raise HTTPException(status_code=403, detail="Bu ajanı kullanma iznin yok")

    log.info("ask start agent=%s user=%s", agent_name, current_user.id)
    try:
        result = AGENTS[agent_name].run(body.question, user_id=str(current_user.id))
    except Exception:
        log.exception("ask failed agent=%s", agent_name)
        raise
    log.info("ask done agent=%s status=%s", agent_name, getattr(result, "status", None))

    # Model hata verdiyse bunu cevap gibi kaydetme, kullanıcıya açıkça söyle
    if result.status == RunStatus.error:
        raise HTTPException(status_code=503, detail="Model şu an cevap vermiyor, biraz sonra tekrar dene")

    with Session(engine) as session:
        session.add(
            Conversation(
                user_id=current_user.id,
                agent_name=agent_name,
                question=body.question,
                answer=result.content,
            )
        )
        session.commit()

    return {"agent": agent_name, "answer": result.content}


@app.post("/ask")
def ask(body: AskRequest, current_user: User = Depends(get_current_user)):
    """Eski adres, 3. bölümle uyumlu kalsın diye researcher ajanına gider."""
    return ask_agent("researcher", body, current_user)


@app.get("/tool-calls")
def tool_calls(admin: User = Depends(require_admin)):
    with Session(engine) as session:
        rows = session.scalars(select(ToolCall).order_by(ToolCall.id.desc()).limit(50)).all()
    return [
        {
            "id": r.id,
            "user_id": r.user_id,
            "agent": r.agent_name,
            "tool": r.tool_name,
            "arguments": r.arguments,
            "allowed": r.allowed,
            "created_at": r.created_at,
        }
        for r in rows
    ]
