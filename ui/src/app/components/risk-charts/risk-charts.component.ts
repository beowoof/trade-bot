import { Component, OnInit, OnDestroy, effect } from '@angular/core';
import { CommonModule } from '@angular/common';
import { NgxEchartsModule } from 'ngx-echarts';
import { EChartsOption } from 'echarts';
import { Subscription } from 'rxjs';

import { PortfolioService } from '../../services/portfolio.service';
import { HistoricalDataPoint } from '../../models/portfolio.model';

@Component({
  selector: 'app-risk-charts',
  standalone: true,
  imports: [CommonModule, NgxEchartsModule],
  templateUrl: './risk-charts.component.html',
  styleUrls: ['./risk-charts.component.scss']
})
export class RiskChartsComponent implements OnInit, OnDestroy {
  private historySubscription?: Subscription;

  pnlChartOption: EChartsOption = {};
  dv01ChartOption: EChartsOption = {};

  constructor(private portfolioService: PortfolioService) {
    // React to portfolio changes
    effect(() => {
      const portfolio = this.portfolioService.currentPortfolio();
      if (portfolio) {
        // Charts will update via history subscription
      }
    });
  }

  ngOnInit(): void {
    this.initializeCharts();

    // Subscribe to history updates
    this.historySubscription = this.portfolioService.history$.subscribe(
      (history) => this.updateCharts(history)
    );
  }

  ngOnDestroy(): void {
    this.historySubscription?.unsubscribe();
  }

  private initializeCharts(): void {
    // PnL Velocity Chart
    this.pnlChartOption = {
      backgroundColor: 'transparent',
      grid: {
        left: '60px',
        right: '20px',
        top: '30px',
        bottom: '40px'
      },
      xAxis: {
        type: 'time',
        axisLine: { lineStyle: { color: '#444' } },
        axisLabel: {
          color: '#999',
          fontSize: 11,
          fontFamily: 'Roboto Mono'
        },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: 'P&L ($)',
        nameTextStyle: {
          color: '#999',
          fontSize: 11,
          fontFamily: 'Roboto Mono'
        },
        axisLine: { lineStyle: { color: '#444' } },
        axisLabel: {
          color: '#999',
          fontSize: 11,
          fontFamily: 'Roboto Mono',
          formatter: (value: number) => {
            const absValue = Math.abs(value);
            if (absValue >= 1000) {
              return (value >= 0 ? '' : '(') + (absValue / 1000).toFixed(1) + 'k' + (value >= 0 ? '' : ')');
            }
            return value >= 0 ? value.toString() : `(${absValue})`;
          }
        },
        splitLine: { lineStyle: { color: '#333' } }
      },
      series: [{
        type: 'line',
        data: [],
        smooth: true,
        lineStyle: {
          width: 2,
          color: '#4caf50'
        },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: 'rgba(76, 175, 80, 0.3)' },
              { offset: 1, color: 'rgba(76, 175, 80, 0)' }
            ]
          }
        },
        symbol: 'none'
      }],
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'rgba(30, 30, 30, 0.95)',
        borderColor: '#444',
        textStyle: {
          color: '#ddd',
          fontFamily: 'Roboto Mono',
          fontSize: 12
        },
        formatter: (params: any) => {
          const point = params[0];
          const value = point.value[1];
          const formattedValue = value >= 0
            ? value.toLocaleString('en-US', { maximumFractionDigits: 0 })
            : `(${Math.abs(value).toLocaleString('en-US', { maximumFractionDigits: 0 })})`;
          return `
            <div style="padding: 4px 8px;">
              <div style="color: #999; font-size: 10px;">${new Date(point.value[0]).toLocaleTimeString()}</div>
              <div style="margin-top: 4px;">P&L: <span style="color: ${value >= 0 ? '#2e7d32' : '#c62828'};">$${formattedValue}</span></div>
            </div>
          `;
        }
      }
    };

    // DV01 Risk Profile Chart
    this.dv01ChartOption = {
      backgroundColor: 'transparent',
      grid: {
        left: '60px',
        right: '20px',
        top: '30px',
        bottom: '40px'
      },
      xAxis: {
        type: 'time',
        axisLine: { lineStyle: { color: '#444' } },
        axisLabel: {
          color: '#999',
          fontSize: 11,
          fontFamily: 'Roboto Mono'
        },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: 'DV01 ($)',
        nameTextStyle: {
          color: '#999',
          fontSize: 11,
          fontFamily: 'Roboto Mono'
        },
        axisLine: { lineStyle: { color: '#444' } },
        axisLabel: {
          color: '#999',
          fontSize: 11,
          fontFamily: 'Roboto Mono',
          formatter: (value: number) => {
            return (value / 1000).toFixed(0) + 'k';
          }
        },
        splitLine: { lineStyle: { color: '#333' } }
      },
      series: [{
        type: 'line',
        data: [],
        step: 'end',
        lineStyle: {
          width: 2,
          color: '#2196f3'
        },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: 'rgba(33, 150, 243, 0.3)' },
              { offset: 1, color: 'rgba(33, 150, 243, 0)' }
            ]
          }
        },
        symbol: 'none'
      }],
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'rgba(30, 30, 30, 0.95)',
        borderColor: '#444',
        textStyle: {
          color: '#ddd',
          fontFamily: 'Roboto Mono',
          fontSize: 12
        },
        formatter: (params: any) => {
          const point = params[0];
          const value = point.value[1];
          return `
            <div style="padding: 4px 8px;">
              <div style="color: #999; font-size: 10px;">${new Date(point.value[0]).toLocaleTimeString()}</div>
              <div style="margin-top: 4px;">DV01: <span style="color: #2196f3;">$${value.toLocaleString('en-US', { maximumFractionDigits: 0 })}</span></div>
            </div>
          `;
        }
      }
    };
  }

  private updateCharts(history: HistoricalDataPoint[]): void {
    // Update PnL chart
    const pnlData = history.map(point => [point.timestamp.getTime(), point.total_pnl]);
    this.pnlChartOption = {
      ...this.pnlChartOption,
      series: [{
        ...(this.pnlChartOption.series as any[])[0],
        data: pnlData
      }]
    };

    // Update DV01 chart
    const dv01Data = history.map(point => [point.timestamp.getTime(), point.total_dv01]);
    this.dv01ChartOption = {
      ...this.dv01ChartOption,
      series: [{
        ...(this.dv01ChartOption.series as any[])[0],
        data: dv01Data
      }]
    };
  }
}
