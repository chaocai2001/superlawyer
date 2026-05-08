from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class LocalTraceLogger:
    def __init__(self, trace_file: str | None = None):
        self.trace_path = Path(trace_file) if trace_file else None
        if self.trace_path:
            self.trace_path.parent.mkdir(parents=True, exist_ok=True)

    @property
    def enabled(self) -> bool:
        return self.trace_path is not None

    def log_event(self, event_type: str, payload: dict[str, Any]) -> None:
        if not self.trace_path:
            return
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": event_type,
            "payload": self._safe(payload),
        }
        with self.trace_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    def step_callback(self, step: Any) -> None:
        self.log_event("agent_step", {"step": step})

    def task_callback(self, task_output: Any) -> None:
        self.log_event("task_complete", {"task_output": task_output})

    def log_submission(self, submission: Any) -> None:
        self.log_event("submission", {"submission": submission})

    def log_result(self, result: Any) -> None:
        self.log_event("crew_result", {"result": result})

    def log_fallback(self, reason: str) -> None:
        self.log_event("fallback", {"reason": reason})

    def _safe(self, value: Any) -> Any:
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, Path):
            return str(value)
        if isinstance(value, dict):
            return {str(k): self._safe(v) for k, v in value.items()}
        if isinstance(value, (list, tuple, set)):
            return [self._safe(item) for item in value]
        if hasattr(value, "model_dump"):
            return self._safe(value.model_dump())
        if hasattr(value, "json_dict") and getattr(value, "json_dict"):
            return self._safe(getattr(value, "json_dict"))
        if hasattr(value, "raw"):
            payload = {
                "type": value.__class__.__name__,
                "raw": getattr(value, "raw", None),
                "agent": getattr(value, "agent", None),
                "summary": getattr(value, "summary", None),
                "output_format": str(getattr(value, "output_format", "")),
            }
            if hasattr(value, "tasks_output"):
                payload["tasks_output"] = self._safe(getattr(value, "tasks_output"))
            if hasattr(value, "token_usage"):
                payload["token_usage"] = self._safe(getattr(value, "token_usage"))
            return payload
        if hasattr(value, "__dict__"):
            raw = {k: v for k, v in vars(value).items() if not k.startswith("_")}
            if raw:
                return self._safe(raw)
        return str(value)
