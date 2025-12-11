# Rates Risk Dashboard UI

Angular 19+ dashboard for real-time rates trading risk visualization.

## Features

- Real-time WebSocket updates from simulator backend
- Grouped risk grid with category subtotals
- Rolling time-series charts (PnL & DV01)
- Financial-grade formatting (accounting notation, monospace numbers)
- Automatic reconnection with exponential backoff
- Material Design with custom financial density theme

## Technology Stack

- **Framework:** Angular 19+ (Standalone Components, Signals)
- **UI Library:** Angular Material (MatTable, MatSelect, MatCard)
- **Charts:** ngx-echarts (Apache ECharts)
- **State Management:** RxJS + Angular Signals
- **Styling:** SCSS with financial density theme

## Prerequisites

### Docker (Recommended)
- **Docker:** >= 20.10.0
- **Docker Compose:** >= 2.0.0

### Local Development (Optional)
Install Node.js and npm:
- **Node.js:** >= 18.19.0 or >= 20.11.0 or >= 22.0.0
- **npm:** >= 9.0.0

Check your versions:
```bash
node --version
npm --version
```

Install Node.js from [https://nodejs.org/](https://nodejs.org/) if needed.

## Installation & Running

### Option 1: Docker (Recommended)

Run the entire stack:

```bash
# From project root
docker-compose up
```

This will start both the simulator and UI. Open `http://localhost:4200` in your browser.

To run only the UI (simulator must be running separately):

```bash
# From project root
docker-compose up ui

# Or build and run individually
cd ui
docker build -t trade-bot-ui .
docker run -p 4200:80 trade-bot-ui
```

### Option 2: Local Development

#### 1. Install Angular CLI

```bash
npm install -g @angular/cli@19
```

Verify installation:
```bash
ng version
```

#### 2. Install Project Dependencies

```bash
cd ui
npm install
```

This will install:
- Angular 19 core packages
- Angular Material
- ngx-echarts
- RxJS
- Other dependencies

#### 3. Development Server

Start the development server:

```bash
ng serve
```

Navigate to `http://localhost:4200/`. The application will automatically reload if you change any source files.

**Note:** Make sure the simulator backend is running on `http://localhost:8000` before starting the UI.

## Building for Production

Build the project:

```bash
ng build
```

The build artifacts will be stored in the `dist/` directory.

For production build with optimizations:

```bash
ng build --configuration production
```

## Project Structure

```
ui/
├── src/
│   ├── app/
│   │   ├── components/
│   │   │   ├── top-strip/           # Portfolio selector & headline metrics
│   │   │   ├── risk-grid/           # Grouped risk table
│   │   │   └── risk-charts/         # Time-series charts
│   │   ├── services/
│   │   │   └── portfolio.service.ts # WebSocket connection & state
│   │   ├── pipes/
│   │   │   ├── accounting.pipe.ts   # (123) format for negatives
│   │   │   └── pnl-color.pipe.ts    # PnL color classes
│   │   ├── models/
│   │   │   └── portfolio.model.ts   # TypeScript interfaces
│   │   └── app.component.ts         # Root component
│   ├── styles/
│   │   ├── _variables.scss          # Theme variables
│   │   ├── _financial.scss          # Financial density styles
│   │   └── styles.scss              # Global styles
│   └── index.html
├── Dockerfile                        # Docker configuration
├── nginx.conf                        # nginx configuration for production
├── .dockerignore                     # Docker ignore patterns
├── angular.json                      # Angular CLI configuration
├── package.json                      # Dependencies
├── tsconfig.json                     # TypeScript configuration
└── README.md                         # This file
```

## Configuration

### Backend URL

The default WebSocket URL is `ws://localhost:8000`. To change this, edit:

```typescript
// src/app/services/portfolio.service.ts
private readonly WS_URL = 'ws://localhost:8000';
```

### Portfolio IDs

Available portfolio IDs are configured in the portfolio selector. Default options:
- DESK-001
- DESK-002
- DESK-003

## Component Overview

### Top Strip Component
Fixed header with:
- Portfolio selector dropdown
- Total PnL (green/red)
- Total DV01
- Market basis point change

### Risk Grid Component
Material table with:
- Grouped rows by category (Screen, Allocs, Fwd Fly, etc.)
- Category subtotals
- Sortable columns
- Accounting number format
- Color-coded PnL

### Risk Charts Component
Real-time charts:
- **PnL Velocity:** Rolling 5-minute line chart
- **Net Risk Profile:** DV01 over time

## Formatting Rules

### Number Formatting
- **Monospace Font:** Roboto Mono for all numbers
- **Negatives:** Use parentheses `(123)` not `-123`
- **Positives:** Green `#2e7d32`
- **Negatives:** Red `#c62828`
- **Zeros:** Display as `-` or dimmed

### Precision
- **NPV/PnL:** 0 decimals (e.g., `358,160`)
- **DV01:** 0 decimals
- **Market Bps:** 2 decimals (e.g., `1.42`)

## Testing

Run unit tests:

```bash
ng test
```

Run end-to-end tests:

```bash
ng e2e
```

## Running with Simulator

### Option 1: Docker Compose (Easiest)
```bash
# From project root
docker-compose up
```

Open `http://localhost:4200` in your browser.

### Option 2: Local Development

#### Terminal 1 - Start Simulator
```bash
cd simulator
.venv/bin/python -m uvicorn src.main:app --reload
```

#### Terminal 2 - Start UI
```bash
cd ui
ng serve
```

#### Terminal 3 - Test WebSocket (Optional)
```bash
python test_websocket.py DESK-001
```

## Troubleshooting

### Port 4200 already in use
```bash
ng serve --port 4201
```

### WebSocket connection fails
- Verify simulator is running on port 8000
- Check browser console for CORS errors
- Ensure WebSocket URL is correct in portfolio.service.ts

### Angular CLI not found
```bash
npm install -g @angular/cli@19
```

### Module not found errors
```bash
cd ui
rm -rf node_modules package-lock.json
npm install
```

## Further Help

- [Angular Documentation](https://angular.dev)
- [Angular Material](https://material.angular.io)
- [Apache ECharts](https://echarts.apache.org/)
- [RxJS Documentation](https://rxjs.dev)
