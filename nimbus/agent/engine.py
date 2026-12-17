import json
from nimbus.agent.llm import chat_completion
from nimbus.agent.prompts import SYSTEM_PROMPT
from nimbus.agent.tools import (
    tool_search_knowledge,
    tool_get_account,
    tool_get_service_status,
    tool_get_ticket,
)
from nimbus.storage.db import get_conn
import uuid
from nimbus.agent.memory import remember_fact, recall_facts, delete_fact

TOOLS_SCHEMA = [
    {
    "type": "function",
    "function": {
        "name": "remember_fact",
        "description": "Сохранить факт о пользователе в долговременную память",
        "parameters": {
            "type": "object",
            "properties": {
                "memory_key": {"type": "string", "description": "Ключ факта, например client_os"},
                "value": {"type": "string", "description": "Значение факта"}
            },
            "required": ["memory_key", "value"],
        },
    },
},
{
    "type": "function",
    "function": {
        "name": "recall_facts",
        "description": "Найти сохранённые факты о пользователе",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Поисковый запрос по ключу или значению"}
            },
            "required": [],
        },
    },
},
{
    "type": "function",
    "function": {
        "name": "delete_fact",
        "description": "Удалить факт из памяти пользователя",
        "parameters": {
            "type": "object",
            "properties": {
                "memory_key": {"type": "string"}
            },
            "required": ["memory_key"],
        },
    },
},
{
        "type": "function",
        "function": {
            "name": "search_knowledge",
            "description": "Поиск по базе знаний NimbusDesk",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Поисковый запрос"}
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_account",
            "description": "Получить текущий тариф и параметры организации пользователя",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_service_status",
            "description": "Получить текущее состояние сервиса NimbusDesk",
            "parameters": {
                "type": "object",
                "properties": {
                    "service_id": {"type": "string", "description": "Идентификатор сервиса: upload, auth, search"}
                },
                "required": ["service_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_ticket",
            "description": "Получить состояние обращения пользователя",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "string", "description": "Идентификатор обращения, например T100"}
                },
                "required": ["ticket_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_ticket",
            "description": "Подготовить предложение обращения в поддержку (не создаёт обращение без подтверждения)",
            "parameters": {
                "type": "object",
                "properties": {
                    "service_id": {"type": "string", "description": "upload, auth, search"},
                    "subject": {"type": "string"},
                    "description": {"type": "string"},
                    "priority": {"type": "string", "enum": ["P1", "P2", "P3"]},
                },
                "required": ["service_id", "subject", "description"],
            },
        },
    },
]

def propose_ticket(user_id: str, dialog_id: str, service_id: str, subject: str, description: str, priority: str = "P3") -> dict:
    proposal_id = str(uuid.uuid4())
    content = json.dumps({
        "service_id": service_id,
        "subject": subject,
        "description": description,
        "priority": priority,
    }, ensure_ascii=False)
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO dialogs (dialog_id, user_id) VALUES (%s, %s)
                ON CONFLICT (dialog_id) DO NOTHING
            """, (dialog_id, user_id))
            cur.execute("""
                INSERT INTO proposals (proposal_id, user_id, dialog_id, content)
                VALUES (%s, %s, %s, %s)
            """, (proposal_id, user_id, dialog_id, content))
        conn.commit()
    return {"proposal_id": proposal_id, "message": "Предложение создано. Подтвердите отдельной командой."}

def execute_tool(name: str, args: dict, token: str, user_id: str, dialog_id: str) -> dict:
    if name == "search_knowledge":
        return tool_search_knowledge(args.get("query", ""))
    if name == "get_account":
        return tool_get_account(token)
    if name == "get_service_status":
        return tool_get_service_status(token, args.get("service_id", ""))
    if name == "get_ticket":
        return tool_get_ticket(token, args.get("ticket_id", ""))
    if name == "propose_ticket":
        return propose_ticket(
            user_id,
            dialog_id,
            args.get("service_id", "upload"),
            args.get("subject", ""),
            args.get("description", ""),
            args.get("priority", "P3"),
        )
    if name == "remember_fact":
        return remember_fact(user_id, args.get("memory_key", ""), args.get("value", ""))
    if name == "recall_facts":
        return {"facts": recall_facts(user_id, args.get("query", ""))}
    if name == "delete_fact":
        return delete_fact(user_id, args.get("memory_key", ""))
    return {"error": f"Unknown tool: {name}"}

def run_agent(user_message: str, token: str, user_id: str, dialog_id: str, dialog_history: list[dict] | None = None, max_steps: int = 5) -> dict:
    facts = recall_facts(user_id, query="", limit=5)
    memory_block = ""
    if facts:
        memory_block = "\n\nСохранённые факты о пользователе:\n" + "\n".join(
            f"- {f['memory_key']}: {f['value']}" for f in facts
        )
    messages = [{"role": "system", "content": SYSTEM_PROMPT + memory_block}]
    if dialog_history:
        messages.extend(dialog_history)
    messages.append({"role": "user", "content": user_message})

    tool_trace = []
    for step in range(max_steps):
        msg = chat_completion(messages, tools=TOOLS_SCHEMA)
        if msg.get("tool_calls"):
            messages.append(msg)
            for call in msg["tool_calls"]:
                fn = call["function"]
                name = fn["name"]
                args = json.loads(fn["arguments"] or "{}")
                result = execute_tool(name, args, token, user_id, dialog_id)
                tool_trace.append({"step": step, "tool": name, "args": args, "result": result})
                messages.append({
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "content": json.dumps(result, ensure_ascii=False),
                })
            continue
        content = msg.get("content") or ""
        return {"answer": content, "tool_trace": tool_trace, "steps": step + 1}

    return {"answer": "Превышен лимит шагов агента.", "tool_trace": tool_trace, "steps": max_steps}

