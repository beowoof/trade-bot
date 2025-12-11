# UI Specification: Rates Risk Dashboard

## 1\. Technology Stack & Dependencies

  * **Framework:** Angular 19+ (Standalones, Signals).
  * **UI Library:** Angular Material (specifically `MatTable`, `MatSelect`, `MatCard`).
  * **Charting:** `Apache ECharts` (via `ngx-echarts`) or `Highcharts`. *Note: Material's native capabilities are insufficient for financial time-series.*
  * **State Management:** RxJS (for the WebSocket stream) & Angular Signals (for reactive UI updates).
  * **Styling:** SCSS with a strict "Financial Density" theme (compact rows, monospace numbers).

## 2\. Architecture & Data Services

### A. The Portfolio Service (`portfolio.service.ts`)

This service acts as the bridge between the chaotic WebSocket stream and the UI components.

  * **Input:** Accepts a `portfolio_id` (e.g., "DESK-001").
  * **Connection:** Establishes `WebSocketSubject` to `ws://localhost:8000/ws/portfolio/{id}`.
  * **Resiliency:** Implements automatic reconnection logic (exponential backoff) if the simulator disconnects.
  * **Data Transformation:**
      * **Accumulation:** The backend sends snapshots (no history). The service must maintain a `runningHistory` array (last 60 ticks) for the charts.
      * **Delta Calculation:** Compare `current_tick` vs `previous_tick` to determine flash colors (e.g., did PnL go up or down since the last second?).

## 3\. Component Breakdown

### Component 1: The "Top Strip" (Selector & Headlines)

*Position: Fixed Header*

A control bar containing the Portfolio Selector and the "Headline" risk numbers. These must be separated from the granular table.

  * **Selector:** `MatSelect` dropdown ("DESK-001", "DESK-002"). Changing this destroys the current WS connection and starts a new one.
  * **Ticker Cards:** Three high-visibility cards displaying the root-level metrics from the JSON:
    1.  **Total PnL:** Large font. Green if positive, Red if negative.
    2.  **Total DV01:** The aggregate risk appetite.
    3.  **Market Move:** The `market_bps_change` (e.g., "+1.4 bps").

### Component 2: The Grouped Risk Grid (`risk-grid.component`)

*Position: Main Content Area (Left/Center)*

Do not display a flat list. Use `MatTable` with **Group Headers**.

  * **Grouping Logic:** The table should programmatically group rows by the `category` field ("Screen", "Allocs", etc.).
  * **Columns:**
      * *ID* (e.g., "SCR-001")
      * *NPV* (USD)
      * *DV01* (Risk)
      * *CR01* (Credit Risk)
      * *Day PnL* (Performance)
  * **Visual Logic:**
      * **Group Footers:** Calculate and display the **Subtotal** for each category (e.g., "Total Screen Risk"). *This is critical—traders manage the bucket, not the line item.*
      * **Sorting:** Allow sorting by DV01 (highest risk on top).

### Component 3: The "Spark" Charts (`risk-charts.component`)

*Position: Main Content Area (Right Panel or Bottom Strip)*

Since the JSON "ticks" every 2 seconds, static bar charts are useless. We need **Rolling Time Series**.

  * **Chart 1: PnL Velocity:** A line chart showing `total_pnl` over the last 5 minutes.
  * **Chart 2: Net Risk Profile:** A stepped line chart showing `total_dv01`.
  * **Implementation:** These charts subscribe to the `portfolio.service` history buffer. As new ticks arrive, the chart shifts left (drops the oldest point, adds the new one).

## 4\. Specific Formatting Rules (The "Trader Eye")

To achieve the correct "humanistic but technical" aesthetic, strict formatting rules must be applied in the SCSS/Pipes.

1.  **Monospace Numerals:** Use a font like `Roboto Mono` or `Consolas` for all metrics. Proportional fonts cause numbers to "wiggle" as they update, which is cognitively exhausting.
2.  **Accounting Format:**
      * Never use `-100`. Use `(100)`.
      * Positives are Green (`#2e7d32`).
      * Negatives are Red (`#c62828`).
      * Zeros should appear as a dash `-` or be dimmed opacity.
3.  **Precision:**
      * **NPV/PnL:** 0 decimal places (e.g., `(358,160)`). Cents are noise at this scale.
      * **DV01:** 0 decimal places.
      * **Market Bps:** 2 decimal places (e.g., `1.42`).

## 5\. Refined UI Layout Mockup

Here is how the hierarchy should look to the user:

```text
[ DESK-001 v ]  [ Market: +1.42 bps ]  [ NET P&L: $(397) ]  [ NET DV01: 89,000 ]
-------------------------------------------------------------------------------
| GROUP: SCREEN           |  NPV ($)  |  DV01 ($) | Day PnL ($) |
|   SCR-001               | (358,160) |    50,000 |       (169) |
|   SCR-002               |    45,000 |    10,000 |          50 |
| > Screen Subtotal       | (313,160) |    60,000 |       (119) |
-----------------------------------------------------------------
| GROUP: ALLOCS           |  NPV ($)  |  DV01 ($) | Day PnL ($) |
|   ALC-001               | (192,303) |    10,000 |        (19) |
...
```

