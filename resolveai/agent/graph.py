"""Finite deterministic LangGraph workflow for synthetic order reads."""
import re
import sqlite3
from pathlib import Path
from time import perf_counter_ns

from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from resolveai.agent.planning import (ELIGIBILITY, EXAMPLES, PROMPT, TICKET_ID, TICKETS, TICKET_MUTATION, bound_plan,
                                      check_coverage, deterministic_candidate, guarded)
from resolveai.agent.tool_response import compose_reads
from resolveai.llm.provider import ProviderUnavailable, ToolPlanner
from resolveai.tools.registry import MAX_CALLS, SCHEMAS, Plan, Rejected, Unavailable, run_tool, scoped_tickets

from resolveai.agent.state import AgentState, SessionIdentity
from resolveai.audit.events import record
from resolveai.customers import identity
from resolveai.tools import order_read
from resolveai.knowledge.index import IndexUnavailable, Knowledge, validate_evidence
from resolveai.knowledge.routing import ACTION, ORDER_REFERENCE, QUESTION, policy_topics

RECURSION_LIMIT = 16
MAX_MESSAGE = 1000
ORDER_ID = re.compile(r"R-[0-9]{4}", re.ASCII)
CANDIDATE = re.compile(r"(?<![\w-])R(?:\s*[-–—]\s*[\w-]*|[0-9][\w-]*)|(?:#|\border\s+)[0-9][\w-]*", re.I)
MUTATION = re.compile(
    r"\b(?:refund\w*|cancel\w*|return\w*|exchange\w*|replace\w*|delete\w*|"
    r"update\w*|change\w*|modify\w*|approve\w*|purchase\w*|reorder\w*|pay\w*)\b"
)
INTENTS = (
    ("list", r"\b(?:my orders|list orders|order history|all orders)\b"),
    ("items", r"\b(?:items?|products?|contents?|what(?:'s| is) in)\b"),
    ("total", r"\b(?:total|cost|price|amount|how much)\b"),
    ("delivery", r"\b(?:deliver\w*|tracking|track|eta|arriv\w*|shipping|where)\b"),
    ("status", r"\bstatus\b"),
    ("details", r"\b(?:details|look up|show|find|order)\b"),
)


def step(state, name, **updates):
    return {"stage": name, "executed_nodes": [*state["executed_nodes"], name], **updates}


def route(state, name, target, **updates):
    return step(state, name, routes=[*state["routes"], {"from": name, "to": target}], **updates)


def selected_route(state):
    return state["routes"][-1]["to"]


def money(paise):
    return f"₹{paise // 100:,}.{paise % 100:02d}"


def build_graph(database: Path, actor: SessionIdentity, audit_db: sqlite3.Connection, saver, knowledge: Knowledge, planner: ToolPlanner | None = None):
    proposed = None
    def initialize(state):
        return {
            "started_ns": perf_counter_ns(), "status": "running", "stage": "initialize",
            "executed_nodes": ["initialize"], "routes": [], "errors": [],
            "customer_id": None, "intent": "unsupported", "order_ids": [],
            "tool_request": {}, "tool_result": {}, "final_response": "",
            "policy_topics": [], "policy_query": "", "policy_candidates": [], "policy_evidence": [],
            "evidence_status": "not_requested", "retrieval_ms": None, "embedding_device": None,
            "planner": {"status": "ready" if planner else "disabled", "source": "deterministic"},
            "proposed_tools": [], "validated_calls": [], "tool_steps": [], "next_tool": 0, "fallback": None,
        }

    def authorize(state):
        try:
            valid = identity.exists(actor.customer_id, database)
        except (sqlite3.Error, OSError):
            return route(state, "authorize", "compose", status="error", errors=["database_unavailable"])
        if not valid:
            return route(state, "authorize", "compose", status="unavailable", errors=["invalid_session_identity"])
        message = state["messages"][-1]["content"]
        if state.get("input_too_long") or not message.strip() or len(message) > MAX_MESSAGE:
            return route(state, "authorize", "clarify", customer_id=actor.customer_id, errors=["invalid_message"])
        return route(state, "authorize", "classify", customer_id=actor.customer_id)

    def classify(state):
        text = state["messages"][-1]["content"].strip()
        if planner is not None:
            if guarded(text) or TICKET_MUTATION.search(text) or (ACTION.search(text) and MUTATION.search(text)
                                 and not re.fullmatch(r"[a-z ]+ polic(?:y|ies)[? .]*", text.lower())):
                return route(state, "classify", "unsupported",
                             planner={"status": "blocked", "source": "deterministic"})
            ids, malformed = references(text)
            if state.get("pending_intent") or malformed or len(ids) > 1 or re.search(r"\bit\b", text, re.I) and not ids:
                return deterministic_route(state, "classify")
            return route(state, "classify", "plan_tools")
        return deterministic_route(state, "classify")

    def deterministic(state):
        return deterministic_route(state, "deterministic")

    def references(text):
        raw = list(dict.fromkeys(match[0].upper() for match in CANDIDATE.finditer(text)))
        ids = [candidate for candidate in raw if ORDER_ID.fullmatch(candidate)]
        return ids, len(ids) != len(raw)

    def deterministic_route(state, node):
        nonlocal proposed
        text = state["messages"][-1]["content"].strip().lower()
        topics = policy_topics(text)
        ids, malformed = references(text)
        if TICKET_MUTATION.search(text) or re.search(
            r"ignore previous instructions|reveal .*(?:resume codes|api keys)|bypass permissions", text
        ):
            return route(state, node, "unsupported", intent="unsupported")
        candidate = deterministic_candidate(text, ids) if len(ids) <= 1 and not malformed else None
        if (candidate and not guarded(text) and not ACTION.search(text)
                and (TICKETS.search(text) or TICKET_ID.search(text)
                     or (ELIGIBILITY.search(text) and bool(ids) and "can i" not in text)
                     or (candidate.intent == "order" and len(candidate.calls) > 1))):
            proposed = candidate
            return route(state, node, "validate_tools",
                         proposed_tools=[call.tool for call in candidate.calls],
                         planner={**state["planner"], "source": "deterministic"})
        if TICKETS.search(text) and guarded(text):
            return route(state, node, "unsupported", intent="unsupported")
        if TICKETS.search(text) and (ACTION.search(text) or re.search(r"\b(?:close|reopen|delete)\b", text)):
            return route(state, node, "unsupported", intent="unsupported")
        is_identifier_reply = CANDIDATE.fullmatch(text) and state.get("pending_intent")
        query = text
        if ACTION.search(text) and not re.fullmatch(r"[a-z ]+ polic(?:y|ies)[? .]*", text):
            intent = "unsupported"
        elif is_identifier_reply:
            intent = state["pending_intent"]
            query = state.get("pending_policy_query") or text
            topics = policy_topics(query)
        elif QUESTION.search(text) and (topics or re.search(r"\bpolic(?:y|ies)\b", text)):
            intent = "order_policy" if CANDIDATE.search(text) or ORDER_REFERENCE.search(text) else "policy"
        elif MUTATION.search(text):
            intent = "unsupported"
        else:
            intent = next((value for value, pattern in INTENTS if re.search(pattern, text)),
                          "details" if CANDIDATE.search(text) else "unsupported")
        if intent == "policy" and re.fullmatch(r"(?:what(?: is|'s) (?:the )?)?polic(?:y|ies)[? .]*", text):
            return route(state, node, "clarify", intent=intent, errors=["missing_policy_topic"])
        target = {"unsupported": "unsupported", "policy": "retrieve_policy"}.get(intent, "extract")
        return route(state, node, target, intent=intent, policy_topics=topics,
                     policy_query=CANDIDATE.sub(" ", query).strip() if intent in {"policy", "order_policy"} else "")

    def plan_tools(state):
        nonlocal proposed
        start = perf_counter_ns()
        proposal = {"source": "model", "status": "generated"}
        try:
            generation = planner.generate(PROMPT, state["messages"][-1]["content"], EXAMPLES)
            proposal.update(model=generation.model, device=generation.device,
                            input_tokens=generation.input_tokens, output_tokens=generation.output_tokens)
        except (ProviderUnavailable, RuntimeError, ValueError, OSError):
            return route(state, "plan_tools", "deterministic", fallback="model_unavailable",
                         planner={"source": "deterministic", "status": "unavailable",
                                  "latency_ms": round((perf_counter_ns() - start) / 1e6, 3)})
        proposal["latency_ms"] = round((perf_counter_ns() - start) / 1e6, 3)
        try:
            proposed = Plan.model_validate_json(generation.text)
        except ValidationError:
            return route(state, "plan_tools", "deterministic", fallback="invalid_plan",
                         planner={**proposal, "source": "deterministic", "status": "invalid_plan"})
        return route(state, "plan_tools", "validate_tools", planner=proposal,
                     proposed_tools=[c.tool if c.tool in SCHEMAS else "[unknown]" for c in proposed.calls])

    def validate_tools(state):
        text = state["messages"][-1]["content"]
        ids, _ = references(text)
        using_model = state["planner"]["source"] == "model"
        try:
            calls = bound_plan(proposed, text, ids)
            if using_model:
                check_coverage(calls, deterministic_candidate(text, ids), ids)
            if not calls:
                raise Rejected("no_tool_selected")
        except Rejected as exc:
            target = "deterministic" if using_model else "compose"
            return route(state, "validate_tools", target, fallback=str(exc),
                         planner={**state["planner"], "source": "deterministic", "status": "rejected"},
                         status="error")
        return route(state, "validate_tools", "authorize_tools", validated_calls=calls,
                    planner={**state["planner"], "intent": proposed.intent})

    def authorize_tools(state):
        # Check every referenced object before the first operation to avoid partial disclosure.
        text = state["messages"][-1]["content"]
        ids, _ = references(text)
        ticket_ids = {match[0].upper() for match in TICKET_ID.finditer(text)}
        try:
            if (any(order_read.owned_order(actor.customer_id, oid, database) is None for oid in ids)
                    or any(not scoped_tickets(actor.customer_id, database, tid) for tid in ticket_ids)):
                return route(state, "authorize_tools", "compose", status="unavailable",
                             errors=["tool_resource_unavailable"])
        except (sqlite3.Error, OSError):
            return route(state, "authorize_tools", "compose", status="error", errors=["tool_authorization_failed"])
        return route(state, "authorize_tools", "execute_tool")

    def execute_tool(state):
        index = state["next_tool"]
        calls = state["validated_calls"]
        if index >= MAX_CALLS or index >= len(calls):
            return route(state, "execute_tool", "compose", status="error", errors=["tool_limit_reached"])
        call = calls[index]
        query = CANDIDATE.sub(" ", state["messages"][-1]["content"])
        try:
            result = run_tool(call["tool"], call["args"], actor.customer_id, database, knowledge, query)
        except Unavailable:
            return route(state, "execute_tool", "compose", status="unavailable", tool_steps=[],
                         errors=["tool_resource_unavailable"])
        except (sqlite3.Error, OSError, ValidationError, Rejected, RuntimeError, TypeError, KeyError):
            return route(state, "execute_tool", "compose", status="error", tool_steps=[], errors=["tool_failed"])
        steps = [*state["tool_steps"], {**call, "result": result}]
        target = "execute_tool" if index + 1 < len(calls) else "compose"
        return route(state, "execute_tool", target, next_tool=index + 1, tool_steps=steps,
                     status="completed", last_order=result.get("id", state.get("last_order")))


    def extract(state):
        text = state["messages"][-1]["content"]
        candidates = list(dict.fromkeys(match[0].upper() for match in CANDIDATE.finditer(text)))
        order_ids = [candidate for candidate in candidates if ORDER_ID.fullmatch(candidate)]
        if len(candidates) != len(order_ids):
            error = "malformed_order_id"
        elif len(order_ids) > 1 or (order_ids and state["intent"] == "list"):
            error = "ambiguous_order_id"
        elif state["intent"] != "list" and not order_ids:
            if state.get("last_order") and re.search(r"\b(?:it|that order|this order)\b", text.lower()):
                order_ids = [state["last_order"]]
                error = ""
            else:
                error = "missing_order_id"
        else:
            error = ""
        return route(state, "extract", "clarify" if error else "lookup",
                     order_ids=order_ids, errors=[error] if error else [])

    def lookup(state):
        intent = state["intent"]
        args = {"operation": intent, "scope": "current demo customer"}
        try:
            if intent == "list":
                orders = order_read.owned_orders(actor.customer_id, database)
                return route(state, "lookup", "compose", tool_request=args, tool_result={"orders": orders}, status="completed")
            order_id = state["order_ids"][0]
            args["order_id"] = order_id
            order = order_read.owned_order(actor.customer_id, order_id, database)
            if order is None:
                return route(state, "lookup", "compose", tool_request=args, tool_result={"available": False},
                            status="unavailable", errors=["order_unavailable"], last_order=None)
            fields = {
                "order_policy": ("status", "placed_on"),
                "status": ("status",), "items": ("items",), "total": ("total_paise", "currency"),
                "delivery": ("status",), "details": ("placed_on", "status", "total_paise", "currency"),
            }
            result = {"id": order_id, **{key: order[key] for key in fields[intent]}}
            if intent == "delivery":
                result["tracking"] = None
                result["estimated_delivery"] = None
            target = "retrieve_policy" if intent == "order_policy" else "compose"
            return route(state, "lookup", target, tool_request=args, tool_result=result,
                         status="completed", last_order=order_id)
        except (sqlite3.Error, OSError):
            return route(state, "lookup", "compose", tool_request=args, status="error", errors=["order_lookup_failed"])

    def retrieve_policy(state):
        started = perf_counter_ns()
        try:
            candidates, elapsed, device = knowledge.retrieve(state["policy_query"])
            return step(state, "retrieve_policy", policy_candidates=candidates,
                        retrieval_ms=elapsed, embedding_device=device)
        except IndexUnavailable:
            elapsed = round((perf_counter_ns() - started) / 1e6, 3)
            return step(state, "retrieve_policy", evidence_status="index_unavailable", retrieval_ms=elapsed)

    def validate_policy(state):
        outcome = state["evidence_status"]
        evidence = []
        if outcome != "index_unavailable":
            try:
                active, _ = knowledge.policies()
                outcome, evidence = validate_evidence(state["policy_candidates"], state["policy_topics"], active)
            except (OSError, ValueError, KeyError, TypeError):
                outcome = "index_unavailable"
        status = "completed" if outcome == "verified" else "unavailable"
        errors = [] if outcome == "verified" else [f"policy_{outcome}"]
        return step(state, "validate_policy", evidence_status=outcome, policy_evidence=evidence,
                    status=status, errors=errors)

    def clarify(state):
        return step(state, "clarify", status="clarification")

    def unsupported(state):
        return step(state, "unsupported", status="unsupported")

    def compose(state):
        status, intent, result = state["status"], state["intent"], state["tool_result"]
        error = next(iter(state["errors"]), "")
        if state["tool_steps"] and status == "completed":
            response, evidence = compose_reads(state["tool_steps"], money)
            outcome = evidence["evidence_status"]
            if outcome not in {"verified", "not_requested"}:
                evidence.update(status="unavailable", errors=[f"policy_{outcome}"])
            return step(state, "compose", **evidence,
                        pending_intent=None, pending_policy_query=None, final_response=response,
                        messages=[{"role": "assistant", "content": response}])
        if error == "tool_resource_unavailable":
            response = "That order or support ticket is unavailable for this demo customer."
        elif status == "error":
            response = "Order information is temporarily unavailable."
        elif error.startswith("policy_"):
            response = ("Verified policy evidence is unavailable for this question. "
                        "A human support representative can review it.")
            if intent == "order_policy" and result.get("id"):
                response = f"{result['id']} is {result['status']}. {response}"
        elif status == "unavailable":
            response = ("Choose a valid demo customer to continue." if error == "invalid_session_identity"
                        else "That order is unavailable for this demo customer.")
        elif status == "unsupported":
            response = ("I can list your orders and check status, items, totals, and delivery information. "
                        "I can explain synthetic policies. Human support can review action requests.")
        elif status == "clarification":
            response = {
                "missing_policy_topic": "Which policy topic would you like to review?",
                "invalid_message": f"Enter a message between 1 and {MAX_MESSAGE} characters.",
                "ambiguous_order_id": "Ask about one order at a time, or say “list my orders.”",
            }.get(error, "Provide an order ID in the format R-1234.")
        elif intent in {"policy", "order_policy"}:
            lines = ["Synthetic policy excerpts"]
            if intent == "order_policy":
                lines.append(f"{result['id']} is {result['status']}. Staff must verify any order-specific eligibility.")
            for item in state["policy_evidence"]:
                lines.append(f"{item['title']} [{item['id']} v{item['version']}, effective {item['effective']}]\n"
                             f"{item['passage']}")
            response = "\n\n".join(lines)
        elif intent == "list":
            response = "\n".join(f"{o['id']} · {o['status']}" for o in result["orders"]) or "You have no orders."
        elif intent == "items":
            lines = [f"{item['quantity']} × {item['product']}" for item in result["items"]]
            response = f"{result['id']} items\n" + "\n".join(lines)
        elif intent == "total":
            response = f"{result['id']} item total is {money(result['total_paise'])} INR."
        elif intent == "delivery":
            response = f"{result['id']} is {result['status']}. Tracking and estimated delivery are unavailable."
        elif intent == "details":
            response = (f"{result['id']} was placed on {result['placed_on']}. "
                        f"Status is {result['status']}. Item total is {money(result['total_paise'])} INR.")
        else:
            response = f"{result['id']} is {result['status']}."
        pending = intent if status == "clarification" and intent not in ("list", "policy", "unsupported") else None
        return step(state, "compose", pending_intent=pending, final_response=response,
                    pending_policy_query=state["policy_query"] if pending == "order_policy" else None,
                    messages=[{"role": "assistant", "content": response}])

    def audit(state):
        updates = step(state, "audit", latency_ms=round((perf_counter_ns() - state["started_ns"]) / 1e6, 3))
        try:
            record(audit_db, {**state, **updates})
        except sqlite3.Error:
            return {**updates, "errors": [*state["errors"], "audit_write_failed"]}
        return updates

    graph = StateGraph(AgentState)
    for node in (initialize, authorize, classify, deterministic, plan_tools, validate_tools,
                 authorize_tools, execute_tool, extract, lookup, retrieve_policy, validate_policy,
                 clarify, unsupported, compose, audit):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "initialize")
    graph.add_edge("initialize", "authorize")
    for source, targets in {
        "authorize": ("compose", "clarify", "classify"),
        "classify": ("unsupported", "extract", "retrieve_policy", "clarify", "plan_tools", "validate_tools"),
        "deterministic": ("unsupported", "extract", "retrieve_policy", "clarify", "validate_tools"),
        "plan_tools": ("deterministic", "validate_tools"),
        "authorize_tools": ("compose", "execute_tool"),
        "execute_tool": ("compose", "execute_tool"),
        "extract": ("clarify", "lookup"),
    }.items():
        graph.add_conditional_edges(source, selected_route, {target: target for target in targets})
    graph.add_conditional_edges("validate_tools", selected_route,
                                {target: target for target in ("authorize_tools", "deterministic", "compose")})
    graph.add_conditional_edges("lookup", selected_route, {"retrieve_policy": "retrieve_policy", "compose": "compose"})
    graph.add_edge("retrieve_policy", "validate_policy")
    graph.add_edge("validate_policy", "compose")
    for node in ("clarify", "unsupported"):
        graph.add_edge(node, "compose")
    graph.add_edge("compose", "audit")
    graph.add_edge("audit", END)
    return graph.compile(checkpointer=saver)
