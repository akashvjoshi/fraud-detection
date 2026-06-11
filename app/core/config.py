"""Application configuration management"""
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # Application
    APP_NAME: str = "Real-Time Fraud Detection System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    
    # Security
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # Cassandra
    CASSANDRA_HOST: str = "host.containers.internal"
    CASSANDRA_PORT: int = 9042
    CASSANDRA_USERNAME: str = "cassandra"
    CASSANDRA_PASSWORD: str = "cassandra"
    CASSANDRA_KEYSPACE: str = "financial"
    
    # Presto/Watsonx.data
    PRESTO_HOST: str = "localhost"
    PRESTO_PORT: int = 8443
    PRESTO_CATALOG: str = "iceberg_data"
    PRESTO_SCHEMA: str = "financial"
    PRESTO_USER: str = "ibmlhadmin"
    PRESTO_BEARER_TOKEN: str
    
    # Redis
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: Optional[str] = None
    
    # Kafka
    KAFKA_BOOTSTRAP_SERVERS: str = "localhost:9092"
    KAFKA_TOPIC_TRANSACTIONS: str = "fraud.transactions"
    KAFKA_TOPIC_ALERTS: str = "fraud.alerts"
    
    # Fraud Detection
    RISK_THRESHOLD_LOW: int = 30
    RISK_THRESHOLD_HIGH: int = 70
    
    # Performance
    MAX_TRANSACTION_PROCESSING_MS: int = 150
    MAX_FRAUD_SCORING_MS: int = 100
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True
    )


# Global settings instance
settings = Settings()

# Made with Bob
