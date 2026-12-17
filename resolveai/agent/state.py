import operator
from dataclasses import dataclass
from typing import Annotated, Literal, NotRequired, TypedDict

Intent = Literal["list", "status", "items", "total", "delivery", "details", "policy", "order_policy", "unsupported"]
Status = Literal["running", "completed", "clarification", "unsupported", "unavailable", "error"]


class Message(TypedDict):
    role: Literal["user", "assistant"]
    content: str


class AgentState(TypedDict):
    conversation_id: str
    thread_id: str
    turn_id: str
    messages: Annotated[list[Message], operator.add]
    input_too_long: NotRequired[bool]
    customer_id: NotRequired[str | None]
    intent: NotRequired[Intent]
    pending_intent: NotRequired[Intent | None]
    last_order: NotRequired[str | None]
    order_ids: NotRequired[list[str]]
    tool_request: NotRequired[dict]
    tool_result: NotRequired[dict]
    policy_topics: NotRequired[list[str]]
    pending_policy_query: NotRequired[str | None]
    policy_query: NotRequired[str]
    policy_candidates: NotRequired[list[dict]]
    policy_evidence: NotRequired[list[dict]]
    evidence_status: NotRequired[str]
    retrieval_ms: NotRequired[float | None]
    embedding_device: NotRequired[str | None]
    planner: NotRequired[dict]
    proposed_tools: NotRequired[list[str]]
    validated_calls: NotRequired[list[dict]]
    tool_steps: NotRequired[list[dict]]
    next_tool: NotRequired[int]
    fallback: NotRequired[str | None]
    errors: NotRequired[list[str]]
    status: NotRequired[Status]
    final_response: NotRequired[str]
    stage: NotRequired[str]
    executed_nodes: NotRequired[list[str]]
    routes: NotRequired[list[dict[str, str]]]
    started_ns: NotRequired[int]
    latency_ms: NotRequired[float]


@dataclass(frozen=True)
class SessionIdentity:
    """Identity supplied by the application, independent of conversation text."""
    customer_id: str
