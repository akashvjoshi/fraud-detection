"""Redis cache client for fraud detection system"""
from typing import Optional, Any, Dict
import json
import logging
from redis import Redis, ConnectionPool
from redis.exceptions import RedisError

from app.core.config import settings

logger = logging.getLogger(__name__)


class RedisClient:
    """Redis connection pool manager with caching utilities"""
    
    # Cache key prefixes
    PREFIX_FRAUD_RULES = "fraud:rules"
    PREFIX_CUSTOMER_RISK = "fraud:customer:risk"
    PREFIX_TRANSACTION_PATTERN = "fraud:txn:pattern"
    PREFIX_DEVICE_FINGERPRINT = "fraud:device"
    
    # Default TTLs (in seconds)
    TTL_FRAUD_RULES = 300  # 5 minutes
    TTL_CUSTOMER_RISK = 3600  # 1 hour
    TTL_TRANSACTION_PATTERN = 3600  # 1 hour
    TTL_DEVICE_FINGERPRINT = 86400  # 24 hours
    
    def __init__(self):
        self.pool: Optional[ConnectionPool] = None
        self.client: Optional[Redis] = None
    
    def connect(self) -> None:
        """Establish connection pool to Redis"""
        try:
            self.pool = ConnectionPool(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                db=settings.REDIS_DB,
                password=settings.REDIS_PASSWORD if settings.REDIS_PASSWORD else None,
                decode_responses=True,
                max_connections=50
            )
            
            self.client = Redis(connection_pool=self.pool)
            
            # Test connection
            self.client.ping()
            
            logger.info(f"Connected to Redis at {settings.REDIS_HOST}:{settings.REDIS_PORT}")
            
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise
    
    def disconnect(self) -> None:
        """Close Redis connection"""
        if self.client:
            self.client.close()
        if self.pool:
            self.pool.disconnect()
        logger.info("Disconnected from Redis")
    
    def health_check(self) -> bool:
        """Check if Redis connection is healthy"""
        try:
            if not self.client:
                return False
            return self.client.ping()
        except Exception as e:
            logger.error(f"Redis health check failed: {e}")
            return False
    
    def _make_key(self, prefix: str, identifier: str) -> str:
        """Create a cache key with prefix"""
        return f"{prefix}:{identifier}"
    
    def get(self, key: str) -> Optional[Any]:
        """
        Get value from cache
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found
        """
        if not self.client:
            raise RuntimeError("Redis client not initialized")
        
        try:
            value = self.client.get(key)
            if value:
                return json.loads(value)
            return None
        except RedisError as e:
            logger.error(f"Redis GET failed for key {key}: {e}")
            return None
    
    def set(
        self, 
        key: str, 
        value: Any, 
        ttl: Optional[int] = None
    ) -> bool:
        """
        Set value in cache with optional TTL
        
        Args:
            key: Cache key
            value: Value to cache (will be JSON serialized)
            ttl: Time to live in seconds
            
        Returns:
            True if successful, False otherwise
        """
        if not self.client:
            raise RuntimeError("Redis client not initialized")
        
        try:
            serialized = json.dumps(value)
            if ttl:
                return self.client.setex(key, ttl, serialized)
            else:
                return self.client.set(key, serialized)
        except RedisError as e:
            logger.error(f"Redis SET failed for key {key}: {e}")
            return False
    
    def delete(self, key: str) -> bool:
        """
        Delete key from cache
        
        Args:
            key: Cache key to delete
            
        Returns:
            True if key was deleted, False otherwise
        """
        if not self.client:
            raise RuntimeError("Redis client not initialized")
        
        try:
            return self.client.delete(key) > 0
        except RedisError as e:
            logger.error(f"Redis DELETE failed for key {key}: {e}")
            return False
    
    def exists(self, key: str) -> bool:
        """Check if key exists in cache"""
        if not self.client:
            raise RuntimeError("Redis client not initialized")
        
        try:
            return self.client.exists(key) > 0
        except RedisError as e:
            logger.error(f"Redis EXISTS failed for key {key}: {e}")
            return False
    
    def get_ttl(self, key: str) -> int:
        """Get remaining TTL for a key in seconds"""
        if not self.client:
            raise RuntimeError("Redis client not initialized")
        
        try:
            return self.client.ttl(key)
        except RedisError as e:
            logger.error(f"Redis TTL failed for key {key}: {e}")
            return -1
    
    # Domain-specific cache methods
    
    def get_fraud_rules(self) -> Optional[Dict]:
        """Get cached fraud detection rules"""
        key = f"{self.PREFIX_FRAUD_RULES}:active"
        return self.get(key)
    
    def set_fraud_rules(self, rules: Dict) -> bool:
        """Cache fraud detection rules"""
        key = f"{self.PREFIX_FRAUD_RULES}:active"
        return self.set(key, rules, self.TTL_FRAUD_RULES)
    
    def get_customer_risk_profile(self, customer_id: str) -> Optional[Dict]:
        """Get cached customer risk profile"""
        key = self._make_key(self.PREFIX_CUSTOMER_RISK, customer_id)
        return self.get(key)
    
    def set_customer_risk_profile(
        self, 
        customer_id: str, 
        profile: Dict
    ) -> bool:
        """Cache customer risk profile"""
        key = self._make_key(self.PREFIX_CUSTOMER_RISK, customer_id)
        return self.set(key, profile, self.TTL_CUSTOMER_RISK)
    
    def get_transaction_pattern(self, customer_id: str) -> Optional[Dict]:
        """Get cached transaction pattern for customer"""
        key = self._make_key(self.PREFIX_TRANSACTION_PATTERN, customer_id)
        return self.get(key)
    
    def set_transaction_pattern(
        self, 
        customer_id: str, 
        pattern: Dict
    ) -> bool:
        """Cache transaction pattern"""
        key = self._make_key(self.PREFIX_TRANSACTION_PATTERN, customer_id)
        return self.set(key, pattern, self.TTL_TRANSACTION_PATTERN)
    
    def get_device_fingerprint(self, device_id: str) -> Optional[Dict]:
        """Get cached device fingerprint"""
        key = self._make_key(self.PREFIX_DEVICE_FINGERPRINT, device_id)
        return self.get(key)
    
    def set_device_fingerprint(
        self, 
        device_id: str, 
        fingerprint: Dict
    ) -> bool:
        """Cache device fingerprint"""
        key = self._make_key(self.PREFIX_DEVICE_FINGERPRINT, device_id)
        return self.set(key, fingerprint, self.TTL_DEVICE_FINGERPRINT)
    
    def invalidate_customer_cache(self, customer_id: str) -> None:
        """Invalidate all cache entries for a customer"""
        patterns = [
            self._make_key(self.PREFIX_CUSTOMER_RISK, customer_id),
            self._make_key(self.PREFIX_TRANSACTION_PATTERN, customer_id)
        ]
        for key in patterns:
            self.delete(key)


# Global Redis client instance
redis_client = RedisClient()


def get_redis_client() -> RedisClient:
    """Dependency injection for Redis client"""
    return redis_client

# Made with Bob
