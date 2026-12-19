import ast
import logging
import operator

from . import workspace
from .library import search_documents
from .memory import get_store

log = logging.getLogger("agent")


# ---------- safe calculator (no eval) ----------

_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.USub: operator.neg,
}


def _eval_node(node):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval_node(node.left), _eval_node(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval_node(node.operand))
    raise ValueError("Unsupported expression")


def calculate(expression: str) -> str:
    try:
        if len(expression) > 256:
            raise ValueError
        tree = ast.parse(expression, mode="eval")
        return str(_eval_node(tree.body))
    except (ValueError, ArithmeticError, SyntaxError, RecursionError, TypeError):
        return "Error: only numbers and + - * / % ( ) are supported."


# ---------- notes and memory ----------


def save_note(text: str) -> str:
    workspace.add("notes", text)
    return "Note saved."


def search_notes(keyword: str) -> str:
    hits = [
        r["text"]
        for r in workspace.records("notes")
        if keyword.casefold() in r["text"].casefold()
    ]
    return "\n".join(hits[:12])[:4000] or "No matching notes."


def add_task(text: str) -> str:
    workspace.add("tasks", text)
    return "Task added."


def list_tasks(status: str) -> str:
    if status not in ("open", "all"):
        return "Error: choose open or all."
    tasks = [
        r["text"]
        for r in workspace.records("tasks")
        if status == "all" or not r["done"]
    ]
    return "\n".join(tasks)[:4000] or "No tasks."


def create_card(card: str) -> str:
    question, _, answer = card.partition("|")
    if not question.strip() or not answer.strip():
        return "Error: use Question | Answer."
    workspace.add("cards", question, answer)
    return "Flashcard saved."


def remember_fact(fact: str) -> str:
    get_store().add_fact(fact)
    return "Fact remembered."


TOOL_FUNCTIONS = {
    "search_documents": search_documents,
    "add_task": add_task,
    "list_tasks": list_tasks,
    "create_card": create_card,
    "save_note": save_note,
    "search_notes": search_notes,
    "calculate": calculate,
    "remember_fact": remember_fact,
}


def _make_tool(name, description, param, param_description):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {
                    param: {"type": "string", "description": param_description}
                },
                "required": [param],
            },
        },
    }


TOOLS = [
    _make_tool(
        "search_documents",
        "Search uploaded documents and cite matching passages.",
        "query",
        "Search terms",
    ),
    _make_tool("add_task", "Add a study task.", "text", "Task description"),
    _make_tool("list_tasks", "List study tasks.", "status", "open or all"),
    _make_tool("create_card", "Save a flashcard.", "card", "Question | Answer"),
    _make_tool(
        "save_note", "Save a note or reminder for the user.", "text", "The note."
    ),
    _make_tool(
        "search_notes",
        "Search saved notes for a keyword.",
        "keyword",
        "Word to look for.",
    ),
    _make_tool(
        "calculate",
        "Calculate a math expression like '23 * 4 + 1'.",
        "expression",
        "The expression.",
    ),
    _make_tool(
        "remember_fact",
        "Permanently remember a lasting fact about the user.",
        "fact",
        "One short fact.",
    ),
]


def run_tool(name, args):
    """Run a tool safely. A broken tool must never crash the agent."""
    func = TOOL_FUNCTIONS.get(name)
    if func is None:
        return f"Error: unknown tool {name}"
    try:
        if not isinstance(args, dict) or not all(
            isinstance(v, str) and 0 < len(v.strip()) <= 4000 for v in args.values()
        ):
            return "Error: invalid tool input."
        return func(**args)
    except TypeError as e:
        return f"Error: bad arguments ({e})"
    except Exception:
        log.exception("Tool %s failed", name)
        return "Error: tool unavailable."


COMMANDS = {
    "/docs": ("search_documents", "query"),
    "/calc": ("calculate", "expression"),
    "/task": ("add_task", "text"),
    "/tasks": ("list_tasks", "status"),
    "/note": ("save_note", "text"),
    "/find": ("search_notes", "keyword"),
    "/card": ("create_card", "card"),
    "/remember": ("remember_fact", "fact"),
}


def local_command(query):
    command, _, value = query.partition(" ")
    if command not in COMMANDS:
        return "Error: choose " + ", ".join(COMMANDS), []
    name, param = COMMANDS[command]
    if command == "/tasks" and not value:
        value = "open"
    result = run_tool(name, {param: value})
    return result, [name + (" · failed" if result.startswith("Error:") else " · done")]
