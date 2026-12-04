import dataclasses
import json
from datetime import datetime, timezone

from minigit.objects import hash_bytes


@dataclasses.dataclass(frozen=True)
class Commit:
    id: str
    message: str
    timestamp: datetime
    parent_id: str | None
    files: dict[str, str]

    @classmethod
    def create(
        cls, message: str, parent_id: str | None, files: dict[str, str]
    ) -> "Commit":
        timestamp = datetime.now(timezone.utc)
        commit_data = {
            "message": message,
            "timestamp": timestamp.isoformat(),
            "parent_id": parent_id,
            "files": files,
        }
        commit_id = hash_bytes(
            json.dumps(commit_data, sort_keys=True, separators=(",", ":")).encode(
                "utf-8"
            )
        )
        return cls(commit_id, message, timestamp, parent_id, files)

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "message": self.message,
            "timestamp": self.timestamp.isoformat(),
            "parent_id": self.parent_id,
            "files": self.files,
        }