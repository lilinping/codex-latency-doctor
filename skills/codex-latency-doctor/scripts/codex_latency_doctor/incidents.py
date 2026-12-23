"""Classify runtime markers without retaining log text or making network requests."""

import re
from collections import Counter
from dataclasses import dataclass, field


UUID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
TURN_ID = re.compile(r'\bturn(?:\.id|_id)\s*=\s*"?(' + UUID + r')(?=["\s,}:]|$)', re.I)
COMPACT_REQUEST = re.compile(r'\brequest="?((?:Local|Remote)Compaction(?:V2)?)\b')
HTTP_STATUS = r'\b(?:http_status_code|status)\s*[:=]\s*(?:Some\()?["\x27]?'
QUOTA = re.compile(r"\binsufficient_quota\b", re.I)
RATE_LIMIT = re.compile(HTTP_STATUS + r"429\b|\b429\s+too many requests\b|\brate_limit_exceeded\b", re.I)
CAPACITY = re.compile(r"\b(?:selected model is at capacity|server_overloaded|policy_capacity_unavailable)\b", re.I)
HTTP_FAILURE = re.compile(HTTP_STATUS + r"[45][0-9]{2}\b", re.I)
HTTP_OK = re.compile(HTTP_STATUS + r"2[0-9]{2}\b", re.I)
CONNECT = re.compile(
    r"stream connection failed; waiting to retry|error sending request|failed to connect to "
    r"responses websocket|\bconnection_failed\b", re.I,
)
STREAM_INTERRUPTION = re.compile(
    r"error decoding response body|stream closed before response\.completed|idle timeout waiting for "
    r"(?:SSE|websocket)|websocket closed by server before response\.completed|transport error|"
    r"error (?:reading|processing)[^\n]{0,80}stream|stream error|websocket error|"
    r"connection (?:closed|reset)|unexpected eof|\bresponse_stream_failed\b", re.I,
)
DISCONNECTED = re.compile(r"stream disconnected", re.I)
FALLBACK = re.compile(r"falling back from websockets to https transport|\bfalling back to HTTP\b", re.I)
# Keep the public audit buckets stable. The incident report carries extra detail.
RETRY_REASONS = ("insufficient_quota", "rate_limit", "capacity", "stream_transport", "request_transport")


def turn_id(body: str) -> str | None:
    # A span and a structured field may both be present. Never pick one on conflict.
    values = {match[1].lower() for match in TURN_ID.finditer(body)}
    return values.pop() if len(values) == 1 else None


def classify(body: str) -> str:
    # Codex's generic disconnect wrapper can also contain service or policy errors.
    # Historical error text can quote a different failure from the current request.
    body = re.split(r"\bprevious error\s*:", body, maxsplit=1, flags=re.I)[0]
    if QUOTA.search(body):
        return "insufficient_quota"
    if RATE_LIMIT.search(body):
        return "rate_limit"
    if CAPACITY.search(body):
        return "capacity"
    if HTTP_FAILURE.search(body):
        return "http_error"
    if FALLBACK.search(body):
        return "transport_fallback"
    if CONNECT.search(body):
        return "request_transport"
    if STREAM_INTERRUPTION.search(body):
        return "stream_transport"
    return "other"


@dataclass
class Incident:
    first: int
    last: int
    reasons: Counter = field(default_factory=Counter)
    headers: bool = False
    requests: set = field(default_factory=set)


class Tracker:
    """Consume newest first. Keep bounded timestamps, identifiers and fixed labels only."""

    def __init__(self):
        self.rows = Counter()
        self.unbound = 0
        self.compaction = 0
        self.affected = {}
        self.headers = {}
        self.processes = {}
        self.ambiguous = set()

    def observe(self, thread, process, turn, stamp: int, *, issue=None, compact=False, header=False, body=""):
        if issue:
            if compact:
                self.compaction += 1
                return
            self.rows[issue] += 1
        if not turn or not isinstance(thread, str) or not thread.strip():
            self.unbound += int(bool(issue))
            return
        key = (thread, turn)
        if not isinstance(process, str) or not process.strip():
            self.ambiguous.add(key)
            self.unbound += int(bool(issue))
            return
        if self.processes.setdefault(key, process) != process:
            self.ambiguous.add(key)
        if header and not compact:
            self.headers.setdefault(key, stamp)
        if issue:
            if key not in self.affected:
                second = stamp // 1_000_000_000
                self.affected[key] = Incident(second, second, headers=self.headers.get(key, -1) > stamp)
            incident = self.affected[key]
            incident.first = stamp // 1_000_000_000
            incident.reasons[issue] += 1
            if issue == "capacity":
                pairs = set(re.findall(r"\bmodel=(gpt-[a-z0-9.-]{1,48})\s+codex[.]turn[.]reasoning_effort=([a-z]{1,12})\b", body))
                if len(pairs) != 1 or "policy_capacity_unavailable" in body.lower():
                    pairs = {("", "")}
                incident.requests.update(pairs)

    def summary(self):
        return {
            "signal_rows": sum(self.rows.values()),
            "by_reason": dict(sorted(self.rows.items())),
            "compaction_rows_excluded": self.compaction,
            "unattributed_rows": self.unbound,
            "affected_turns": len(self.affected),
            "ambiguous_turns": sum(key in self.ambiguous for key in self.affected),
        }
