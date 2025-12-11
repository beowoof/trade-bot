import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';

import { TopStripComponent } from './components/top-strip/top-strip.component';
import { RiskGridComponent } from './components/risk-grid/risk-grid.component';
import { RiskChartsComponent } from './components/risk-charts/risk-charts.component';
import { AdvisorPanelComponent } from './components/advisor-panel/advisor-panel.component';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [
    CommonModule,
    TopStripComponent,
    RiskGridComponent,
    RiskChartsComponent,
    AdvisorPanelComponent
  ],
  templateUrl: './app.component.html',
  styleUrls: ['./app.component.scss']
})
export class AppComponent {
  title = 'Rates Risk Dashboard';
}
