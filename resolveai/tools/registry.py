"""Typed tool allowlist, trusted scope and read-only handlers."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from resolveai.db.store import reader
from resolveai.knowledge.index import IndexUnavailable, validate_evidence
from resolveai.tools import order_read

MAX_CALLS = 5
ORDER = r"^R-[0-9]{4}$"
TICKET = r"^T[0-9]{2}$"
Topic = Literal["returns", "cancellations", "damage", "delivery", "replacement",
                "warranty", "payment", "escalation"]
OrderStatus = Literal["processing", "shipped", "delivered", "cancelled"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Empty(Strict):
    pass


class OrderArgs(Strict):
    order_id: str = Field(pattern=ORDER)


class TicketArgs(Strict):
    ticket_id: Annotated[str, Field(pattern=TICKET)] | None = None


class PolicyArgs(Strict):
    topic: Topic


class EligibilityArgs(OrderArgs, PolicyArgs):
    pass


class OrderSummary(Strict):
    id: str = Field(pattern=ORDER)
    placed_on: str
    status: OrderStatus
    total_paise: int = Field(ge=0)
    currency: str


class Orders(Strict):
    orders: list[OrderSummary]


class OrderState(Strict):
    id: str = Field(pattern=ORDER)
    status: OrderStatus


class Item(Strict):
    sku: str
    product: str
    quantity: int = Field(gt=0)
    unit_paise: int = Field(ge=0)


class Items(Strict):
    id: str = Field(pattern=ORDER)
    items: list[Item]


class Total(Strict):
    id: str = Field(pattern=ORDER)
    total_paise: int = Field(ge=0)
    currency: str


class Ticket(Strict):
    id: str = Field(pattern=TICKET)
    order_id: str = Field(pattern=ORDER)
    subject: str
    status: Literal["open", "closed"]


class Tickets(Strict):
    tickets: list[Ticket]


class Passage(Strict):
    id: str
    topic: Topic
    version: str
    effective: str
    title: str
    eligibility: str
    exceptions: str
    source: str
    passage: str
    score: float


class PolicyResult(Strict):
    outcome: Literal["verified", "missing", "conflict", "index_unavailable"]
    evidence: list[Passage]
    ranked: list[dict]
    retrieval_ms: float
    device: str | None


class EligibilityResult(OrderState, PolicyResult):
    assessment: Literal["ineligible", "needs_human_review", "insufficient_evidence"]


SCHEMAS = {
    "orders": (Empty, Orders),
    "details": (OrderArgs, OrderSummary),
    "status": (OrderArgs, OrderState),
    "items": (OrderArgs, Items),
    "total": (OrderArgs, Total),
    "policies": (PolicyArgs, PolicyResult),
    "tickets": (TicketArgs, Tickets),
    "eligibility": (EligibilityArgs, EligibilityResult),
}


class Candidate(Strict):
    tool: str = Field(max_length=32)
    args: dict


class Plan(Strict):
    intent: Literal["order", "policy", "tickets", "combined", "clarify", "unsupported"]
    calls: list[Candidate] = Field(max_length=MAX_CALLS)


class Rejected(ValueError):
    pass


class Unavailable(ValueError):
    pass


def validate_calls(plan: Plan):
    seen = set()
    validated = []
    for call in plan.calls:
        if call.tool not in SCHEMAS:
            raise Rejected("unknown_tool")
        try:
            args = SCHEMAS[call.tool][0].model_validate(call.args)
        except ValidationError:
            raise Rejected("invalid_arguments") from None
        key = (call.tool, args.model_dump_json())
        if key in seen:
            raise Rejected("repeated_call")
        seen.add(key)
        validated.append({"tool": call.tool, "args": args.model_dump(exclude_none=True)})
    if (plan.intent in {"clarify", "unsupported"}) != (not validated):
        raise Rejected("intent_tool_mismatch")
    return validated


def scoped_tickets(customer_id, database, ticket_id=None):
    with reader(database) as db:
        return [dict(row) for row in db.execute("""
            SELECT t.id, t.order_id, t.subject, t.status
            FROM support_tickets t JOIN orders o ON o.id=t.order_id
            WHERE o.customer_id=? AND (? IS NULL OR t.id=?) ORDER BY t.id
        """, (customer_id, ticket_id, ticket_id))]


def client_policy(knowledge, topic, query):
    from time import perf_counter_ns

    started = perf_counter_ns()
    try:
        # Include the validated topic alongside the question for single-topic searches.
        rows, elapsed, device = knowledge.retrieve(f"{topic}: {query}")
        active, _ = knowledge.policies()
        outcome, evidence = validate_evidence(rows, [topic], active)
        ranked = [{k: row[k] for k in ("id", "version", "topic", "score")} for row in rows
                  if row["key"] in active and row["id"] == active[row["key"]].id
                  and row["version"] == active[row["key"]].version
                  and row["topic"] == active[row["key"]].topic]
        return dict(outcome=outcome, evidence=evidence, ranked=ranked, retrieval_ms=elapsed, device=device)
    except (IndexUnavailable, OSError, ValueError, KeyError, TypeError):
        return dict(outcome="index_unavailable", evidence=[], ranked=[],
                    retrieval_ms=round((perf_counter_ns() - started) / 1e6, 3), device=None)


def run_tool(tool, arguments, customer_id, database, knowledge, query):
    if tool not in SCHEMAS:
        raise Rejected("unknown_tool")
    inputs, outputs = SCHEMAS[tool]
    args = inputs.model_validate(arguments)
    if tool == "orders":
        result = {"orders": order_read.owned_orders(customer_id, database)}
    elif tool == "tickets":
        tickets = scoped_tickets(customer_id, database, args.ticket_id)
        if args.ticket_id and not tickets:
            raise Unavailable
        result = {"tickets": tickets}
    elif tool == "policies":
        result = client_policy(knowledge, args.topic, query)
    else:
        order = order_read.owned_order(customer_id, args.order_id, database)
        if order is None:
            raise Unavailable
        if tool == "eligibility":
            policy = client_policy(knowledge, args.topic, query)
            assessment = ("needs_human_review" if policy["outcome"] == "verified" else "insufficient_evidence")
            if (args.topic == "cancellations" and order["status"] in {"shipped", "delivered"}
                    and any(p["id"] == "SYN-CAN-01" and p["version"] == "1.0.0"
                            and "Shipped or delivered orders cannot be cancelled." in p["exceptions"]
                            for p in policy["evidence"])):
                assessment = "ineligible"
            result = dict(id=order["id"], status=order["status"], assessment=assessment, **policy)
        else:
            result = {key: order[key] for key in outputs.model_fields}
    return outputs.model_validate(result).model_dump()
