#!/usr/bin/env python3
"""
Test WebSocket client for the Rates Risk Simulator

This script connects to the simulator's WebSocket endpoint and prints
real-time portfolio updates to the console.

Usage:
    python test_websocket.py [portfolio_id]

Example:
    python test_websocket.py DESK-001
"""

import asyncio
import websockets
import json
import sys
from datetime import datetime


async def connect_to_simulator(portfolio_id: str = "DESK-001", host: str = "localhost", port: int = 8000):
    """Connect to the simulator WebSocket and print updates"""
    uri = f"ws://{host}:{port}/ws/portfolio/{portfolio_id}"

    print(f"Connecting to {uri}...")
    print("=" * 80)

    try:
        async with websockets.connect(uri) as websocket:
            print(f"✓ Connected to simulator for portfolio: {portfolio_id}")
            print("=" * 80)
            print("\nListening for updates (Ctrl+C to stop)...\n")

            update_count = 0

            while True:
                try:
                    # Receive message from server
                    message = await websocket.recv()
                    update_count += 1

                    # Parse JSON
                    data = json.loads(message)
                    print(data)

                    # Print formatted update
                    print(f"\n{'=' * 80}")
                    print(f"Update #{update_count} - {data['timestamp']}")
                    print(f"{'=' * 80}")
                    print(f"Portfolio ID: {data['portfolio_id']}")
                    print(f"Market Change: {data['market_bps_change']:.2f} bps")
                    print(f"\nTotal PnL: ${data['total_pnl']:,.2f}")
                    print(f"Total DV01: ${data['total_dv01']:,.0f}")

                    print(f"\n{'Group Details':-^80}")
                    print(f"{'Group ID':<12} {'Category':<15} {'NPV':>15} {'Day PnL':>15} {'DV01':>15}")
                    print("-" * 80)

                    for group in data['groups']:
                        metrics = group['metrics']
                        print(
                            f"{group['group_id']:<12} "
                            f"{group['category']:<15} "
                            f"${metrics['npv']:>14,.2f} "
                            f"${metrics['day_pnl']:>14,.2f} "
                            f"${metrics['dv01']:>14,.0f}"
                        )

                    print()

                except websockets.exceptions.ConnectionClosed:
                    print("\n✗ Connection closed by server")
                    break
                except json.JSONDecodeError as e:
                    print(f"\n✗ Error parsing JSON: {e}")
                    print(f"Raw message: {message}")
                except KeyboardInterrupt:
                    print("\n\n✓ Disconnecting...")
                    break

    except websockets.exceptions.WebSocketException as e:
        print(f"\n✗ WebSocket error: {e}")
        print("\nMake sure the simulator is running:")
        print(f"  cd simulator && .venv/bin/python -m uvicorn src.main:app --reload")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        sys.exit(1)


def main():
    """Main entry point"""
    # Get portfolio ID from command line args or use default
    portfolio_id = sys.argv[1] if len(sys.argv) > 1 else "DESK-001"

    # Run the async connection
    try:
        asyncio.run(connect_to_simulator(portfolio_id))
    except KeyboardInterrupt:
        print("\n\n✓ Test client stopped")
        sys.exit(0)


if __name__ == "__main__":
    main()
