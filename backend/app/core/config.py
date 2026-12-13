from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql+psycopg2://im45145v@localhost:5432/pewmail"
    
    # Security
    SECRET_KEY: str = "your_secret_key_here_change_in_production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # AI Provider
    AI_PROVIDER_URL: str = "https://api.openai.com/v1"
    AI_API_KEY: str = "your_api_key_here"
    
    # Google OAuth
    GOOGLE_CLIENT_ID: Optional[str] = None
    GOOGLE_CLIENT_SECRET: Optional[str] = None
    
    # Frontend URL
    FRONTEND_URL: str = "http://localhost:5173"
    # Extra browser origins allowed to call the API, comma separated
    CORS_ORIGINS: str = ""

    @property
    def cors_origins(self) -> list[str]:
        origins = [self.FRONTEND_URL] + self.CORS_ORIGINS.split(",")
        cleaned = []
        for origin in origins:
            origin = origin.strip().rstrip("/")
            if origin and origin not in cleaned:
                cleaned.append(origin)
        return cleaned
    
    # Directory of PewPew's YAML skills (defaults to <repo>/ai_skills)
    AI_SKILLS_DIR: Optional[str] = None
    
    class Config:
        env_file = ".env"

settings = Settings()