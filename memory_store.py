"""Optional long-term memory in MongoDB Atlas. The app runs fine without it."""
import re
from datetime import datetime, timezone

from pymongo import MongoClient
from pymongo.errors import PyMongoError


class MemoryStore:
    def __init__(self, uri: str, profile: str):
        if not re.fullmatch(r"[A-Za-z0-9_-]{8,64}", profile):
            raise ValueError("Memory ID needs 8 to 64 letters, digits, - or _.")
        try:
            client = MongoClient(uri, serverSelectionTimeoutMS=4000)
            client.admin.command("ping")
        except (PyMongoError, ValueError) as error:
            # The raw message can contain the connection string, so drop it.
            raise ValueError("Could not connect to MongoDB. Check the URI and Atlas network access.") from None
        self.users = client["repopilot"]["users"]
        self.profile = profile

    def load(self) -> dict:
        try:
            return self.users.find_one({"_id": self.profile}) or {}
        except PyMongoError:
            return {}

    def save_style(self, style: str) -> None:
        self._update({"$set": {"style": style}})

    def save_repo(self, name: str) -> None:
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        self._update({"$set": {f"repos.{name.replace('.', '%2E')}": stamp}})

    def forget(self) -> None:
        try:
            self.users.delete_one({"_id": self.profile})
        except PyMongoError:
            pass

    def _update(self, change: dict) -> None:
        try:
            self.users.update_one({"_id": self.profile}, change, upsert=True)
        except PyMongoError:
            pass  # long-term memory is best effort
