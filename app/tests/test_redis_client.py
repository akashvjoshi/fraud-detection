"""Tests for Redis cache client"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from app.db.redis_client import RedisClient


class TestRedisClient:
    """Test suite for RedisClient"""
    
    @pytest.fixture
    def mock_redis(self):
        """Mock Redis"""
        with patch('app.db.redis_client.Redis') as mock:
            yield mock
    
    @pytest.fixture
    def mock_connection_pool(self):
        """Mock ConnectionPool"""
        with patch('app.db.redis_client.ConnectionPool') as mock:
            yield mock
    
    @pytest.fixture
    def redis_client(self):
        """Create a RedisClient instance"""
        return RedisClient()
    
    def test_connect_success(self, redis_client, mock_connection_pool, mock_redis):
        """Test successful connection to Redis"""
        # Arrange
        mock_pool = Mock()
        mock_connection_pool.return_value = mock_pool
        mock_client = Mock()
        mock_client.ping.return_value = True
        mock_redis.return_value = mock_client
        
        # Act
        redis_client.connect()
        
        # Assert
        assert redis_client.client is not None
        assert redis_client.pool is not None
        mock_client.ping.assert_called_once()
    
    def test_connect_failure(self, redis_client, mock_connection_pool, mock_redis):
        """Test connection failure handling"""
        # Arrange
        mock_redis.side_effect = Exception("Connection failed")
        
        # Act & Assert
        with pytest.raises(Exception) as exc_info:
            redis_client.connect()
        assert "Connection failed" in str(exc_info.value)
    
    def test_disconnect(self, redis_client):
        """Test disconnection from Redis"""
        # Arrange
        mock_client = Mock()
        mock_pool = Mock()
        redis_client.client = mock_client
        redis_client.pool = mock_pool
        
        # Act
        redis_client.disconnect()
        
        # Assert
        mock_client.close.assert_called_once()
        mock_pool.disconnect.assert_called_once()
    
    def test_health_check_healthy(self, redis_client):
        """Test health check when connection is healthy"""
        # Arrange
        mock_client = Mock()
        mock_client.ping.return_value = True
        redis_client.client = mock_client
        
        # Act
        result = redis_client.health_check()
        
        # Assert
        assert result is True
    
    def test_health_check_unhealthy(self, redis_client):
        """Test health check when connection is unhealthy"""
        # Arrange
        redis_client.client = None
        
        # Act
        result = redis_client.health_check()
        
        # Assert
        assert result is False
    
    def test_health_check_exception(self, redis_client):
        """Test health check when ping fails"""
        # Arrange
        mock_client = Mock()
        mock_client.ping.side_effect = Exception("Ping failed")
        redis_client.client = mock_client
        
        # Act
        result = redis_client.health_check()
        
        # Assert
        assert result is False
    
    def test_make_key(self, redis_client):
        """Test cache key generation"""
        # Act
        key = redis_client._make_key("prefix", "identifier")
        
        # Assert
        assert key == "prefix:identifier"
    
    def test_get_success(self, redis_client):
        """Test getting value from cache"""
        # Arrange
        mock_client = Mock()
        mock_client.get.return_value = '{"key": "value"}'
        redis_client.client = mock_client
        
        # Act
        result = redis_client.get("test_key")
        
        # Assert
        assert result == {"key": "value"}
        mock_client.get.assert_called_once_with("test_key")
    
    def test_get_not_found(self, redis_client):
        """Test getting non-existent key"""
        # Arrange
        mock_client = Mock()
        mock_client.get.return_value = None
        redis_client.client = mock_client
        
        # Act
        result = redis_client.get("missing_key")
        
        # Assert
        assert result is None
    
    def test_get_no_client(self, redis_client):
        """Test get raises error when client not initialized"""
        # Arrange
        redis_client.client = None
        
        # Act & Assert
        with pytest.raises(RuntimeError) as exc_info:
            redis_client.get("test_key")
        assert "not initialized" in str(exc_info.value)
    
    def test_set_success(self, redis_client):
        """Test setting value in cache"""
        # Arrange
        mock_client = Mock()
        mock_client.set.return_value = True
        redis_client.client = mock_client
        
        # Act
        result = redis_client.set("test_key", {"data": "value"})
        
        # Assert
        assert result is True
        mock_client.set.assert_called_once()
    
    def test_set_with_ttl(self, redis_client):
        """Test setting value with TTL"""
        # Arrange
        mock_client = Mock()
        mock_client.setex.return_value = True
        redis_client.client = mock_client
        
        # Act
        result = redis_client.set("test_key", {"data": "value"}, ttl=300)
        
        # Assert
        assert result is True
        mock_client.setex.assert_called_once()
    
    def test_delete_success(self, redis_client):
        """Test deleting key from cache"""
        # Arrange
        mock_client = Mock()
        mock_client.delete.return_value = 1
        redis_client.client = mock_client
        
        # Act
        result = redis_client.delete("test_key")
        
        # Assert
        assert result is True
        mock_client.delete.assert_called_once_with("test_key")
    
    def test_delete_not_found(self, redis_client):
        """Test deleting non-existent key"""
        # Arrange
        mock_client = Mock()
        mock_client.delete.return_value = 0
        redis_client.client = mock_client
        
        # Act
        result = redis_client.delete("missing_key")
        
        # Assert
        assert result is False
    
    def test_exists_true(self, redis_client):
        """Test checking if key exists"""
        # Arrange
        mock_client = Mock()
        mock_client.exists.return_value = 1
        redis_client.client = mock_client
        
        # Act
        result = redis_client.exists("test_key")
        
        # Assert
        assert result is True
    
    def test_exists_false(self, redis_client):
        """Test checking if key doesn't exist"""
        # Arrange
        mock_client = Mock()
        mock_client.exists.return_value = 0
        redis_client.client = mock_client
        
        # Act
        result = redis_client.exists("missing_key")
        
        # Assert
        assert result is False
    
    def test_get_ttl(self, redis_client):
        """Test getting TTL for a key"""
        # Arrange
        mock_client = Mock()
        mock_client.ttl.return_value = 300
        redis_client.client = mock_client
        
        # Act
        result = redis_client.get_ttl("test_key")
        
        # Assert
        assert result == 300
    
    def test_get_fraud_rules(self, redis_client):
        """Test getting cached fraud rules"""
        # Arrange
        mock_client = Mock()
        rules = {"rule1": "value1"}
        mock_client.get.return_value = '{"rule1": "value1"}'
        redis_client.client = mock_client
        
        # Act
        result = redis_client.get_fraud_rules()
        
        # Assert
        assert result == rules
    
    def test_set_fraud_rules(self, redis_client):
        """Test caching fraud rules"""
        # Arrange
        mock_client = Mock()
        mock_client.setex.return_value = True
        redis_client.client = mock_client
        rules = {"rule1": "value1"}
        
        # Act
        result = redis_client.set_fraud_rules(rules)
        
        # Assert
        assert result is True
    
    def test_get_customer_risk_profile(self, redis_client):
        """Test getting cached customer risk profile"""
        # Arrange
        mock_client = Mock()
        profile = {"risk_score": 45}
        mock_client.get.return_value = '{"risk_score": 45}'
        redis_client.client = mock_client
        
        # Act
        result = redis_client.get_customer_risk_profile("customer123")
        
        # Assert
        assert result == profile
    
    def test_set_customer_risk_profile(self, redis_client):
        """Test caching customer risk profile"""
        # Arrange
        mock_client = Mock()
        mock_client.setex.return_value = True
        redis_client.client = mock_client
        profile = {"risk_score": 45}
        
        # Act
        result = redis_client.set_customer_risk_profile("customer123", profile)
        
        # Assert
        assert result is True
    
    def test_invalidate_customer_cache(self, redis_client):
        """Test invalidating customer cache"""
        # Arrange
        mock_client = Mock()
        mock_client.delete.return_value = 1
        redis_client.client = mock_client
        
        # Act
        redis_client.invalidate_customer_cache("customer123")
        
        # Assert
        assert mock_client.delete.call_count == 2  # risk profile + transaction pattern


class TestRedisClientIntegration:
    """Integration tests for Redis client (requires running Redis)"""
    
    @pytest.mark.integration
    def test_cache_hit_miss_scenarios(self):
        """Test cache hit/miss scenarios with real Redis"""
        # This test would require actual Redis instance
        pass
    
    @pytest.mark.integration
    def test_ttl_expiration(self):
        """Test TTL expiration with real Redis"""
        # This test would require actual Redis instance
        pass

# Made with Bob
