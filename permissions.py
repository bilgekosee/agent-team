import hashlib
import hmac
import json
import os

from sqlalchemy.orm import Session

from db import engine, ToolCall
from tools import ALL_TOOLS

# Hangi ajan hangi aracı kullanabilir. Listede olmayan her şey yasak.
AGENT_TOOLS: dict[str, set[str]] = {
    "researcher": {"get_time", "word_count"},
    "writer": {"word_count", "save_note"},
}

# Hangi kullanıcı rolü hangi ajanla konuşabilir.
AGENT_USER_ROLES: dict[str, set[str]] = {
    "researcher": {"user", "admin"},
    "writer": {"admin"},
}


def can_use_agent(user_role: str, agent_name: str) -> bool:
    return user_role in AGENT_USER_ROLES.get(agent_name, set())


def can_use_tool(agent_name: str | None, tool_name: str) -> bool:
    if agent_name is None:
        return False
    return tool_name in AGENT_TOOLS.get(agent_name, set())


def tools_for(agent_name: str) -> list:
    """Birinci kilit: ajana yalnızca izinli araçları ver."""
    return [ALL_TOOLS[name] for name in sorted(AGENT_TOOLS.get(agent_name, set()))]


# Kayda olduğu gibi yazılmasında sakınca olmayan alanlar. Listede olmayan her
# argüman yalnızca özet olarak kaydedilir, içeriği kayıt tablosuna girmez.
SAFE_TO_LOG: dict[str, set[str]] = {
    "save_note": {"title"},
}

LOG_HASH_SECRET = os.getenv("LOG_HASH_SECRET", "").encode()


def summarize_arguments(tool_name: str, arguments: dict) -> dict:
    safe = SAFE_TO_LOG.get(tool_name, set())
    summary = {}
    for key, value in arguments.items():
        if key in safe:
            summary[key] = value
        elif isinstance(value, str):
            digest = hmac.new(LOG_HASH_SECRET, value.encode(), hashlib.sha256).hexdigest()
            summary[key] = {"length": len(value), "hash": digest[:16]}
        else:
            summary[key] = {"type": type(value).__name__}
    return summary


def record_tool_call(user_id, agent_name, tool_name, arguments, allowed) -> None:
    with Session(engine) as session:
        session.add(
            ToolCall(
                user_id=user_id,
                agent_name=agent_name or "unknown",
                tool_name=tool_name,
                arguments=json.dumps(arguments, ensure_ascii=False, default=str),
                allowed=allowed,
            )
        )
        session.commit()


def tool_guard(agent, run_context, function_name, function_call, arguments):
    """İkinci kilit: her araç çağrısı çalışmadan önce buradan geçer.

    Ajana yanlışlıkla izinsiz bir araç verilse bile çağrı burada durur
    ve izin verilsin verilmesin her deneme kaydedilir.
    """
    agent_name = getattr(agent, "name", None)
    user_id = getattr(run_context, "user_id", None)
    user_id = int(user_id) if user_id else None

    allowed = can_use_tool(agent_name, function_name)
    record_tool_call(user_id, agent_name, function_name, summarize_arguments(function_name, arguments), allowed)

    if not allowed:
        return f"Engellendi: {agent_name} ajanının {function_name} aracını kullanma izni yok"
    return function_call(**arguments)
