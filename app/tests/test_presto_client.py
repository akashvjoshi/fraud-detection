"""Tests for Presto client connection and operations"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from app.db.presto_client import PrestoClient


class TestPrestoClient:
    """Test suite for PrestoClient"""
    
    @pytest.fixture
    def mock_dbapi(self):
        """Mock prestodb.dbapi"""
        with patch('app.db.presto_client.dbapi') as mock:
            yield mock
    
    @pytest.fixture
    def presto_client(self):
        """Create a PrestoClient instance"""
        return PrestoClient()
    
    def test_connect_success(self, presto_client, mock_dbapi):
        """Test successful connection to Presto"""
        # Arrange
        mock_connection = Mock()
        mock_dbapi.connect.return_value = mock_connection
        
        # Act
        presto_client.connect()
        
        # Assert
        assert presto_client.connection is not None
        mock_dbapi.connect.assert_called_once()
    
    def test_connect_failure(self, presto_client, mock_dbapi):
        """Test connection failure handling"""
        # Arrange
        mock_dbapi.connect.side_effect = Exception("Connection failed")
        
        # Act & Assert
        with pytest.raises(Exception) as exc_info:
            presto_client.connect()
        assert "Connection failed" in str(exc_info.value)
    
    def test_disconnect(self, presto_client):
        """Test disconnection from Presto"""
        # Arrange
        mock_connection = Mock()
        mock_cursor = Mock()
        presto_client.connection = mock_connection
        presto_client._cursor = mock_cursor
        
        # Act
        presto_client.disconnect()
        
        # Assert
        mock_cursor.close.assert_called_once()
        mock_connection.close.assert_called_once()
        assert presto_client.connection is None
        assert presto_client._cursor is None
    
    def test_health_check_healthy(self, presto_client):
        """Test health check when connection is healthy"""
        # Arrange
        mock_connection = Mock()
        mock_cursor = Mock()
        mock_cursor.fetchone.return_value = (1,)
        mock_connection.cursor.return_value = mock_cursor
        presto_client.connection = mock_connection
        
        # Act
        result = presto_client.health_check()
        
        # Assert
        assert result is True
        mock_cursor.execute.assert_called_once_with("SELECT 1")
    
    def test_health_check_unhealthy(self, presto_client):
        """Test health check when connection is unhealthy"""
        # Arrange
        presto_client.connection = None
        
        # Act
        result = presto_client.health_check()
        
        # Assert
        assert result is False
    
    def test_health_check_exception(self, presto_client):
        """Test health check when query fails"""
        # Arrange
        mock_connection = Mock()
        mock_connection.cursor.side_effect = Exception("Query failed")
        presto_client.connection = mock_connection
        
        # Act
        result = presto_client.health_check()
        
        # Assert
        assert result is False
    
    def test_execute_query_success(self, presto_client):
        """Test successful query execution"""
        # Arrange
        mock_connection = Mock()
        mock_cursor = Mock()
        mock_results = [(1, 'test'), (2, 'data')]
        mock_cursor.fetchall.return_value = mock_results
        mock_connection.cursor.return_value = mock_cursor
        presto_client.connection = mock_connection
        
        query = "SELECT * FROM transactions_archive LIMIT 2"
        
        # Act
        results = presto_client.execute_query(query)
        
        # Assert
        assert results == mock_results
        mock_cursor.execute.assert_called_once_with(query)
        mock_cursor.close.assert_called_once()
    
    def test_execute_query_with_timeout(self, presto_client):
        """Test query execution with timeout"""
        # Arrange
        mock_connection = Mock()
        mock_cursor = Mock()
        mock_cursor.fetchall.return_value = []
        mock_connection.cursor.return_value = mock_cursor
        presto_client.connection = mock_connection
        
        query = "SELECT * FROM transactions_archive"
        timeout = 30
        
        # Act
        presto_client.execute_query(query, timeout=timeout)
        
        # Assert
        calls = mock_cursor.execute.call_args_list
        assert len(calls) == 2
        assert "query_max_run_time" in str(calls[0])
        assert query in str(calls[1])
    
    def test_execute_query_with_parameters(self, presto_client):
        """Test query execution with parameters"""
        # Arrange
        mock_connection = Mock()
        mock_cursor = Mock()
        mock_cursor.fetchall.return_value = []
        mock_connection.cursor.return_value = mock_cursor
        presto_client.connection = mock_connection
        
        query = "SELECT * FROM transactions_archive WHERE customer_id = ?"
        params = {"customer_id": "123"}
        
        # Act
        presto_client.execute_query(query, parameters=params)
        
        # Assert
        mock_cursor.execute.assert_called_with(query, params)
    
    def test_execute_query_no_connection(self, presto_client):
        """Test execute_query raises error when connection not initialized"""
        # Arrange
        presto_client.connection = None
        
        # Act & Assert
        with pytest.raises(RuntimeError) as exc_info:
            presto_client.execute_query("SELECT 1")
        assert "not initialized" in str(exc_info.value)
    
    def test_execute_query_with_description(self, presto_client):
        """Test query execution with column descriptions"""
        # Arrange
        mock_connection = Mock()
        mock_cursor = Mock()
        mock_results = [(1, 'test')]
        mock_description = [('id', 'integer'), ('name', 'varchar')]
        mock_cursor.fetchall.return_value = mock_results
        mock_cursor.description = mock_description
        mock_connection.cursor.return_value = mock_cursor
        presto_client.connection = mock_connection
        
        query = "SELECT id, name FROM customers"
        
        # Act
        results, description = presto_client.execute_query_with_description(query)
        
        # Assert
        assert results == mock_results
        assert description == mock_description
    
    def test_execute_federated_query(self, presto_client):
        """Test federated query execution"""
        # Arrange
        mock_connection = Mock()
        mock_cursor = Mock()
        mock_results = [(1, 'combined_data')]
        mock_cursor.fetchall.return_value = mock_results
        mock_connection.cursor.return_value = mock_cursor
        presto_client.connection = mock_connection
        
        query = """
        SELECT c.customer_id, c.email, t.amount
        FROM cassandra.financial.customers c
        JOIN iceberg_data.financial.transactions_archive t
        ON c.customer_id = t.customer_id
        """
        
        # Act
        results = presto_client.execute_federated_query(query)
        
        # Assert
        assert results == mock_results
        # Should set timeout
        calls = mock_cursor.execute.call_args_list
        assert len(calls) == 2  # timeout + query


class TestPrestoClientIntegration:
    """Integration tests for Presto client (requires running Presto)"""
    
    @pytest.mark.integration
    def test_simple_iceberg_query(self):
        """Test simple query on Iceberg table"""
        # This test would require actual Presto/Watsonx.data instance
        pass
    
    @pytest.mark.integration
    def test_query_performance(self):
        """Verify query performance on partitioned data"""
        # This test would require actual Presto/Watsonx.data instance
        pass
    
    @pytest.mark.integration
    def test_federated_query_performance(self):
        """Test federated query combining Cassandra + Iceberg (<3s for 1 year history)"""
        # This test would require actual infrastructure
        pass

# Made with Bob
