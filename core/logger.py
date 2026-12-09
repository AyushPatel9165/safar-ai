import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.guardrails import mask_pii

ROOT_DIR = Path(__file__).resolve().parent.parent
LOG_FILE = ROOT_DIR / "logs" / "agent.log"


def log_tool_call(
    tool_name: str,
    arguments: dict[str, Any] | str,
    result_count: int,
    latency_ms: float,
    error: str | None = None,
) -> None:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "time": datetime.now(timezone.utc).isoformat(),
        "tool": tool_name,
        "arguments": arguments,
        "result_count": result_count,
        "latency_ms": round(latency_ms, 2),
        "error": error,
    }
    line = mask_pii(json.dumps(entry, ensure_ascii=False))
    with LOG_FILE.open("a", encoding="utf-8") as log_file:
        log_file.write(line + "\n")
