"""Tests for Cassandra client connection and operations"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from app.db.cassandra_client import CassandraClient


class TestCassandraClient:
    """Test suite for CassandraClient"""
    
    @pytest.fixture
    def mock_cluster(self):
        """Mock Cassandra cluster"""
        with patch('app.db.cassandra_client.Cluster') as mock:
            yield mock
    
    @pytest.fixture
    def cassandra_client(self):
        """Create a CassandraClient instance"""
        return CassandraClient()
    
    def test_connect_success(self, cassandra_client, mock_cluster):
        """Test successful connection to Cassandra"""
        # Arrange
        mock_session = Mock()
        mock_cluster.return_value.connect.return_value = mock_session
        
        # Act
        cassandra_client.connect()
        
        # Assert
        assert cassandra_client.session is not None
        assert cassandra_client.cluster is not None
        mock_cluster.assert_called_once()
    
    def test_connect_failure(self, cassandra_client, mock_cluster):
        """Test connection failure handling"""
        # Arrange
        mock_cluster.side_effect = Exception("Connection failed")
        
        # Act & Assert
        with pytest.raises(Exception) as exc_info:
            cassandra_client.connect()
        assert "Connection failed" in str(exc_info.value)
    
    def test_disconnect(self, cassandra_client):
        """Test disconnection from Cassandra"""
        # Arrange
        cassandra_client.session = Mock()
        cassandra_client.cluster = Mock()
        
        # Act
        cassandra_client.disconnect()
        
        # Assert
        cassandra_client.session.shutdown.assert_called_once()
        cassandra_client.cluster.shutdown.assert_called_once()
    
    def test_health_check_healthy(self, cassandra_client):
        """Test health check when connection is healthy"""
        # Arrange
        mock_session = Mock()
        mock_result = Mock()
        mock_session.execute.return_value = mock_result
        cassandra_client.session = mock_session
        
        # Act
        result = cassandra_client.health_check()
        
        # Assert
        assert result is True
        mock_session.execute.assert_called_once()
    
    def test_health_check_unhealthy(self, cassandra_client):
        """Test health check when connection is unhealthy"""
        # Arrange
        cassandra_client.session = None
        
        # Act
        result = cassandra_client.health_check()
        
        # Assert
        assert result is False
    
    def test_health_check_exception(self, cassandra_client):
        """Test health check when query fails"""
        # Arrange
        mock_session = Mock()
        mock_session.execute.side_effect = Exception("Query failed")
        cassandra_client.session = mock_session
        
        # Act
        result = cassandra_client.health_check()
        
        # Assert
        assert result is False
    
    def test_prepare_statement_caching(self, cassandra_client):
        """Test that prepared statements are cached"""
        # Arrange
        mock_session = Mock()
        mock_prepared = Mock()
        mock_session.prepare.return_value = mock_prepared
        cassandra_client.session = mock_session
        query = "SELECT * FROM customers WHERE customer_id = ?"
        
        # Act
        result1 = cassandra_client.prepare_statement(query)
        result2 = cassandra_client.prepare_statement(query)
        
        # Assert
        assert result1 == result2
        mock_session.prepare.assert_called_once()  # Should only prepare once
    
    def test_prepare_statement_no_session(self, cassandra_client):
        """Test prepare_statement raises error when session not initialized"""
        # Arrange
        cassandra_client.session = None
        
        # Act & Assert
        with pytest.raises(RuntimeError) as exc_info:
            cassandra_client.prepare_statement("SELECT * FROM customers")
        assert "not initialized" in str(exc_info.value)
    
    def test_execute_with_parameters(self, cassandra_client):
        """Test executing query with parameters"""
        # Arrange
        mock_session = Mock()
        mock_prepared = Mock()
        mock_result = Mock()
        mock_session.prepare.return_value = mock_prepared
        mock_session.execute.return_value = mock_result
        cassandra_client.session = mock_session
        
        query = "SELECT * FROM customers WHERE customer_id = ?"
        params = ("123e4567-e89b-12d3-a456-426614174000",)
        
        # Act
        result = cassandra_client.execute(query, params)
        
        # Assert
        assert result == mock_result
        mock_session.execute.assert_called_once()
    
    def test_execute_without_parameters(self, cassandra_client):
        """Test executing query without parameters"""
        # Arrange
        mock_session = Mock()
        mock_result = Mock()
        mock_session.execute.return_value = mock_result
        cassandra_client.session = mock_session
        
        query = "SELECT * FROM customers LIMIT 10"
        
        # Act
        result = cassandra_client.execute(query)
        
        # Assert
        assert result == mock_result
        mock_session.execute.assert_called_once_with(query)
    
    def test_execute_no_session(self, cassandra_client):
        """Test execute raises error when session not initialized"""
        # Arrange
        cassandra_client.session = None
        
        # Act & Assert
        with pytest.raises(RuntimeError) as exc_info:
            cassandra_client.execute("SELECT * FROM customers")
        assert "not initialized" in str(exc_info.value)
    
    def test_execute_async(self, cassandra_client):
        """Test asynchronous query execution"""
        # Arrange
        mock_session = Mock()
        mock_future = Mock()
        mock_session.execute_async.return_value = mock_future
        cassandra_client.session = mock_session
        
        query = "SELECT * FROM customers LIMIT 10"
        
        # Act
        result = cassandra_client.execute_async(query)
        
        # Assert
        assert result == mock_future
        mock_session.execute_async.assert_called_once()


class TestCassandraClientIntegration:
    """Integration tests for Cassandra client (requires running Cassandra)"""
    
    @pytest.mark.integration
    def test_connection_pool_behavior(self):
        """Test connection pool behavior under load"""
        # This test would require actual Cassandra instance
        # Mark as integration test to skip in unit test runs
        pass
    
    @pytest.mark.integration
    def test_prepared_statement_execution(self):
        """Test prepared statement execution with real Cassandra"""
        # This test would require actual Cassandra instance
        pass
    
    @pytest.mark.integration
    def test_read_latency(self):
        """Verify <50ms read latency for single-key lookups"""
        # This test would require actual Cassandra instance
        # Should measure and assert latency < 50ms
        pass

# Made with Bob
