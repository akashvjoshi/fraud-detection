"""Presto/Iceberg database connection for analytical queries"""
from typing import Optional, List, Dict, Any
import logging
from prestodb import dbapi
from prestodb.auth import BasicAuthentication

from app.core.config import settings

logger = logging.getLogger(__name__)


class PrestoClient:
    """Presto connection manager for querying Iceberg tables"""
    
    def __init__(self):
        self.connection: Optional[dbapi.Connection] = None
        self._cursor: Optional[dbapi.Cursor] = None
    
    def connect(self) -> None:
        """Establish connection to Presto/Watsonx.data"""
        try:
            # Configure authentication
            auth = BasicAuthentication(
                settings.PRESTO_USER,
                settings.PRESTO_BEARER_TOKEN
            )
            
            self.connection = dbapi.connect(
                host=settings.PRESTO_HOST,
                port=settings.PRESTO_PORT,
                user=settings.PRESTO_USER,
                catalog=settings.PRESTO_CATALOG,
                schema=settings.PRESTO_SCHEMA,
                http_scheme='https',
                auth=auth
            )
            
            logger.info(f"Connected to Presto at {settings.PRESTO_HOST}:{settings.PRESTO_PORT}")
            
        except Exception as e:
            logger.error(f"Failed to connect to Presto: {e}")
            raise
    
    def disconnect(self) -> None:
        """Close Presto connection"""
        if self._cursor:
            self._cursor.close()
            self._cursor = None
        if self.connection:
            self.connection.close()
            self.connection = None
        logger.info("Disconnected from Presto")
    
    def health_check(self) -> bool:
        """Check if Presto connection is healthy"""
        try:
            if not self.connection:
                return False
            
            cursor = self.connection.cursor()
            cursor.execute("SELECT 1")
            result = cursor.fetchone()
            cursor.close()
            return result is not None
        except Exception as e:
            logger.error(f"Presto health check failed: {e}")
            return False
    
    def execute_query(
        self, 
        query: str, 
        parameters: Optional[Dict[str, Any]] = None,
        timeout: Optional[int] = None
    ) -> List[tuple]:
        """
        Execute a query and return all results
        
        Args:
            query: SQL query to execute
            parameters: Optional query parameters
            timeout: Query timeout in seconds
            
        Returns:
            List of result tuples
        """
        if not self.connection:
            raise RuntimeError("Presto connection not initialized")
        
        try:
            cursor = self.connection.cursor()
            
            # Set query timeout if provided
            if timeout:
                cursor.execute(f"SET SESSION query_max_run_time = '{timeout}s'")
            
            # Execute query
            if parameters:
                cursor.execute(query, parameters)
            else:
                cursor.execute(query)
            
            # Fetch all results
            results = cursor.fetchall()
            cursor.close()
            
            return results
            
        except Exception as e:
            logger.error(f"Query execution failed: {e}")
            raise
    
    def execute_query_with_description(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None,
        timeout: Optional[int] = None
    ) -> tuple[List[tuple], List[tuple]]:
        """
        Execute a query and return results with column descriptions
        
        Returns:
            Tuple of (results, column_descriptions)
        """
        if not self.connection:
            raise RuntimeError("Presto connection not initialized")
        
        try:
            cursor = self.connection.cursor()
            
            if timeout:
                cursor.execute(f"SET SESSION query_max_run_time = '{timeout}s'")
            
            if parameters:
                cursor.execute(query, parameters)
            else:
                cursor.execute(query)
            
            results = cursor.fetchall()
            description = cursor.description
            cursor.close()
            
            return results, description
            
        except Exception as e:
            logger.error(f"Query execution failed: {e}")
            raise
    
    def execute_federated_query(
        self,
        query: str,
        timeout: Optional[int] = 60
    ) -> List[tuple]:
        """
        Execute a federated query that joins Cassandra and Iceberg data
        
        Args:
            query: SQL query joining cassandra and iceberg_data catalogs
            timeout: Query timeout in seconds (default 60s)
            
        Returns:
            List of result tuples
        """
        return self.execute_query(query, timeout=timeout)


# Global Presto client instance
presto_client = PrestoClient()


def get_presto_client() -> PrestoClient:
    """Dependency injection for Presto client"""
    return presto_client

# Made with Bob
