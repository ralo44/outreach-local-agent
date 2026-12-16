from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    database_url: str = "outreach.db"
    dry_run: bool = True
    daily_send_limit: int = 25
    google_places_api_key:str = ""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
 

settings = Settings()
