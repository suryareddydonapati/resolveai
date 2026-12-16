"""Version and resolve canonical policy passages independently of vector rankings."""
from datetime import date
from hashlib import sha256
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

SOURCE = Path(__file__).parent / "corpus" / "policies.json"


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str = Field(pattern=r"^SYN-[A-Z]{3}-[0-9]{2}$")
    topic: str = Field(pattern=r"^[a-z]+$")
    version: str = Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")
    effective: date
    title: str = Field(min_length=1)
    eligibility: str = Field(min_length=1)
    exceptions: str = Field(min_length=1)

    @property
    def key(self):
        return f"{self.id}@{self.version}"

    @property
    def source(self):
        return f"resolveai/knowledge/corpus/policies.json#{self.key}"

    @property
    def passage(self):
        return f"{self.eligibility}\nExceptions: {self.exceptions}"

    def citation(self):
        return {**self.model_dump(mode="json"), "source": self.source, "passage": self.passage}


class Corpus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    corpus_version: str = Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")
    label: str
    policies: list[Policy]

    def active(self, as_of: date):
        """Keep same-date alternatives so ambiguous revisions fail closed."""
        latest = {}
        for policy in self.policies:
            if policy.effective <= as_of:
                latest[policy.topic] = max(latest.get(policy.topic, date.min), policy.effective)
        return {p.key: p for p in self.policies if p.effective == latest.get(p.topic)}

    @property
    def fingerprint(self):
        return sha256(self.model_dump_json().encode()).hexdigest()


def load_corpus(path=SOURCE):
    corpus = Corpus.model_validate_json(path.read_bytes())
    if not corpus.policies or len({p.key for p in corpus.policies}) != len(corpus.policies):
        raise ValueError("Empty corpus or duplicate policy revision")
    return corpus
