"""
Shared data models. Every agent returns an AgentOutput so the debate engine
can treat all 4 agents identically.
"""
from pydantic import BaseModel, Field
from typing import Literal


class AgentOutput(BaseModel):
    agent_name: str
    stance: Literal["BUY", "HOLD", "SELL"]
    confidence: int = Field(ge=0, le=100)
    reasoning: str
    key_factors: list[str]


class ConsensusOutput(BaseModel):
    ticker: str
    stance: Literal["BUY", "HOLD", "SELL"]
    confidence: int = Field(ge=0, le=100)
    position_size_pct: float = Field(ge=0, le=100)
    synthesis: str
    agent_votes: list[AgentOutput]
