from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    database: Path = Path(__file__).resolve().parents[1] / "runtime" / "resolveai.sqlite3"
    external_apis: Literal[False] = False
    simulated: Literal[True] = True
    approval_required: Literal[True] = True


settings = Settings()
