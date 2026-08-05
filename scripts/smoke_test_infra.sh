#!/usr/bin/env bash
# =============================================================================
# Chronoscope Infrastructure Smoke Test
# Pings health endpoints for all required infra services.
# Exits 0 only if ALL succeed.
# =============================================================================
set -euo pipefail

PASS=0
FAIL=0

check() {
    local name="$1"
    local cmd="$2"
    printf "  %-25s " "$name..."
    if eval "$cmd" &>/dev/null; then
        echo "✓ OK"
        PASS=$((PASS + 1))
    else
        echo "✗ FAILED"
        FAIL=$((FAIL + 1))
    fi
}

echo ""
echo "╔═══════════════════════════════════════╗"
echo "║   Chronoscope Infrastructure Smoke    ║"
echo "╚═══════════════════════════════════════╝"
echo ""

# Load environment
if [ -f .env ]; then
    export $(grep -v '^#' .env | xargs)
fi

POSTGRES_PORT="${POSTGRES_PORT:-5432}"
MINIO_PORT="9000"
NEO4J_HTTP_PORT="${NEO4J_HTTP_PORT:-7474}"
QDRANT_PORT="${QDRANT_PORT:-6333}"
REDIS_PORT="${REDIS_PORT:-6379}"

echo "--- Infrastructure Services ---"
check "PostgreSQL" "pg_isready -h localhost -p $POSTGRES_PORT -U ${POSTGRES_USER:-chronoscope} 2>/dev/null || \
    docker exec chronoscope-postgres pg_isready -U ${POSTGRES_USER:-chronoscope}"
check "MinIO" "curl -sf http://localhost:$MINIO_PORT/minio/health/live"
check "Neo4j" "curl -sf http://localhost:$NEO4J_HTTP_PORT | grep -q neo4j"
check "Qdrant" "curl -sf http://localhost:$QDRANT_PORT/readyz | grep -q ok"
check "Redis" "redis-cli -h localhost -p $REDIS_PORT -a ${REDIS_PASSWORD:-changeme_redis_password} ping 2>/dev/null | grep -q PONG || \
    docker exec chronoscope-redis redis-cli -a ${REDIS_PASSWORD:-changeme_redis_password} ping | grep -q PONG"

echo ""
echo "--- Application Services ---"
check "API Gateway" "curl -sf http://localhost:8000/health | grep -q ok"
check "Ingestion" "curl -sf http://localhost:8001/health | grep -q ok"
check "Agent Orchestrator" "curl -sf http://localhost:8002/health | grep -q ok"
check "Model Server" "curl -sf http://localhost:8003/health | grep -q ok"
check "Graph Service" "curl -sf http://localhost:8004/health | grep -q ok"
check "Vector Service" "curl -sf http://localhost:8005/health | grep -q ok"
check "Frontend" "curl -sf http://localhost:3000 | grep -q html"

echo ""
echo "--- Observability ---"
check "Prometheus" "curl -sf http://localhost:9090/-/healthy | grep -q ok"
check "Grafana" "curl -sf http://localhost:3001/api/health | grep -q ok"

echo ""
echo "─────────────────────────────────────────"
echo "  Results: $PASS passed, $FAIL failed"
echo "─────────────────────────────────────────"
echo ""

if [ "$FAIL" -gt 0 ]; then
    echo "✗ Smoke test FAILED — $FAIL service(s) unreachable."
    echo "  Run 'make logs' to diagnose."
    exit 1
else
    echo "✓ All services healthy."
    exit 0
fi
