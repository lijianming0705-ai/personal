from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, AsyncIterator

DEFAULT_AGY_MODEL = "gemini-4-neon-high"
MAX_PROMPT_CHARS = 24000
MIN_MENTOR_HEADER_CHARS = 8000

PRESET_AGY_MODELS: list[dict[str, str]] = [
    {"id": "gemini-4-neon-high", "label": "Gemini Neon (High)"},
    {"id": "gemini-4-neon-xhigh", "label": "Gemini Neon (XHigh)"},
    {"id": "gemini-4-neon-medium", "label": "Gemini Neon (Medium)"},
    {"id": "gemini-4-neon-low", "label": "Gemini Neon (Low)"},
    {"id": "gemini-4-carbon-high", "label": "Gemini Carbon (High)"},
    {"id": "gemini-4-carbon-medium", "label": "Gemini Carbon (Medium)"},
    {"id": "gemini-4-carbon-low", "label": "Gemini Carbon (Low)"},
    {"id": "gemini-helium-high", "label": "Gemini Helium (High)"},
    {"id": "gemini-4-hydrogen-high", "label": "Gemini Hydrogen (High)"},
    {"id": "gemini-pro-orchestrator-neon", "label": "Orchestrator (Neon)"},
    {"id": "claude-opus-5-5-high", "label": "Claude Opus 5.5 (High)"},
    {"id": "claude-sonnet-5-5-high", "label": "Claude Sonnet 5.5 (High)"},
]

_MODEL_ALIAS_MAP: dict[str, str] = {
    "neon4": "gemini-4-neon-high",
    "neon-4": "gemini-4-neon-high",
    "neon4-high": "gemini-4-neon-high",
    "neon-4-high": "gemini-4-neon-high",
    "gemini4-neon-high": "gemini-4-neon-high",
    "gemini-4-neon": "gemini-4-neon-high",
    "neon4-xhigh": "gemini-4-neon-xhigh",
    "neon-4-xhigh": "gemini-4-neon-xhigh",
    "gemini4-neon-xhigh": "gemini-4-neon-xhigh",
    "neon4-medium": "gemini-4-neon-medium",
    "neon-4-medium": "gemini-4-neon-medium",
    "gemini4-neon-medium": "gemini-4-neon-medium",
    "neon4-low": "gemini-4-neon-low",
    "neon-4-low": "gemini-4-neon-low",
    "gemini4-neon-low": "gemini-4-neon-low",
    "carbon4": "gemini-4-carbon-high",
    "carbon4-high": "gemini-4-carbon-high",
    "carbon4-medium": "gemini-4-carbon-medium",
    "carbon4-low": "gemini-4-carbon-low",
    "helium-high": "gemini-helium-high",
    "hydrogen-high": "gemini-4-hydrogen-high",
    "orchestrator-neon": "gemini-pro-orchestrator-neon",
}

_THOUGHT_TAG_RE = re.compile(r"<nanobot_thought>(.*?)</nanobot_thought>", re.DOTALL | re.IGNORECASE)
_TOOL_CALL_TAG_RE = re.compile(r"<nanobot_tool_calls>(.*?)</nanobot_tool_calls>", re.DOTALL | re.IGNORECASE)


def normalize_agy_model(model: str | None) -> str:
    raw = (model or "").strip()
    if not raw:
        env_default = os.environ.get("AGY_DEFAULT_MODEL", "").strip()
        raw = env_default or DEFAULT_AGY_MODEL

    lowered = raw.lower()
    for prefix in ("antigravity_cli/", "agy/", "antigravity/"):
        if lowered.startswith(prefix):
            raw = raw[len(prefix) :].strip()
            lowered = raw.lower()

    if lowered in _MODEL_ALIAS_MAP:
        return _MODEL_ALIAS_MAP[lowered]
    return raw


def _allow_custom_binary() -> bool:
    return os.environ.get("ALLOW_CUSTOM_AGY_BINARY", "false").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def resolve_agy_binary(custom_path: str | None = None) -> str | None:
    if custom_path and str(custom_path).strip() and _allow_custom_binary():
        candidate = Path(str(custom_path).strip()).expanduser()
        if candidate.is_file():
            return str(candidate.resolve())

    for exe_name in ("agy.EXE", "agy.exe", "agy"):
        found = shutil.which(exe_name)
        if found:
            return found

    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app_data:
        for rel in ("agy/bin/agy.EXE", "agy/bin/agy.exe"):
            cand = Path(local_app_data) / rel
            if cand.is_file():
                return str(cand)

    home_cand = Path.home() / "AppData" / "Local" / "agy" / "bin" / "agy.EXE"
    if home_cand.is_file():
        return str(home_cand)

    return None


def list_agy_models(custom_path: str | None = None) -> list[dict[str, str]]:
    binary = resolve_agy_binary(custom_path)
    if not binary:
        return list(PRESET_AGY_MODELS)

    try:
        proc = subprocess.run(
            [binary, "models"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8,
        )
        if proc.returncode == 0 and proc.stdout:
            parsed: list[dict[str, str]] = []
            seen: set[str] = set()
            for line in proc.stdout.splitlines():
                stripped = line.strip()
                if not stripped or stripped.lower().startswith("fetching"):
                    continue
                if "\t" in stripped:
                    mid, label = stripped.split("\t", 1)
                else:
                    parts = stripped.split(None, 1)
                    mid = parts[0]
                    label = parts[1] if len(parts) > 1 else parts[0]
                mid = mid.strip()
                if mid and mid not in seen and re.match(r"^[a-zA-Z0-9._-]+$", mid):
                    seen.add(mid)
                    parsed.append({"id": mid, "label": label.strip() or mid})
            if parsed:
                return parsed
    except Exception:
        pass
    return list(PRESET_AGY_MODELS)


def get_agy_timeout_s(override: int | float | None = None) -> float:
    if override is not None:
        try:
            return max(5.0, float(override))
        except (TypeError, ValueError):
            pass
    raw = os.environ.get("AGY_TIMEOUT_S", "120").strip()
    try:
        return max(5.0, float(raw))
    except ValueError:
        return 120.0


def _format_decision_tools_block(tools: list[dict[str, Any]] | None) -> str:
    default_tools = [
        {
            "name": "weighted_decision_matrix",
            "description": "Evaluate mutually exclusive options with swing-weighted criteria (weights normalized to sum 1.0).",
            "parameters": {
                "criteria": [{"name": "string", "weight": "float"}],
                "options": [{"name": "string", "scores": {"criterion": "0-10"}, "pros": ["string"], "cons": ["string"], "fit_scenario": "string"}],
            },
        },
        {
            "name": "risk_roi_evaluator",
            "description": "Compute ROI index, recommended confidence, and posture (cautious/phased/decisive) from 1-10 metrics.",
            "parameters": {
                "option_name": "string",
                "expected_upside": "1-10",
                "resource_cost": "1-10",
                "risk_level": "1-10",
                "reversibility": "1-10",
                "risks": [{"risk": "string", "mitigation": "string"}],
            },
        },
        {
            "name": "save_decision_record",
            "description": "Persist the final structured decision verdict and confidence.",
            "parameters": {
                "title": "string",
                "category": "string",
                "recommended_option": "string",
                "confidence": "0-100",
                "verdict": "string",
            },
        },
    ]
    tool_defs = tools if tools else default_tools
    return (
        "<available_tools>\n"
        + json.dumps(tool_defs, ensure_ascii=False, indent=2)
        + "\n</available_tools>\n\n"
        "<tool_protocol>\n"
        "You may think inside <nanobot_thought>...</nanobot_thought>.\n"
        "To invoke tools, emit a JSON array inside <nanobot_tool_calls>[{\"name\": \"...\", \"arguments\": {...}}]</nanobot_tool_calls>.\n"
        "After tool outputs or direct synthesis, provide a crisp final ```json ... ``` decision summary block containing "
        "title, category, criteria, options, risk_roi, recommended_option, confidence, verdict, action_plan, pre_mortem_causes, and stop_loss_gates.\n"
        "</tool_protocol>"
    )


def build_prompt(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None = None,
    mode: str = "decision",
    max_chars: int = MAX_PROMPT_CHARS,
) -> str:
    """Build a single Windows-safe <=24KB prompt preserving mode-specific headers."""
    mode_norm = (mode or "decision").strip().lower()
    sys_parts: list[str] = []
    history_parts: list[str] = []

    for msg in messages or []:
        role = str(msg.get("role") or "user").strip().lower()
        content = str(msg.get("content") or "").strip()
        if not content:
            continue
        if role == "system":
            sys_parts.append(content)
        else:
            label = "USER" if role == "user" else ("ASSISTANT" if role == "assistant" else role.upper())
            history_parts.append(f"[{label}]\n{content}")

    system_header = "\n\n".join(sys_parts).strip()

    if mode_norm == "mentor":
        # Mentor mode: NO <nanobot_tool_calls>, NO forced decision JSON output.
        # Reserve at least MIN_MENTOR_HEADER_CHARS (8,000) for system prompt + stage directives + <rag_evidence>.
        header_budget = max(MIN_MENTOR_HEADER_CHARS, min(max_chars - 2000, len(system_header) + 64))
        if len(system_header) > header_budget:
            system_header = system_header[: header_budget - 32] + "\n...[context truncated]"

        header_block = f"<system_instructions>\n{system_header}\n</system_instructions>"
        remaining = max(512, max_chars - len(header_block) - 32)
        body_block = _fit_history_to_budget(history_parts, remaining)
        prompt = f"{header_block}\n\n{body_block}".strip()
        return prompt[:max_chars]

    # Decision mode: include tool definitions & <nanobot_thought> / <nanobot_tool_calls> protocol
    tool_block = _format_decision_tools_block(tools)
    header_parts = [p for p in (system_header, tool_block) if p]
    header_block = "\n\n".join(header_parts)
    if len(header_block) > max_chars - 1500:
        avail_sys = max(2000, max_chars - len(tool_block) - 1800)
        if len(system_header) > avail_sys:
            system_header = system_header[: avail_sys - 32] + "\n...[system truncated]"
        header_block = "\n\n".join([p for p in (system_header, tool_block) if p])

    remaining = max(512, max_chars - len(header_block) - 32)
    body_block = _fit_history_to_budget(history_parts, remaining)
    prompt = f"{header_block}\n\n{body_block}".strip()
    return prompt[:max_chars]


def _fit_history_to_budget(history_parts: list[str], budget: int) -> str:
    if not history_parts:
        return ""
    # Always keep the latest user turn, trimming older turns from the front if needed
    kept: list[str] = []
    used = 0
    for part in reversed(history_parts):
        cost = len(part) + (2 if kept else 0)
        if used + cost <= budget:
            kept.append(part)
            used += cost
        elif not kept:
            kept.append(part[-budget:])
            break
        else:
            break
    kept.reverse()
    return "\n\n".join(kept)


class StreamTagBuffer:
    """Incremental tag-state machine preventing partial <nanobot_thought> / <nanobot_tool_calls> leakage."""

    OPEN_THOUGHT = "<nanobot_thought>"
    CLOSE_THOUGHT = "</nanobot_thought>"
    OPEN_TOOLS = "<nanobot_tool_calls>"
    CLOSE_TOOLS = "</nanobot_tool_calls>"

    def __init__(self) -> None:
        self.state = "text"  # "text" | "thought" | "tool_calls"
        self.buf = ""
        self.tool_call_blocks: list[str] = []
        self._tool_acc = ""

    def _longest_partial_suffix(self, text: str, tags: tuple[str, ...]) -> int:
        lower = text.lower()
        max_hold = 0
        for tag in tags:
            t_len = len(tag)
            check_len = min(len(lower), t_len - 1)
            for k in range(check_len, 0, -1):
                if tag.startswith(lower[-k:]):
                    if k > max_hold:
                        max_hold = k
                    break
        return max_hold

    def feed(self, chunk: str) -> list[tuple[str, str]]:
        if not chunk:
            return []
        self.buf += chunk
        events: list[tuple[str, str]] = []

        while self.buf:
            lower = self.buf.lower()
            if self.state == "text":
                idx_th = lower.find(self.OPEN_THOUGHT)
                idx_tc = lower.find(self.OPEN_TOOLS)
                candidates = [(i, kind) for i, kind in ((idx_th, "thought"), (idx_tc, "tool_calls")) if i >= 0]
                if candidates:
                    idx, kind = min(candidates, key=lambda x: x[0])
                    if idx > 0:
                        events.append(("text", self.buf[:idx]))
                    tag_len = len(self.OPEN_THOUGHT if kind == "thought" else self.OPEN_TOOLS)
                    self.buf = self.buf[idx + tag_len :]
                    self.state = kind
                    if kind == "tool_calls":
                        self._tool_acc = ""
                    continue

                hold = self._longest_partial_suffix(self.buf, (self.OPEN_THOUGHT, self.OPEN_TOOLS))
                emit_len = len(self.buf) - hold
                if emit_len > 0:
                    events.append(("text", self.buf[:emit_len]))
                    self.buf = self.buf[emit_len:]
                break

            elif self.state == "thought":
                idx_close = lower.find(self.CLOSE_THOUGHT)
                if idx_close >= 0:
                    if idx_close > 0:
                        events.append(("thought", self.buf[:idx_close]))
                    self.buf = self.buf[idx_close + len(self.CLOSE_THOUGHT) :]
                    self.state = "text"
                    continue
                hold = self._longest_partial_suffix(self.buf, (self.CLOSE_THOUGHT,))
                emit_len = len(self.buf) - hold
                if emit_len > 0:
                    events.append(("thought", self.buf[:emit_len]))
                    self.buf = self.buf[emit_len:]
                break

            elif self.state == "tool_calls":
                idx_close = lower.find(self.CLOSE_TOOLS)
                if idx_close >= 0:
                    self._tool_acc += self.buf[:idx_close]
                    self.tool_call_blocks.append(self._tool_acc.strip())
                    events.append(("tool_calls_raw", self._tool_acc.strip()))
                    self._tool_acc = ""
                    self.buf = self.buf[idx_close + len(self.CLOSE_TOOLS) :]
                    self.state = "text"
                    continue
                hold = self._longest_partial_suffix(self.buf, (self.CLOSE_TOOLS,))
                emit_len = len(self.buf) - hold
                if emit_len > 0:
                    self._tool_acc += self.buf[:emit_len]
                    self.buf = self.buf[emit_len:]
                break

        return events

    def flush(self) -> list[tuple[str, str]]:
        events: list[tuple[str, str]] = []
        if not self.buf and not self._tool_acc:
            return events
        if self.state == "text" and self.buf:
            events.append(("text", self.buf))
        elif self.state == "thought" and self.buf:
            events.append(("thought", self.buf))
        elif self.state == "tool_calls":
            rem = (self._tool_acc + self.buf).strip()
            if rem:
                self.tool_call_blocks.append(rem)
                events.append(("tool_calls_raw", rem))
            self._tool_acc = ""
        self.buf = ""
        self.state = "text"
        return events


@dataclass
class AgyStreamChunk:
    kind: str  # "thinking" | "text" | "tool_calls" | "usage" | "error"
    delta: str = ""
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    tokens_used: int = 0


def parse_tool_calls_json(raw_block: str) -> list[dict[str, Any]]:
    cleaned = (raw_block or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE | re.DOTALL).strip()
    if not cleaned:
        return []
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return [parsed]
        if isinstance(parsed, list):
            return [x for x in parsed if isinstance(x, dict)]
    except json.JSONDecodeError:
        pass
    return []


def _extract_usage_tokens(container: Any) -> int:
    if not isinstance(container, dict):
        return 0
    usage = container.get("usage")
    if isinstance(usage, dict):
        total = usage.get("total_tokens")
        if total is not None:
            try:
                return int(total)
            except (TypeError, ValueError):
                return 0
        try:
            return int(usage.get("input_tokens") or 0) + int(usage.get("output_tokens") or 0)
        except (TypeError, ValueError):
            return 0
    return 0


def _extract_stream_json_parts(obj: dict[str, Any]) -> tuple[str, str, int, bool]:
    """Extract (thinking_delta, text_delta, tokens_used, is_final) from an agy stream-json event."""
    etype = str(obj.get("type") or obj.get("event") or "").lower()
    tokens = max(
        _extract_usage_tokens(obj),
        _extract_usage_tokens(obj.get("step_update")),
        _extract_usage_tokens(obj.get("step")),
        _extract_usage_tokens(obj.get("result")),
    )

    if etype == "step_update":
        step = (
            obj.get("step_update")
            if isinstance(obj.get("step_update"), dict)
            else (obj.get("step") if isinstance(obj.get("step"), dict) else obj)
        )
        step_type = str(step.get("type") or step.get("step_type") or "").lower()

        thought_part = (
            step.get("thinking_delta")
            or step.get("thought_delta")
            or step.get("thought")
            or step.get("reasoning")
            or ""
        )
        text_part = ""
        for key in ("text_delta", "delta", "text", "content"):
            val = step.get(key)
            if isinstance(val, str) and val != "":
                text_part = val
                break
        if not text_part and isinstance(step.get("message"), dict):
            text_part = str(step["message"].get("content") or "")

        if step_type in ("thinking", "agent_thought", "reasoning", "thought"):
            return str(thought_part or text_part), "", tokens, False
        if step_type in ("agent_response", "response", "text", "assistant"):
            return str(thought_part), str(text_part), tokens, False
        return str(thought_part), str(text_part), tokens, False

    if etype == "result":
        res_obj = obj.get("result")
        res_text = ""
        if isinstance(res_obj, dict):
            res_text = str(
                res_obj.get("response")
                or res_obj.get("result")
                or res_obj.get("text")
                or ""
            )
        elif isinstance(res_obj, str):
            res_text = res_obj
        else:
            res_text = str(obj.get("response") or obj.get("text") or "")
        return "", res_text, tokens, True

    if etype in ("thinking", "agent_thought", "reasoning"):
        txt = obj.get("thinking_delta") or obj.get("thought_delta") or obj.get("delta") or obj.get("text") or obj.get("content") or ""
        return str(txt), "", tokens, False

    if etype in ("text", "text_delta", "assistant", "message"):
        txt = obj.get("text_delta") or obj.get("delta") or obj.get("text") or obj.get("content") or ""
        if isinstance(txt, list):
            txt = "".join(
                str(p.get("text") or "") for p in txt if isinstance(p, dict)
            )
        return "", str(txt), tokens, False

    # Generic fallback
    thinking_txt = str(obj.get("thinking_delta") or obj.get("thought_delta") or obj.get("thinking") or obj.get("reasoning") or "")
    body_txt = str(obj.get("text_delta") or obj.get("delta") or obj.get("text") or "")
    return thinking_txt, body_txt, tokens, False


class AntigravityCLIProvider:
    """Async streaming wrapper for local agy.EXE CLI."""

    def __init__(
        self,
        binary_path: str | None = None,
        default_model: str = DEFAULT_AGY_MODEL,
        effort: str = "",
        timeout_s: float | None = None,
        *,
        model: str | None = None,
    ) -> None:
        self.custom_binary_path = binary_path or ""
        self.default_model = normalize_agy_model(model or default_model)
        self.effort = (effort or "").strip()
        self.timeout_s = get_agy_timeout_s(timeout_s)

    def get_binary(self) -> str | None:
        return resolve_agy_binary(self.custom_binary_path or None)

    def is_available(self) -> bool:
        return self.get_binary() is not None

    async def stream_chat(
        self,
        messages: list[dict[str, Any]],
        *,
        model: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        mode: str = "decision",
        timeout_s: float | None = None,
    ) -> AsyncIterator[AgyStreamChunk]:
        binary = self.get_binary()
        if not binary:
            raise RuntimeError("agy CLI binary not found on this machine.")

        resolved_model = normalize_agy_model(model or self.default_model)
        prompt = build_prompt(messages, tools=tools, mode=mode, max_chars=MAX_PROMPT_CHARS)
        effective_timeout = get_agy_timeout_s(timeout_s if timeout_s is not None else self.timeout_s)

        cmd = [
            binary,
            "--model",
            resolved_model,
            "--output-format",
            "stream-json",
            "--disable-slash-commands",
        ]
        if self.effort and self.effort.lower() in ("none", "low", "medium", "high", "xhigh", "max"):
            cmd.extend(["--effort", self.effort.lower()])
        cmd.append(f"-p={prompt}")

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        tag_buf = StreamTagBuffer()
        emitted_text_acc = ""
        tokens_used = 0
        loop = asyncio.get_running_loop()
        deadline = loop.time() + effective_timeout

        try:
            assert proc.stdout is not None
            while True:
                remaining = deadline - loop.time()
                if remaining <= 0:
                    raise asyncio.TimeoutError(f"agy CLI exceeded timeout ({effective_timeout:.0f}s)")

                try:
                    raw_line = await asyncio.wait_for(proc.stdout.readline(), timeout=remaining)
                except asyncio.TimeoutError as exc:
                    raise asyncio.TimeoutError(f"agy CLI timed out after {effective_timeout:.0f}s") from exc

                if not raw_line:
                    break

                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line:
                    continue

                thinking_delta = ""
                text_delta = ""
                is_final = False
                try:
                    obj = json.loads(line)
                    if isinstance(obj, dict):
                        if (
                            obj.get("type") == "error"
                            or obj.get("event") == "error"
                            or obj.get("error")
                            or (
                                isinstance(obj.get("result"), dict)
                                and str(obj["result"].get("status") or "").upper() == "ERROR"
                            )
                        ):
                            res_err = obj.get("result") if isinstance(obj.get("result"), dict) else {}
                            err_msg = str(
                                obj.get("message")
                                or obj.get("error")
                                or res_err.get("error")
                                or res_err.get("message")
                                or "agy stream error"
                            )
                            raise RuntimeError(err_msg)
                        thinking_delta, text_delta, tok, is_final = _extract_stream_json_parts(obj)
                        if tok > tokens_used:
                            tokens_used = tok
                except json.JSONDecodeError:
                    text_delta = line + "\n"

                if thinking_delta:
                    yield AgyStreamChunk(kind="thinking", delta=thinking_delta)

                if text_delta:
                    # stream-json result event often repeats the full final response; deduplicate if already streamed
                    if is_final and emitted_text_acc and text_delta.strip() == emitted_text_acc.strip():
                        text_delta = ""
                    elif is_final and emitted_text_acc and text_delta.startswith(emitted_text_acc):
                        text_delta = text_delta[len(emitted_text_acc) :]

                if text_delta:
                    for ev_kind, ev_val in tag_buf.feed(text_delta):
                        if ev_kind == "thought":
                            yield AgyStreamChunk(kind="thinking", delta=ev_val)
                        elif ev_kind == "text":
                            emitted_text_acc += ev_val
                            yield AgyStreamChunk(kind="text", delta=ev_val)
                        elif ev_kind == "tool_calls_raw":
                            parsed_calls = parse_tool_calls_json(ev_val)
                            if parsed_calls:
                                yield AgyStreamChunk(kind="tool_calls", tool_calls=parsed_calls)

            for ev_kind, ev_val in tag_buf.flush():
                if ev_kind == "thought":
                    yield AgyStreamChunk(kind="thinking", delta=ev_val)
                elif ev_kind == "text":
                    emitted_text_acc += ev_val
                    yield AgyStreamChunk(kind="text", delta=ev_val)
                elif ev_kind == "tool_calls_raw":
                    parsed_calls = parse_tool_calls_json(ev_val)
                    if parsed_calls:
                        yield AgyStreamChunk(kind="tool_calls", tool_calls=parsed_calls)

            rem_wait = max(1.0, deadline - loop.time())
            rc = await asyncio.wait_for(proc.wait(), timeout=rem_wait)
            if rc != 0:
                stderr_bytes = await proc.stderr.read() if proc.stderr else b""
                err_txt = stderr_bytes.decode("utf-8", errors="replace").strip()
                raise RuntimeError(err_txt or f"agy exited with status {rc}")

            if tokens_used > 0:
                yield AgyStreamChunk(kind="usage", tokens_used=tokens_used)

        except Exception:
            if proc.returncode is None:
                try:
                    proc.kill()
                    await proc.wait()
                except Exception:
                    pass
            raise
