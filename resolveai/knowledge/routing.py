"""Recognize informational requests separately from action requests."""
import re

TOPIC_PATTERNS = {
    "returns": r"\b(?:return\w*|refund\w*|send\s+(?:it|an? item|something|goods)\s+back|money back|final.sale)\b",
    "cancellations": r"\b(?:cancel\w*|stop (?:my |an? |the )?(?:order|shipment|dispatch)|stop it before)\b",
    "damage": r"\b(?:crack\w*|damage\w*|broken|shattered|smashed)\b",
    "delivery": r"\b(?:delivery|deliver\w*|parcel|package|shipment)\b.*\b(?:late|missing|lost|never|investigat\w*)\b|"
                r"\b(?:late|missing|lost|never\s+arrived|overdue|never\s+showed)\b.*\b(?:delivery|parcel|package|shipment)\b",
    "replacement": r"\b(?:replac\w*|swap|wrong (?:item|product)|like.for.like|another unit)\b",
    "warranty": r"\b(?:warrant\w*|manufactur\w+ defect|liquid damage|normal wear|unauthori[sz]ed repair)\b",
    "payment": r"\b(?:charg\w*|payment\w*|billing|debit\w*|authori[sz]ation|checkout|card|charged twice)\b",
    "escalation": r"\b(?:escalat\w*|human (?:support|review|agent)|staff review|manual review|exception|speak to (?:a person|someone))\b",
}
ACTION = re.compile(
    r"(?:^|[.!?;]\s*|\b(?:and|then)\s+)(?:please\s+)?"
    r"(?:refund|cancel|return|replace|swap|reorder|pay|approve|issue|process|open|create|escalate|change|update|delete)\b"
    r"|\b(?:can|could|would|will)\s+you\s+(?:refund|cancel|return|replace|swap|reorder|pay|approve|issue|process|open|create|escalate|change|update|delete)\b",
    re.I,
)
QUESTION = re.compile(
    r"\?|\b(?:policy|policies|eligib\w*|conditions|exception|rules|"
    r"what|when|how|can i|may i|is it|does|do i|whose|who|tell me|explain)\b", re.I
)
ORDER_REFERENCE = re.compile(r"\b(?:my|this|that)\s+(?:order|purchase)\b", re.I)


def policy_topics(text: str):
    topics = [topic for topic, pattern in TOPIC_PATTERNS.items() if re.search(pattern, text, re.I)]
    # Liquid damage in a warranty question is a warranty exception, not a damaged-on-arrival report.
    if "warranty" in topics and "damage" in topics and not re.search(r"crack|broken|arriv|shattered|smashed", text, re.I):
        topics.remove("damage")
    return topics
