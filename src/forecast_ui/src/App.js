import React, { useState, useEffect, lazy, Suspense } from 'react';
import { Line, Bar } from 'react-chartjs-2';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  Filler,
  Title,
  Tooltip,
  Legend,
} from 'chart.js';
import Papa from 'papaparse';
import ScenarioPanel from './components/ScenarioPanel';
import './App.css';

// Lazy load chatbot components
const ChatBotLauncher = lazy(() => import('./components/ChatBotLauncher'));
const ChatBotWindow = lazy(() => import('./components/ChatBotWindow'));

// StatsDashboard: summarizes forecast stats (total, average, min, max)
const StatsDashboard = ({ forecastData }) => {
  if (!forecastData) return null;
  const totalRevenue = forecastData.values.reduce((sum, val) => sum + val, 0);
  const avgDailyRevenue = totalRevenue / forecastData.values.length;
  const maxRevenue = Math.max(...forecastData.values);
  const minRevenue = Math.min(...forecastData.values);
  return (
    <div className="stats-dashboard">
      <div className="stat-card">
        <h3>Total Forecast Revenue</h3>
        <p className="stat-value">${totalRevenue.toLocaleString()}</p>
      </div>
      <div className="stat-card">
        <h3>Average Daily Revenue</h3>
        <p className="stat-value">${Math.round(avgDailyRevenue).toLocaleString()}</p>
      </div>
      <div className="stat-card">
        <h3>Max Revenue</h3>
        <p className="stat-value">${maxRevenue.toLocaleString()}</p>
      </div>
      <div className="stat-card">
        <h3>Min Revenue</h3>
        <p className="stat-value">${minRevenue.toLocaleString()}</p>
      </div>
    </div>
  );
};

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  Filler,
  Title,
  Tooltip,
  Legend
);

// ForecastChart: shows baseline and scenario forecasts with confidence intervals
const ForecastChart = ({ baseline, scenario, scenarioLoading }) => {
  if (!baseline || !baseline.labels || !baseline.values || baseline.labels.length === 0) {
    return (
      <div className="bg-white p-6 rounded-lg shadow-md">
        <h2 className="text-xl font-bold mb-4">Revenue Forecast</h2>
        <p className="text-gray-500">No data available for chart</p>
      </div>
    );
  }

  // Highlight the peak point in the baseline
  const maxIndex = baseline.values.indexOf(Math.max(...baseline.values));
  const pointBackgroundColors = baseline.values.map((_, i) =>
    i === maxIndex ? 'rgba(255, 99, 132, 1)' : 'rgba(75,192,192,1)'
  );

  const datasets = [
    {
      label: 'Baseline Forecast',
      data: baseline.values,
      borderColor: 'rgba(54, 162, 235, 1)',
      backgroundColor: 'rgba(54, 162, 235, 0.1)',
      fill: 'origin',
      tension: 0.4,
      pointBackgroundColor: pointBackgroundColors,
      pointRadius: 4,
    },
  ];

  // Add scenario forecast if present
  if (scenario && scenario.values && scenario.values.length === baseline.labels.length) {
    datasets.push({
      label: scenarioLoading ? 'Scenario (Loading...)' : 'Scenario Forecast',
      data: scenario.values,
      borderColor: 'rgba(255, 99, 132, 1)',
      backgroundColor: 'rgba(255, 99, 132, 0.1)',
      fill: false,
      tension: 0.4,
      pointBackgroundColor: 'rgba(255, 99, 132, 1)',
      pointRadius: 4,
      borderDash: [5, 5],
    });
  }

  // Add confidence intervals for baseline
  if (baseline.confidence_upper && baseline.confidence_lower) {
    datasets.push({
      label: 'Baseline Confidence Upper',
      data: baseline.confidence_upper,
      borderColor: 'rgba(54, 162, 235, 0.3)',
      backgroundColor: 'rgba(54, 162, 235, 0.05)',
      fill: false,
      tension: 0.4,
      pointRadius: 0,
      borderDash: [5, 5],
    });
    datasets.push({
      label: 'Baseline Confidence Lower',
      data: baseline.confidence_lower,
      borderColor: 'rgba(54, 162, 235, 0.3)',
      backgroundColor: 'rgba(54, 162, 235, 0.05)',
      fill: false,
      tension: 0.4,
      pointRadius: 0,
      borderDash: [5, 5],
    });
  }

  // Add confidence intervals for scenario
  if (scenario && scenario.confidence_upper && scenario.confidence_lower) {
    datasets.push({
      label: 'Scenario Confidence Upper',
      data: scenario.confidence_upper,
      borderColor: 'rgba(255, 99, 132, 0.3)',
      backgroundColor: 'rgba(255, 99, 132, 0.05)',
      fill: false,
      tension: 0.4,
      pointRadius: 0,
      borderDash: [2, 2],
    });
    datasets.push({
      label: 'Scenario Confidence Lower',
      data: scenario.confidence_lower,
      borderColor: 'rgba(255, 99, 132, 0.3)',
      backgroundColor: 'rgba(255, 99, 132, 0.05)',
      fill: false,
      tension: 0.4,
      pointRadius: 0,
      borderDash: [2, 2],
    });
  }

  const forecastChartData = {
    labels: baseline.labels,
    datasets,
  };

  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    animation: {
      duration: 1200,
      easing: 'easeOutQuart',
    },
    plugins: {
      legend: {
        position: 'top',
        labels: {
          font: {
            size: 12,
          },
        },
      },
      title: {
        display: true,
        text: 'Revenue Forecast Chart',
        font: {
          size: 16,
          weight: 'bold',
        },
      },
    },
    scales: {
      y: {
        beginAtZero: false,
        ticks: {
          callback: (value) => `$${value.toLocaleString()}`,
        },
        title: {
          display: true,
          text: 'Revenue ($)',
        },
      },
      x: {
        title: {
          display: true,
          text: 'Date',
        },
      },
    },
  };

  return (
    <div className="bg-white p-6 rounded-lg shadow-md">
      <h2 className="text-xl font-bold mb-4">Revenue Forecast</h2>
      <div style={{ height: '400px', marginBottom: '20px' }}>
        <Line data={forecastChartData} options={chartOptions} />
      </div>
      {/* Optionally, add a legend or scenario info here */}
    </div>
  );
};

// --- ScenarioForecastDashboard and other dashboard components go here ---
// (Keep your ScenarioForecastDashboard, ForecastVsActualChart, etc. as you had them.)
// If you want the full file with all dashboards, let me know and I will include those as well.

export default App;