# Real-Time Fraud Detection System - Design Document

## Document Information
- **Project**: Real-Time Fraud Detection System
- **Version**: 1.0
- **Last Updated**: 2026-06-10
- **Status**: Draft
- **Domain**: Financial Services

---

## Table of Contents
1. [Architecture Overview](#architecture-overview)
2. [Technology Stack](#technology-stack)
3. [Data Access Patterns](#data-access-patterns)
4. [API Endpoint Design](#api-endpoint-design)
5. [Security Architecture](#security-architecture)
6. [Performance Considerations](#performance-considerations)
7. [Deployment Architecture](#deployment-architecture)

---

## Architecture Overview

### System Architecture
The Real-Time Fraud Detection System follows a microservices architecture with:
- **Hot Path**: Real-time transaction processing using Cassandra for sub-100ms latency
- **Cold Path**: Historical analysis and reporting using Iceberg via Presto
- **Federated Queries**: Combining hot and cold data for comprehensive insights
- **Event-Driven**: Asynchronous processing for alerts and notifications

### Data Storage Strategy
- **Cassandra (financial keyspace)**: Operational data with <30 day retention
  - Current customer profiles and risk tiers
  - Live account balances
  - In-flight transaction authorizations
  - Recent card transactions (30 days)
  - Pending transfers
  - Open fraud alerts
  
- **Iceberg (iceberg_data.financial)**: Historical and analytical data
  - Transaction archive (>30 days)
  - Monthly account statements
  - Fraud training labels for ML
  - Risk assessment history (quarterly snapshots)
  - Portfolio metrics
  - Regulatory filings
  - External market data

---

## Technology Stack

### Backend Framework
**FastAPI (Python 3.11+)**
- **Rationale**: 
  - Native async/await support for high-throughput transaction processing
  - Automatic OpenAPI documentation generation
  - Built-in data validation with Pydantic
  - Excellent performance (comparable to Node.js/Go)
  - Rich ecosystem for ML integration (scikit-learn, TensorFlow)
  - Type hints for better code quality

### Database Drivers
- **cassandra-driver (DataStax Python Driver)**: Cassandra connectivity
- **prestodb or trino-python-client**: Presto/Trino connectivity for Iceberg queries
- **Connection pooling**: Maintain persistent connections for low latency

### Caching Layer
**Redis**
- Cache fraud detection rules
- Cache customer risk profiles
- Session management
- Rate limiting for API endpoints

### Message Queue
**Apache Kafka**
- Real-time transaction event streaming
- Fraud alert notifications
- Audit log streaming
- Decoupling transaction ingestion from processing

### Machine Learning
- **scikit-learn**: Anomaly detection models
- **XGBoost/LightGBM**: Gradient boosting for fraud scoring
- **MLflow**: Model versioning and deployment
- **Feature store**: Redis for real-time features, Iceberg for historical features

### Authentication & Authorization
- **OAuth 2.0 / OpenID Connect**: User authentication
- **JWT tokens**: Stateless session management
- **Role-Based Access Control (RBAC)**: Fine-grained permissions
- **Multi-Factor Authentication**: TOTP (Time-based One-Time Password)

### Monitoring & Observability
- **Prometheus**: Metrics collection
- **Grafana**: Dashboards and visualization
- **OpenTelemetry**: Distributed tracing
- **ELK Stack**: Centralized logging (Elasticsearch, Logstash, Kibana)

### API Gateway
**Kong or AWS API Gateway**
- Rate limiting
- Request/response transformation
- API versioning
- SSL termination

### Container Orchestration
**Kubernetes**
- Auto-scaling based on transaction volume
- Rolling deployments
- Health checks and self-healing
- Resource management

---

## Data Access Patterns

### Pattern 1: Real-Time Transaction Authorization (REQ-001, REQ-002, REQ-003)
**Use Case**: Authorize incoming transaction in <100ms

**Data Flow**:
1. **Read from Cassandra** (parallel):
   - `customers` → Get customer risk_tier, account_status
   - `accounts` → Get current_balance, available_balance, status
   - `card_status_current` → Get card status
   - `card_transactions_recent` → Get last 30 days transactions for velocity check

2. **Read from Redis Cache**:
   - Active fraud detection rules
   - Customer behavioral profile
   - Recent transaction patterns (last 1 hour)

3. **Write to Cassandra**:
   - `transactions_authorizing` → Insert authorization request
   - `card_transactions_recent` → Insert if approved

4. **Publish to Kafka**:
   - Transaction event for downstream processing
   - Alert event if high risk

**Query Examples**:
```sql
-- Cassandra: Get customer profile
SELECT customer_id, risk_tier, account_status, kyc_verified 
FROM financial.customers 
WHERE customer_id = ?;

-- Cassandra: Get account balance
SELECT account_id, current_balance, available_balance, status 
FROM financial.accounts 
WHERE account_id = ?;

-- Cassandra: Get recent transactions for velocity check
SELECT txn_timestamp, amount, merchant_country 
FROM financial.card_transactions_recent 
WHERE card_id = ? AND txn_date >= ?
LIMIT 100;
```

**Performance Target**: <50ms for Cassandra reads, <100ms total

---

### Pattern 2: Fraud Investigation Dashboard (REQ-007, REQ-008)
**Use Case**: Display prioritized list of flagged transactions with details

**Data Flow**:
1. **Read from Cassandra**:
   - `fraud_alerts_open` → Get all open alerts for analyst
   - `customers` → Get customer profile for each alert
   - `card_transactions_recent` → Get triggering transaction details

2. **Read from Iceberg** (federated query via Presto):
   - `transactions_archive` → Get historical transaction patterns
   - `fraud_training_labels` → Get similar fraud cases
   - `risk_assessment_history` → Get customer risk trend

**Query Examples**:
```sql
-- Cassandra: Get open fraud alerts
SELECT alert_id, customer_id, raised_at, severity, alert_type, 
       triggering_txn_id, risk_score, status
FROM financial.fraud_alerts_open
WHERE customer_id = ?
ORDER BY raised_at DESC;

-- Federated Query (Presto): Get customer transaction history with fraud labels
SELECT 
    t.transaction_id,
    t.txn_timestamp,
    t.amount,
    t.merchant_name,
    t.merchant_category,
    f.is_fraud,
    f.fraud_type
FROM iceberg_data.financial.transactions_archive t
LEFT JOIN iceberg_data.financial.fraud_training_labels f
    ON t.transaction_id = f.transaction_id
WHERE t.customer_id = ?
    AND t.txn_year >= YEAR(CURRENT_DATE - INTERVAL '6' MONTH)
ORDER BY t.txn_timestamp DESC
LIMIT 100;
```

**Performance Target**: <2s for dashboard load

---

### Pattern 3: Customer Transaction History (REQ-008, REQ-018)
**Use Case**: View complete transaction history for a customer

**Data Flow**:
1. **Read from Cassandra** (hot data):
   - `card_transactions_recent` → Last 30 days

2. **Read from Iceberg** (cold data):
   - `transactions_archive` → Older than 30 days

3. **Federated Query** (combine hot + cold):
```sql
-- Presto federated query combining Cassandra and Iceberg
SELECT 
    transaction_id,
    txn_timestamp,
    amount,
    merchant_name,
    merchant_category,
    'recent' as source
FROM cassandra.financial.card_transactions_recent
WHERE card_id = CAST(? AS UUID)
    AND txn_date >= CURRENT_DATE - INTERVAL '30' DAY

UNION ALL

SELECT 
    transaction_id,
    txn_timestamp,
    amount,
    merchant_name,
    merchant_category,
    'archive' as source
FROM iceberg_data.financial.transactions_archive
WHERE customer_id = ?
    AND txn_year >= YEAR(CURRENT_DATE - INTERVAL '1' YEAR)

ORDER BY txn_timestamp DESC
LIMIT 500;
```

**Performance Target**: <3s for 1 year of history

---

### Pattern 4: Fraud Risk Scoring (REQ-002, REQ-004, REQ-011)
**Use Case**: Calculate fraud risk score for transaction

**Data Flow**:
1. **Read from Cassandra** (real-time features):
   - `card_transactions_recent` → Velocity (transaction count/amount in last 1h, 24h)
   - `customers` → Current risk tier
   - `accounts` → Account age, balance

2. **Read from Redis Cache**:
   - Customer behavioral profile (avg transaction amount, typical merchants)
   - Device fingerprint history
   - Geolocation history

3. **Read from Iceberg** (historical features):
   - `transactions_archive` → 90-day transaction statistics
   - `fraud_training_labels` → Historical fraud patterns
   - `risk_assessment_history` → Risk score trend

**Feature Calculation**:
- **Velocity Features**: Count and sum of transactions in last 1h, 6h, 24h
- **Geolocation Features**: Distance from last transaction, impossible travel detection
- **Behavioral Features**: Deviation from customer's normal patterns
- **Network Features**: Connections to known fraudulent accounts
- **Temporal Features**: Time of day, day of week patterns

**ML Model Input**:
```python
features = {
    'amount': transaction.amount,
    'hour_of_day': transaction.timestamp.hour,
    'day_of_week': transaction.timestamp.weekday(),
    'merchant_category': transaction.merchant_category,
    'merchant_country': transaction.merchant_country,
    'txn_count_1h': velocity_1h.count,
    'txn_amount_1h': velocity_1h.sum,
    'txn_count_24h': velocity_24h.count,
    'txn_amount_24h': velocity_24h.sum,
    'distance_from_last': geo_distance,
    'time_since_last': time_delta,
    'amount_vs_avg': amount / customer_avg_amount,
    'new_merchant': is_new_merchant,
    'risk_tier': customer.risk_tier_encoded,
    'account_age_days': account_age,
    'fraud_rate_merchant_category': historical_fraud_rate
}
```

**Performance Target**: <50ms for feature extraction, <20ms for model inference

---

### Pattern 5: Compliance Reporting (REQ-017, REQ-018, REQ-019)
**Use Case**: Generate regulatory compliance reports

**Data Flow**:
1. **Read from Iceberg** (analytical queries):
   - `transactions_archive` → All transactions in date range
   - `fraud_training_labels` → Confirmed fraud cases
   - `regulatory_filings` → SAR/CTR filings
   - `account_statements_monthly` → Account activity summaries

**Query Examples**:
```sql
-- Monthly fraud detection summary
SELECT 
    DATE_TRUNC('month', txn_timestamp) as month,
    COUNT(*) as total_transactions,
    SUM(amount) as total_volume,
    COUNT(CASE WHEN f.is_fraud THEN 1 END) as fraud_count,
    SUM(CASE WHEN f.is_fraud THEN t.amount ELSE 0 END) as fraud_amount,
    COUNT(DISTINCT t.customer_id) as unique_customers
FROM iceberg_data.financial.transactions_archive t
LEFT JOIN iceberg_data.financial.fraud_training_labels f
    ON t.transaction_id = f.transaction_id
WHERE t.txn_year = ?
    AND t.txn_month BETWEEN ? AND ?
GROUP BY DATE_TRUNC('month', txn_timestamp)
ORDER BY month;

-- Regulatory filings report
SELECT 
    filing_type,
    COUNT(*) as filing_count,
    SUM(amount_reported) as total_amount,
    status
FROM iceberg_data.financial.regulatory_filings
WHERE filing_year = ?
    AND filing_month BETWEEN ? AND ?
GROUP BY filing_type, status
ORDER BY filing_type, status;
```

**Performance Target**: <60s for 1 million transactions

---

### Pattern 6: Anomaly Detection & Pattern Recognition (REQ-011, REQ-012)
**Use Case**: Identify unusual patterns and emerging fraud trends

**Data Flow**:
1. **Batch Processing** (scheduled jobs):
   - Read from `transactions_archive` → Last 7 days of transactions
   - Read from `fraud_training_labels` → Known fraud patterns
   - Apply clustering algorithms (DBSCAN, Isolation Forest)
   - Identify outliers and new patterns

2. **Write Results**:
   - Store detected patterns in Redis for real-time rule matching
   - Update fraud detection rules in database
   - Generate alerts for analysts

**Query Examples**:
```sql
-- Identify high-risk merchant categories
SELECT 
    merchant_category,
    COUNT(*) as txn_count,
    COUNT(CASE WHEN f.is_fraud THEN 1 END) as fraud_count,
    CAST(COUNT(CASE WHEN f.is_fraud THEN 1 END) AS DOUBLE) / COUNT(*) as fraud_rate,
    AVG(t.amount) as avg_amount
FROM iceberg_data.financial.transactions_archive t
LEFT JOIN iceberg_data.financial.fraud_training_labels f
    ON t.transaction_id = f.transaction_id
WHERE t.txn_timestamp >= CURRENT_DATE - INTERVAL '30' DAY
GROUP BY merchant_category
HAVING COUNT(*) >= 100
ORDER BY fraud_rate DESC
LIMIT 50;

-- Detect velocity anomalies
SELECT 
    customer_id,
    DATE(txn_timestamp) as txn_date,
    COUNT(*) as daily_txn_count,
    SUM(amount) as daily_amount,
    AVG(amount) as avg_txn_amount
FROM iceberg_data.financial.transactions_archive
WHERE txn_timestamp >= CURRENT_DATE - INTERVAL '90' DAY
GROUP BY customer_id, DATE(txn_timestamp)
HAVING COUNT(*) > 20 OR SUM(amount) > 10000
ORDER BY daily_txn_count DESC;
```

**Performance Target**: Batch processing completes within 15 minutes for 1M transactions

---

### Pattern 7: Customer Spend Analysis (REQ-020)
**Use Case**: Compare recent spending against historical patterns

**Data Flow**:
1. **Read from Cassandra**:
   - `card_transactions_recent` → Last 30 days

2. **Read from Iceberg**:
   - `transactions_archive` → Historical baseline (90-180 days)
   - `account_statements_monthly` → Monthly spending patterns

**Federated Query**:
```sql
-- Compare recent vs historical spending
WITH recent_spend AS (
    SELECT 
        customer_id,
        COUNT(*) as recent_txn_count,
        SUM(amount) as recent_total,
        AVG(amount) as recent_avg
    FROM cassandra.financial.card_transactions_recent
    WHERE customer_id = CAST(? AS UUID)
        AND txn_date >= CURRENT_DATE - INTERVAL '30' DAY
    GROUP BY customer_id
),
historical_spend AS (
    SELECT 
        customer_id,
        AVG(daily_txn_count) as hist_avg_daily_count,
        AVG(daily_amount) as hist_avg_daily_amount
    FROM (
        SELECT 
            customer_id,
            DATE(txn_timestamp) as txn_date,
            COUNT(*) as daily_txn_count,
            SUM(amount) as daily_amount
        FROM iceberg_data.financial.transactions_archive
        WHERE customer_id = ?
            AND txn_timestamp >= CURRENT_DATE - INTERVAL '180' DAY
            AND txn_timestamp < CURRENT_DATE - INTERVAL '30' DAY
        GROUP BY customer_id, DATE(txn_timestamp)
    )
    GROUP BY customer_id
)
SELECT 
    r.customer_id,
    r.recent_txn_count,
    r.recent_total,
    r.recent_avg,
    h.hist_avg_daily_count * 30 as expected_monthly_count,
    h.hist_avg_daily_amount * 30 as expected_monthly_amount,
    (r.recent_total - h.hist_avg_daily_amount * 30) / (h.hist_avg_daily_amount * 30) as spend_deviation_pct
FROM recent_spend r
JOIN historical_spend h ON r.customer_id = h.customer_id;
```

**Performance Target**: <5s for analysis

---

### Pattern 8: Fraud Alert Management (REQ-005, REQ-009, REQ-010)
**Use Case**: Create, update, and collaborate on fraud alerts

**Data Flow**:
1. **Write to Cassandra**:
   - `fraud_alerts_open` → Create new alert
   
2. **Read from Cassandra**:
   - `fraud_alerts_open` → Get alert details
   - `customers` → Get customer context
   - `card_transactions_recent` → Get related transactions

3. **Update Cassandra**:
   - `fraud_alerts_open` → Update status, assigned_to
   - `card_status_current` → Block card if needed
   - `accounts` → Freeze account if needed

4. **Publish to Kafka**:
   - Alert notification event
   - Customer notification event

**Query Examples**:
```sql
-- Create fraud alert
INSERT INTO financial.fraud_alerts_open (
    customer_id, alert_id, raised_at, severity, alert_type,
    triggering_txn_id, risk_score, status, assigned_to
) VALUES (?, ?, ?, ?, ?, ?, ?, 'open', NULL);

-- Update alert status
UPDATE financial.fraud_alerts_open
SET status = ?, assigned_to = ?
WHERE customer_id = ? AND alert_id = ?;

-- Get analyst's queue
SELECT * FROM financial.fraud_alerts_open
WHERE assigned_to = ?
ORDER BY severity DESC, raised_at ASC;
```

**Performance Target**: <100ms for alert creation, <50ms for updates

---

## API Endpoint Design

### Endpoint to Requirements Mapping

| Endpoint | Method | Requirements | Description |
|----------|--------|--------------|-------------|
| `/api/v1/transactions/authorize` | POST | REQ-001, REQ-002, REQ-003, REQ-004 | Authorize transaction in real-time |
| `/api/v1/transactions/{id}` | GET | REQ-008 | Get transaction details |
| `/api/v1/transactions/search` | POST | REQ-007, REQ-008 | Search transactions with filters |
| `/api/v1/customers/{id}/transactions` | GET | REQ-008, REQ-018 | Get customer transaction history |
| `/api/v1/customers/{id}/profile` | GET | REQ-008 | Get customer profile and risk info |
| `/api/v1/customers/{id}/risk-score` | GET | REQ-002, REQ-013 | Get current risk score and factors |
| `/api/v1/alerts` | GET | REQ-005, REQ-007 | List fraud alerts (filtered) |
| `/api/v1/alerts` | POST | REQ-005 | Create fraud alert |
| `/api/v1/alerts/{id}` | GET | REQ-008 | Get alert details |
| `/api/v1/alerts/{id}` | PATCH | REQ-009 | Update alert status/assignment |
| `/api/v1/alerts/{id}/notes` | POST | REQ-010 | Add note to alert |
| `/api/v1/alerts/{id}/notes` | GET | REQ-010 | Get alert notes |
| `/api/v1/decisions` | POST | REQ-009 | Make decision on flagged transaction |
| `/api/v1/decisions/{id}/override` | POST | REQ-014, REQ-015 | Override decision with MFA |
| `/api/v1/rules` | GET | REQ-021 | List fraud detection rules |
| `/api/v1/rules` | POST | REQ-021 | Create fraud detection rule |
| `/api/v1/rules/{id}` | GET | REQ-021 | Get rule details |
| `/api/v1/rules/{id}` | PUT | REQ-021 | Update fraud detection rule |
| `/api/v1/rules/{id}` | DELETE | REQ-021 | Delete fraud detection rule |
| `/api/v1/rules/{id}/versions` | GET | REQ-022 | Get rule version history |
| `/api/v1/rules/{id}/performance` | GET | REQ-023 | Get rule performance metrics |
| `/api/v1/whitelist` | GET | REQ-016 | List whitelist entries |
| `/api/v1/whitelist` | POST | REQ-016 | Add whitelist entry |
| `/api/v1/whitelist/{id}` | DELETE | REQ-016 | Remove whitelist entry |
| `/api/v1/reports/fraud-summary` | GET | REQ-017, REQ-018 | Get fraud detection summary |
| `/api/v1/reports/compliance` | GET | REQ-019 | Generate compliance report |
| `/api/v1/reports/trends` | GET | REQ-020 | Get fraud trend analysis |
| `/api/v1/reports/rule-performance` | GET | REQ-023 | Get rule performance report |
| `/api/v1/analytics/patterns` | GET | REQ-012 | Get detected fraud patterns |
| `/api/v1/analytics/anomalies` | GET | REQ-011 | Get detected anomalies |
| `/api/v1/models/performance` | GET | REQ-013 | Get ML model performance metrics |
| `/api/v1/notifications/send` | POST | REQ-005, REQ-006 | Send notification |
| `/api/v1/auth/login` | POST | REQ-033 | User login |
| `/api/v1/auth/mfa/verify` | POST | REQ-014, REQ-033 | Verify MFA token |
| `/api/v1/auth/refresh` | POST | REQ-033 | Refresh access token |
| `/api/v1/health` | GET | - | Health check endpoint |
| `/api/v1/metrics` | GET | - | System metrics (Prometheus format) |

---

## Security Architecture

### Authentication Flow
1. User submits credentials to `/api/v1/auth/login`
2. System validates credentials against identity provider
3. System initiates MFA challenge (TOTP)
4. User submits MFA code to `/api/v1/auth/mfa/verify`
5. System issues JWT access token (15 min expiry) and refresh token (7 day expiry)
6. Client includes access token in `Authorization: Bearer <token>` header
7. API Gateway validates JWT signature and expiration
8. Backend validates user permissions for requested resource

### Authorization Model
**Roles**:
- `fraud_analyst`: Can view alerts, make decisions, add notes
- `senior_analyst`: Can override decisions, update rules
- `compliance_officer`: Can generate reports, view audit logs
- `customer_service`: Can view customer data, limited override capability
- `system_admin`: Full system access, user management

**Permissions** (examples):
- `transactions:read`: View transaction details
- `transactions:authorize`: Authorize transactions
- `alerts:read`: View fraud alerts
- `alerts:write`: Create/update alerts
- `alerts:assign`: Assign alerts to analysts
- `decisions:make`: Make decisions on flagged transactions
- `decisions:override`: Override system decisions
- `rules:read`: View fraud rules
- `rules:write`: Create/update fraud rules
- `reports:generate`: Generate reports
- `whitelist:manage`: Manage whitelist entries

### Data Encryption
- **In Transit**: TLS 1.3 for all API communications
- **At Rest**: 
  - Cassandra: Transparent Data Encryption (TDE)
  - Iceberg: Parquet file encryption
  - Redis: Encryption at rest enabled
- **PII Masking**: Automatic masking of sensitive fields based on user role
  - Full SSN → Last 4 digits
  - Full card number → Last 4 digits
  - Full account number → Masked format

### Audit Logging
All API requests logged with:
- User ID and role
- Timestamp
- Endpoint and method
- Request parameters (sanitized)
- Response status
- IP address
- User agent

Stored in Elasticsearch for 7 years with immutable indices.

---

## Performance Considerations

### Latency Targets
- **Transaction Authorization**: <100ms (p95), <150ms (p99)
- **Dashboard Load**: <2s
- **Search Results**: <3s
- **Report Generation**: <60s for 1M transactions
- **API Response Time**: <500ms (p95) for read operations

### Throughput Targets
- **Transaction Processing**: 10,000 TPS sustained, 50,000 TPS peak
- **API Requests**: 5,000 RPS sustained
- **Concurrent Users**: 1,000 analysts

### Optimization Strategies
1. **Connection Pooling**: Maintain persistent connections to Cassandra and Presto
2. **Query Optimization**: Use prepared statements, appropriate indexes
3. **Caching**: Redis for frequently accessed data (rules, customer profiles)
4. **Async Processing**: Kafka for non-blocking operations (notifications, audit logs)
5. **Database Partitioning**: Cassandra partitioned by customer_id, date; Iceberg partitioned by year/month
6. **Read Replicas**: Cassandra replication factor 3 for high availability
7. **CDN**: Static assets served via CDN
8. **API Rate Limiting**: Prevent abuse and ensure fair usage

### Monitoring Metrics
- Transaction processing latency (p50, p95, p99)
- API response times by endpoint
- Database query performance
- Cache hit rates
- Error rates by endpoint
- Kafka consumer lag
- ML model inference time
- System resource utilization (CPU, memory, disk I/O)

---

## Deployment Architecture

### Infrastructure Components
- **API Gateway**: Kong (2 instances, load balanced)
- **Application Servers**: FastAPI (10+ pods, auto-scaling)
- **Cassandra Cluster**: 3 nodes (RF=3)
- **Presto/Trino**: 1 coordinator, 3+ workers
- **Redis Cluster**: 3 nodes (master-replica)
- **Kafka Cluster**: 3 brokers
- **ML Serving**: 2+ pods for model inference
- **Monitoring**: Prometheus, Grafana, ELK stack

### Deployment Strategy
- **Blue-Green Deployment**: Zero-downtime releases
- **Canary Releases**: Gradual rollout to 10% → 50% → 100%
- **Health Checks**: Kubernetes liveness and readiness probes
- **Auto-Scaling**: HPA based on CPU (70%) and custom metrics (request rate)
- **Circuit Breakers**: Prevent cascade failures
- **Retry Logic**: Exponential backoff for transient failures

### Disaster Recovery
- **Cassandra**: Multi-datacenter replication
- **Iceberg**: S3 with cross-region replication
- **Kafka**: Multi-AZ deployment
- **Backup Strategy**: 
  - Cassandra snapshots: Daily full, hourly incremental
  - Iceberg: Immutable, versioned storage
  - Redis: RDB snapshots every 15 minutes
- **RTO**: 1 hour
- **RPO**: 15 minutes

---

## Implementation Phases

### Phase 1: Core Transaction Processing (Weeks 1-4)
- Transaction authorization API
- Basic fraud scoring (rule-based)
- Cassandra integration
- Real-time alerts

### Phase 2: Investigation Tools (Weeks 5-8)
- Fraud analyst dashboard
- Alert management
- Case notes and collaboration
- Iceberg integration for historical data

### Phase 3: Advanced Analytics (Weeks 9-12)
- ML-based fraud detection
- Anomaly detection
- Pattern recognition
- Federated queries (hot + cold data)

### Phase 4: Reporting & Compliance (Weeks 13-16)
- Compliance reports
- Trend analysis
- Rule performance tracking
- Audit trail

### Phase 5: Optimization & Scale (Weeks 17-20)
- Performance tuning
- Load testing
- Security hardening
- Production deployment

---

## Appendix

### Database Connection Details
- **Cassandra**: `host.containers.internal:9042`, keyspace: `financial`
- **Presto**: Check watsonx.data UI at `https://localhost:9443`
- **Redis**: `localhost:6379`
- **Kafka**: `localhost:9092`

### Key Design Decisions
1. **FastAPI over Flask/Django**: Better async support, automatic OpenAPI docs
2. **Cassandra for hot data**: Optimized for high-throughput writes and key-based reads
3. **Iceberg for cold data**: Cost-effective storage, efficient analytical queries
4. **Federated queries**: Single query combining hot and cold data
5. **Event-driven architecture**: Kafka for scalability and decoupling
6. **Redis caching**: Reduce database load, improve response times
7. **JWT tokens**: Stateless authentication, horizontal scalability

### Future Enhancements
- Real-time ML model updates
- Graph database for network analysis
- Advanced visualization dashboards
- Mobile app for analysts
- Integration with external threat intelligence feeds
- Automated fraud recovery workflows

---

**End of Design Document**