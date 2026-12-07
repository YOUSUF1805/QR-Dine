from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "QR Dine-in Ordering System"
    HOTEL_NAME: str = "Spice Garden Bistro"
    HOTEL_ADDRESS: str = "12 MG Road, Indiranagar, Bengaluru 560038"
    HOTEL_GSTIN: str = "29ABCDE1234F1Z5"
    HOTEL_UPI_ID: str = "spicegarden@okicici"
    SERVICE_CHARGE_RATE: float = 5.0
    DATABASE_URL: str = "sqlite:///./qr_dinein.db"
    JWT_SECRET: str = "dev-secret-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720
    PUBLIC_BASE_URL: str = "http://localhost:5173"
    CORS_ORIGINS: str = "*"
    CONFIRM_TIMEOUT_SECONDS: int = 120
    IDLE_SESSION_SECONDS: int = 1200

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
