"""Cassandra database connection and operations"""
from typing import Optional, List, Dict, Any
import logging

# Set event loop implementation before importing cassandra
import os
os.environ.setdefault('CASSANDRA_DRIVER_EVENT_LOOP_IMPL', 'asyncio')

from cassandra.cluster import Cluster, Session
from cassandra.auth import PlainTextAuthProvider
from cassandra.policies import DCAwareRoundRobinPolicy, TokenAwarePolicy
from cassandra.query import PreparedStatement

from app.core.config import settings

logger = logging.getLogger(__name__)


class CassandraClient:
    """Cassandra connection pool manager with prepared statement caching"""
    
    def __init__(self):
        self.cluster: Optional[Cluster] = None
        self.session: Optional[Session] = None
        self._prepared_statements: Dict[str, PreparedStatement] = {}
    
    def connect(self) -> None:
        """Establish connection to Cassandra cluster"""
        try:
            auth_provider = PlainTextAuthProvider(
                username=settings.CASSANDRA_USERNAME,
                password=settings.CASSANDRA_PASSWORD
            )
            
            # Configure load balancing policy
            load_balancing_policy = TokenAwarePolicy(
                DCAwareRoundRobinPolicy()
            )
            
            self.cluster = Cluster(
                contact_points=[settings.CASSANDRA_HOST],
                port=settings.CASSANDRA_PORT,
                auth_provider=auth_provider,
                load_balancing_policy=load_balancing_policy,
                protocol_version=4
            )
            
            self.session = self.cluster.connect(settings.CASSANDRA_KEYSPACE)
            logger.info(f"Connected to Cassandra at {settings.CASSANDRA_HOST}:{settings.CASSANDRA_PORT}")
            
        except Exception as e:
            logger.error(f"Failed to connect to Cassandra: {e}")
            raise
    
    def disconnect(self) -> None:
        """Close Cassandra connection"""
        if self.session:
            self.session.shutdown()
        if self.cluster:
            self.cluster.shutdown()
        logger.info("Disconnected from Cassandra")
    
    def health_check(self) -> bool:
        """Check if Cassandra connection is healthy"""
        try:
            if not self.session:
                return False
            
            # Simple query to verify connection
            result = self.session.execute("SELECT release_version FROM system.local")
            return result is not None
        except Exception as e:
            logger.error(f"Cassandra health check failed: {e}")
            return False
    
    def prepare_statement(self, query: str) -> PreparedStatement:
        """Prepare and cache a CQL statement"""
        if query not in self._prepared_statements:
            if not self.session:
                raise RuntimeError("Cassandra session not initialized")
            
            self._prepared_statements[query] = self.session.prepare(query)
            logger.debug(f"Prepared statement cached: {query[:50]}...")
        
        return self._prepared_statements[query]
    
    def execute(self, query: str, parameters: Optional[tuple] = None) -> Any:
        """Execute a CQL query with optional parameters"""
        if not self.session:
            raise RuntimeError("Cassandra session not initialized")
        
        try:
            if parameters:
                prepared = self.prepare_statement(query)
                return self.session.execute(prepared, parameters)
            else:
                return self.session.execute(query)
        except Exception as e:
            logger.error(f"Query execution failed: {e}")
            raise
    
    def execute_async(self, query: str, parameters: Optional[tuple] = None):
        """Execute a CQL query asynchronously"""
        if not self.session:
            raise RuntimeError("Cassandra session not initialized")
        
        try:
            if parameters:
                prepared = self.prepare_statement(query)
                return self.session.execute_async(prepared, parameters)
            else:
                return self.session.execute_async(query)
        except Exception as e:
            logger.error(f"Async query execution failed: {e}")
            raise


# Global Cassandra client instance
cassandra_client = CassandraClient()


def get_cassandra_client() -> CassandraClient:
    """Dependency injection for Cassandra client"""
    return cassandra_client

# Made with Bob
