from pydantic_settings import BaseSettings
from typing import List
from functools import lru_cache

class Settings(BaseSettings):
    APP_NAME: str = "AI Office Monitoring System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api"
    CORS_ORIGINS: str = "http://192.168.1.51:8080"
    
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 4
    

    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60


    MONGODB_URL: str = "mongodb+srv://satyam_db_user:vJTa7yetF5sdcWup@cluster0.3ctnhzj.mongodb.net/?appName=Cluster0"
    MONGODB_DB_NAME: str = "office_monitoring"
    MONGODB_MAX_POOL_SIZE: int = 50
    MONGODB_MIN_POOL_SIZE: int = 10
    
    MQTT_BROKER: str = "localhost"
    MQTT_PORT: int = 1883
    MQTT_USERNAME: str = "admin"
    MQTT_PASSWORD: str = "password"
    MQTT_KEEPALIVE: int = 60
    
    FRIGATE_URL: str = "http://localhost:5000"
    FRIGATE_API_KEY: str = ""
    
    DEEPSTACK_URL: str = "http://localhost:80"
    DEEPSTACK_API_KEY: str = ""
    DEEPSTACK_TIMEOUT: int = 10
    
    FACE_RECOGNITION_TOLERANCE: float = 0.6
    FACE_ENCODING_MODEL: str = "large"
    MIN_FACE_SIZE: int = 30
    
    SECRET_KEY: str = "secret"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    REDIS_URL: str = "redis://localhost:6379/0"
    CACHE_TTL: int = 300
    
    ALERT_EMAIL_ENABLED: bool = False
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/app.log"
    
    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]
    
    class Config:
        env_file = ".env"
        case_sensitive = True

@lru_cache()
def get_settings() -> Settings:
    return Settings()

settings = get_settings()