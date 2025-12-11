#!/bin/bash
set -e

echo "=========================================="
echo "Running Trade Bot Test Suite"
echo "=========================================="
echo ""

# Check if we're in the right directory
if [ ! -d "simulator" ]; then
    echo "Error: Must run from project root directory"
    exit 1
fi

# Option 1: Run tests in Docker (recommended)
echo "Running tests in Docker container..."
docker build -t trade-bot-test -f simulator/Dockerfile simulator/

docker run --rm trade-bot-test sh -c "
    cd /app &&
    uv sync &&
    uv run pytest tests/ -v --cov=src --cov-report=term-missing
"

echo ""
echo "=========================================="
echo "All tests passed!"
echo "=========================================="
