"""Settings, errors and (later) the Gemini calls for DealCheck AI."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

DEFAULT_MODEL = "gemini-3.8-flash"


@dataclass
class Settings:
    """Runtime settings read from the environment."""

    api_key: str | None
    model: str


class DealCheckError(Exception):
    """An error whose user_message can be shown directly in the app."""

    def __init__(self, user_message: str):
        """Store the message the user should see."""
        super().__init__(user_message)
        self.user_message = user_message


def load_settings() -> Settings:
    """Load .env, then read the Gemini key (None if empty) and model (default if empty)."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY") or None
    model = os.getenv("GEMINI_MODEL") or DEFAULT_MODEL
    return Settings(api_key=api_key, model=model)
