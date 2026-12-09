import time
from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class SessionRecord:
    id: str
    track: str
    problem_id: str
    difficulty: str
    status: str = "active"
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "track": self.track,
            "problem_id": self.problem_id,
            "difficulty": self.difficulty,
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }


@dataclass
class TurnRecord:
    session_id: str
    role: str
    text: str
    timestamp: float
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    id: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "session_id": self.session_id,
            "role": self.role,
            "text": self.text,
            "timestamp": self.timestamp,
            "metadata": self.metadata,
            "created_at": self.created_at
        }
