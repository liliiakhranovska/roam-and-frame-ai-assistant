from app.config import settings


def choose_model() -> str:
    return settings.anthropic_model