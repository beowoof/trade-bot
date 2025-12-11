#!/usr/bin/env python3
"""
Test script for Redis streaming pipeline

This script validates:
1. Redis connection
2. Ticker publishing to Redis channels
3. Consumer subscribing and receiving messages
"""
import asyncio
import json
import sys
import time
import redis
import websockets
from datetime import datetime


class Color:
    """ANSI color codes"""
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    RESET = '\033[0m'
    BOLD = '\033[1m'


def print_test(name: str, status: str, message: str = ""):
    """Print formatted test result"""
    if status == "PASS":
        icon = "✓"
        color = Color.GREEN
    elif status == "FAIL":
        icon = "✗"
        color = Color.RED
    else:
        icon = "•"
        color = Color.YELLOW

    print(f"{color}{icon} {name}{Color.RESET}", end="")
    if message:
        print(f" - {message}")
    else:
        print()


async def test_redis_connection():
    """Test 1: Redis connection"""
    try:
        client = redis.Redis(host='localhost', port=6379, decode_responses=True)
        client.ping()
        print_test("Redis Connection", "PASS", "Redis is reachable")
        return True
    except Exception as e:
        print_test("Redis Connection", "FAIL", str(e))
        return False


async def test_redis_publish_subscribe():
    """Test 2: Redis pub/sub"""
    try:
        # Publisher
        pub_client = redis.Redis(host='localhost', port=6379, decode_responses=True)

        # Subscriber
        sub_client = redis.Redis(host='localhost', port=6379, decode_responses=True)
        pubsub = sub_client.pubsub()
        pubsub.subscribe('test.channel')

        # Wait for subscription
        for message in pubsub.listen():
            if message['type'] == 'subscribe':
                break

        # Publish test message
        test_data = {"test": "data", "timestamp": str(datetime.now())}
        pub_client.publish('test.channel', json.dumps(test_data))

        # Receive message (with timeout)
        received = False
        timeout = time.time() + 5  # 5 second timeout

        for message in pubsub.listen():
            if message['type'] == 'message':
                data = json.loads(message['data'])
                if data.get('test') == 'data':
                    received = True
                    break
            if time.time() > timeout:
                break

        pubsub.close()

        if received:
            print_test("Redis Pub/Sub", "PASS", "Message published and received")
            return True
        else:
            print_test("Redis Pub/Sub", "FAIL", "Message not received within timeout")
            return False

    except Exception as e:
        print_test("Redis Pub/Sub", "FAIL", str(e))
        return False


async def test_ticker_publishing():
    """Test 3: Ticker service publishing"""
    try:
        client = redis.Redis(host='localhost', port=6379, decode_responses=True)
        pubsub = client.pubsub()
        pubsub.subscribe('portfolio.DESK-001')

        # Wait for subscription
        for message in pubsub.listen():
            if message['type'] == 'subscribe':
                break

        print_test("Ticker Publishing", "INFO", "Waiting for ticker message (10s timeout)...")

        # Listen for portfolio update (with timeout)
        timeout = time.time() + 10
        received = False

        for message in pubsub.listen():
            if message['type'] == 'message':
                try:
                    data = json.loads(message['data'])
                    if 'portfolio_id' in data and 'groups' in data:
                        print_test(
                            "Ticker Publishing",
                            "PASS",
                            f"Received update: PnL=${data.get('total_pnl', 0):,.0f}"
                        )
                        received = True
                        break
                except json.JSONDecodeError:
                    pass

            if time.time() > timeout:
                break

        pubsub.close()

        if not received:
            print_test("Ticker Publishing", "FAIL", "No ticker message received")
            return False

        return True

    except Exception as e:
        print_test("Ticker Publishing", "FAIL", str(e))
        return False


async def test_consumer_websocket():
    """Test 4: Consumer WebSocket endpoint"""
    try:
        uri = "ws://localhost:8000/ws/portfolio/DESK-001"
        print_test("Consumer WebSocket", "INFO", f"Connecting to {uri}...")

        async with websockets.connect(uri, open_timeout=5) as websocket:
            print_test("Consumer WebSocket", "PASS", "Connection established")

            # Wait for first message (with timeout)
            try:
                message = await asyncio.wait_for(websocket.recv(), timeout=10.0)
                data = json.loads(message)

                if 'portfolio_id' in data and 'groups' in data:
                    print_test(
                        "Consumer Data Flow",
                        "PASS",
                        f"Received: {data['portfolio_id']} PnL=${data.get('total_pnl', 0):,.0f}"
                    )
                    return True
                else:
                    print_test("Consumer Data Flow", "FAIL", "Invalid data format")
                    return False

            except asyncio.TimeoutError:
                print_test("Consumer Data Flow", "FAIL", "No data received within 10s")
                return False

    except websockets.exceptions.WebSocketException as e:
        print_test("Consumer WebSocket", "FAIL", f"WebSocket error: {e}")
        return False
    except Exception as e:
        print_test("Consumer WebSocket", "FAIL", str(e))
        return False


async def test_consumer_health():
    """Test 5: Consumer health endpoint"""
    try:
        import aiohttp

        async with aiohttp.ClientSession() as session:
            async with session.get('http://localhost:8000/health') as response:
                if response.status == 200:
                    data = await response.json()
                    print_test(
                        "Consumer Health",
                        "PASS",
                        f"Status: {data.get('status')}, Channels: {data.get('active_channels')}"
                    )
                    return True
                else:
                    print_test("Consumer Health", "FAIL", f"HTTP {response.status}")
                    return False

    except Exception as e:
        print_test("Consumer Health", "FAIL", str(e))
        return False


async def main():
    """Run all tests"""
    print(f"\n{Color.BOLD}{'='*60}{Color.RESET}")
    print(f"{Color.BOLD}Trade Bot Redis Pipeline Tests{Color.RESET}")
    print(f"{Color.BOLD}{'='*60}{Color.RESET}\n")

    results = []

    # Test 1: Redis connection
    print(f"{Color.BLUE}Test 1: Redis Connection{Color.RESET}")
    results.append(await test_redis_connection())
    print()

    if not results[0]:
        print(f"{Color.RED}Redis is not available. Please start Redis first.{Color.RESET}")
        print("Run: docker-compose up redis")
        sys.exit(1)

    # Test 2: Redis pub/sub
    print(f"{Color.BLUE}Test 2: Redis Pub/Sub Mechanism{Color.RESET}")
    results.append(await test_redis_publish_subscribe())
    print()

    # Test 3: Ticker publishing
    print(f"{Color.BLUE}Test 3: Ticker Service Publishing{Color.RESET}")
    print(f"{Color.YELLOW}Note: This test requires the ticker service to be running{Color.RESET}")
    results.append(await test_ticker_publishing())
    print()

    # Test 4: Consumer WebSocket
    print(f"{Color.BLUE}Test 4: Consumer WebSocket Endpoint{Color.RESET}")
    print(f"{Color.YELLOW}Note: This test requires the consumer service to be running{Color.RESET}")
    results.append(await test_consumer_websocket())
    print()

    # Test 5: Consumer health
    print(f"{Color.BLUE}Test 5: Consumer Health Endpoint{Color.RESET}")
    results.append(await test_consumer_health())
    print()

    # Summary
    print(f"{Color.BOLD}{'='*60}{Color.RESET}")
    passed = sum(results)
    total = len(results)

    if passed == total:
        print(f"{Color.GREEN}{Color.BOLD}All tests passed! ({passed}/{total}){Color.RESET}")
        print(f"\n{Color.GREEN}✓ Redis streaming pipeline is working correctly{Color.RESET}")
    else:
        print(f"{Color.YELLOW}Tests passed: {passed}/{total}{Color.RESET}")

        if not results[2]:  # Ticker test
            print(f"\n{Color.YELLOW}Tip: Start ticker with: docker-compose up ticker{Color.RESET}")

        if not results[3] or not results[4]:  # Consumer tests
            print(f"\n{Color.YELLOW}Tip: Start consumer with: docker-compose up consumer{Color.RESET}")

    print(f"{Color.BOLD}{'='*60}{Color.RESET}\n")

    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    asyncio.run(main())
