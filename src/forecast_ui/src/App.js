import React, { useState, useEffect } from 'react';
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

import './App.css';
import ScenarioPanel from './components/ScenarioPanel';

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

const ForecastChart = ({ data, highDemandData, monthlyPeakData }) => {
  if (!data || !data.labels || !data.values || data.labels.length === 0) {
    return (
      <div className="chart-container">
        <h2>Revenue Forecast</h2>
        <p>No data available for chart</p>
      </div>
    );
  }

  const maxIndex = data.values.indexOf(Math.max(...data.values));
  const minIndex = data.values.indexOf(Math.min(...data.values));
  const pointBackgroundColors = data.values.map((_, i) =>
    i === maxIndex ? 'rgba(255, 99, 132, 1)' :
    i === minIndex ? 'rgba(255, 205, 86, 1)' :
    'rgba(75,192,192,1)'
  );
  const pointRadius = data.values.map((_, i) =>
    i === maxIndex || i === minIndex ? 7 : 4
  );

  const forecastChartData = {
    labels: data.labels,
    datasets: [
      {
        label: 'Forecasted Revenue',
        data: data.values,
        borderColor: 'rgba(54, 162, 235, 1)',
        backgroundColor: 'rgba(54, 162, 235, 0.1)',
        fill: 'origin',
        tension: 0.4,
        pointBackgroundColor: pointBackgroundColors,
        pointRadius: pointRadius,
      },
      ...(data.confidence_upper && data.confidence_lower
        ? [
            {
              label: 'Confidence Upper',
              data: data.confidence_upper,
              borderColor: 'rgba(255, 99, 132, 0.5)',
              backgroundColor: 'rgba(255, 99, 132, 0.1)',
              fill: false,
              tension: 0.4,
              pointRadius: 0,
              borderDash: [5, 5],
            },
            {
              label: 'Confidence Lower', 
              data: data.confidence_lower,
              borderColor: 'rgba(255, 99, 132, 0.5)',
              backgroundColor: 'rgba(255, 99, 132, 0.1)',
              fill: false,
              tension: 0.4,
              pointRadius: 0,
              borderDash: [5, 5],
            },
          ]
        : []),
    ],
  };

  const highDemandChartData = highDemandData && {
    labels: highDemandData.products ? highDemandData.products.map(p => p.product) : [],
    datasets: [
      {
        label: 'High Demand Products',
        data: highDemandData.products ? highDemandData.products.map(p => p.metric_value) : [],
        backgroundColor: [
          'rgba(255, 99, 132, 0.8)',
          'rgba(54, 162, 235, 0.8)',
          'rgba(255, 205, 86, 0.8)',
          'rgba(75, 192, 192, 0.8)',
          'rgba(153, 102, 255, 0.8)',
          'rgba(255, 159, 64, 0.8)',
          'rgba(199, 199, 199, 0.8)',
          'rgba(83, 102, 255, 0.8)',
          'rgba(255, 99, 255, 0.8)',
          'rgba(99, 255, 132, 0.8)',
        ],
        borderColor: [
          'rgba(255, 99, 132, 1)',
          'rgba(54, 162, 235, 1)',
          'rgba(255, 205, 86, 1)',
          'rgba(75, 192, 192, 1)',
          'rgba(153, 102, 255, 1)',
          'rgba(255, 159, 64, 1)',
          'rgba(199, 199, 199, 1)',
          'rgba(83, 102, 255, 1)',
          'rgba(255, 99, 255, 1)',
          'rgba(99, 255, 132, 1)',
        ],
        borderWidth: 2,
      },
    ],
  };

  const monthlyPeakChartData = monthlyPeakData && {
    labels: monthlyPeakData.months,
    datasets: [
      {
        label: 'Monthly Peak Demand',
        data: monthlyPeakData.peak_demand,
        backgroundColor: 'rgba(75, 192, 192, 0.6)',
        borderColor: 'rgba(75, 192, 192, 1)',
        borderWidth: 2,
        fill: true,
        tension: 0.4,
      },
    ],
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

  const barOptions = {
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
        font: {
          size: 16,
          weight: 'bold',
        },
      },
    },
    scales: {
      y: {
        beginAtZero: true,
        title: {
          display: true,
          text: 'Total Demand',
        },
      },
      x: {
        title: {
          display: true,
          text: 'Product',
        },
      },
    },
  };

  const monthlyOptions = {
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
        font: {
          size: 16,
          weight: 'bold',
        },
      },
    },
    scales: {
      y: {
        beginAtZero: true,
        title: {
          display: true,
          text: 'Peak Order Quantity',
        },
      },
      x: {
        title: {
          display: true,
          text: 'Month',
        },
      },
    },
  };

  return (
    <div className="charts-container">
      <div className="chart-wrapper">
        <h2>Revenue Forecast</h2>
        <div style={{ height: '400px', marginBottom: '20px' }}>
          <Line 
            data={forecastChartData} 
            options={{
              ...chartOptions,
              plugins: {
                ...chartOptions.plugins,
                title: {
                  ...chartOptions.plugins.title,
                  text: 'Revenue Forecast Chart'
                }
              }
            }} 
          />
        </div>
      </div>

      {highDemandChartData && highDemandData.products && highDemandData.products.length > 0 && (
        <div className="chart-wrapper">
          <h2>High Demand Products</h2>
          <div style={{ height: '400px', marginBottom: '20px' }}>
            <Bar 
              data={highDemandChartData} 
              options={{
                ...barOptions,
                plugins: {
                  ...barOptions.plugins,
                  title: {
                    ...barOptions.plugins.title,
                    text: 'Top 10 High Demand Products'
                  }
                }
              }} 
            />
          </div>
        </div>
      )}

      {monthlyPeakChartData && (
        <div className="chart-wrapper">
          <h2>Monthly Peak Demand</h2>
          <div style={{ height: '400px', marginBottom: '20px' }}>
            <Line 
              data={monthlyPeakChartData} 
              options={{
                ...monthlyOptions,
                plugins: {
                  ...monthlyOptions.plugins,
                  title: {
                    ...monthlyOptions.plugins.title,
                    text: 'Monthly Peak Product Demand'
                  }
                }
              }} 
            />
          </div>
        </div>
      )}
    </div>
  );
};

const StatsDashboard = ({ forecastData, historicalData, modelMetrics }) => {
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
    </div>
  );
};

const App = () => {
  const [scenarioLoading, setScenarioLoading] = useState(false);
  const [scenarioError, setScenarioError] = useState(null);
  const [scenarioActive, setScenarioActive] = useState(false);

  const [forecastData, setForecastData] = useState(null);
  const [historicalData, setHistoricalData] = useState(null);
  const [highDemandData, setHighDemandData] = useState(null);
  const [monthlyPeakData, setMonthlyPeakData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [modelStatus, setModelStatus] = useState('loading');
  const [modelParams, setModelParams] = useState({
    days: 30,
    startDate: new Date().toISOString().split('T')[0]
  });

  const BACKEND_URL = 'http://localhost:8000';

  // Generate mock monthly peak data
  const generateMonthlyPeakData = () => {
    const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    const peak_demand = months.map((_, index) => 
      Math.floor(2000 + Math.sin(index / 2) * 800 + (Math.random() - 0.5) * 600)
    );

    return {
      months,
      peak_demand
    };
  };

  // Generate fallback forecast data
  const generateFallbackData = () => {
    const days = [];
    const values = [];
    const confidenceUpper = [];
    const confidenceLower = [];
    const startDate = new Date();
    
    for (let i = 0; i < modelParams.days; i++) {
      const date = new Date(startDate);
      date.setDate(startDate.getDate() + i);
      
      const formattedDate = date.toLocaleDateString('en-US', { 
        month: 'short', 
        day: 'numeric' 
      });
      
      days.push(formattedDate);
      
      const seasonalTrend = Math.sin(i / 15) * 1200;
      const weeklyPattern = Math.sin(i / 7) * 600;
      const growthTrend = i * 12;
      const randomVariation = (Math.random() - 0.5) * 1500;
      const marketVolatility = Math.sin(i / 4) * 800;
      const baseValue = 2500;
      
      const prediction = Math.round(Math.max(1000, 
        baseValue + seasonalTrend + weeklyPattern + growthTrend + randomVariation + marketVolatility
      ));
      
      const margin = prediction * (0.15 + Math.random() * 0.15);
      
      values.push(prediction);
      confidenceUpper.push(Math.round(prediction + margin));
      confidenceLower.push(Math.round(prediction - margin));
    }
    
    return { 
      labels: days, 
      values: values,
      confidence_upper: confidenceUpper,
      confidence_lower: confidenceLower,
      model_metrics: {
        mse: 2890.7,
        mae: 187.4,
        r2_score: 0.89,
        feature_count: 12,
        features_used: ['historical_demand', 'seasonal_trend', 'market_volatility', 'inventory_turnover']
      }
    };
  };

  // Format date for display
  const formatDateForDisplay = (dateString) => {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', { 
      month: 'short', 
      day: 'numeric' 
    });
  };

  // Load data from backend
  const loadDataFromBackend = async () => {
    setLoading(true);
    setError(null);
    
    try {
      console.log('Attempting to connect to backend...');
      
      // First check if backend is healthy
      const healthResponse = await fetch(`${BACKEND_URL}/api/health`, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
        },
      });
      
      if (!healthResponse.ok) {
        throw new Error('Backend health check failed');
      }
      
      const healthData = await healthResponse.json();
      console.log('Backend health check:', healthData);
      
      // Load dataset first
      const datasetResponse = await fetch(`${BACKEND_URL}/api/load-dataset`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          data_path: "DATA_PATH",
          format: "auto"
        })
      });
      
      if (!datasetResponse.ok) {
        throw new Error('Failed to load dataset');
      }
      
      const datasetData = await datasetResponse.json();
      console.log('Dataset loaded:', datasetData);
      
      // Set historical data from dataset response
      if (datasetData.data && datasetData.data.length > 0) {
        setHistoricalData(datasetData.data);
      }
      
      // Get forecast data
      const forecastResponse = await fetch(`${BACKEND_URL}/api/forecast`, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
        },
      });
      
      if (!forecastResponse.ok) {
        throw new Error('Failed to get forecast data');
      }
      
      const forecastData = await forecastResponse.json();
      console.log('Forecast data received:', forecastData);
      
      // Transform backend data to match frontend expectations
      const transformedForecastData = {
        labels: forecastData.labels.map(formatDateForDisplay),
        values: forecastData.values,
        confidence_upper: forecastData.confidence_upper || null,
        confidence_lower: forecastData.confidence_lower || null,
        model_metrics: {
          feature_count: forecastData.feature_count || 0,
          features_used: forecastData.features_used || []
        }
      };
      
      setForecastData(transformedForecastData);
      
      // Get high demand products
      try {
        const highDemandResponse = await fetch(`${BACKEND_URL}/api/high-demand-products`, {
          method: 'GET',
          headers: {
            'Content-Type': 'application/json',
          },
        });
        
        if (highDemandResponse.ok) {
          const highDemandData = await highDemandResponse.json();
          console.log('High demand data received:', highDemandData);
          setHighDemandData(highDemandData);
        }
      } catch (err) {
        console.log('High demand products not available:', err.message);
      }
      
      setModelStatus('loaded');
      console.log('✅ Successfully loaded data from backend');
      
    } catch (err) {
      console.error('Backend connection error:', err);
      setError(`Backend connection failed: ${err.message}. Using fallback data.`);
      
      // Use fallback data
      setForecastData(generateFallbackData());
      setModelStatus('fallback');
      
      // Generate sample historical data
      const historicalSample = [];
      const startDate = new Date();
      startDate.setDate(startDate.getDate() - 30);
      
      for (let i = 0; i < 30; i++) {
        const date = new Date(startDate);
        date.setDate(startDate.getDate() + i);
        
        historicalSample.push({
          date: date.toISOString().split('T')[0],
          value: Math.max(1000, 2000 + Math.sin(i / 5) * 500 + (Math.random() - 0.5) * 800)
        });
      }
      
      setHistoricalData(historicalSample);
    }
    
    // Generate monthly peak data (this would also come from backend in real implementation)
    setMonthlyPeakData(generateMonthlyPeakData());
    
    setLoading(false);
  };

  const runScenarioForecast = async ({ scenario, days, start_date }) => {
  setScenarioLoading(true);
  setScenarioError(null);
  try {
    const res = await fetch(`${BACKEND_URL}/api/scenario-forecast`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scenario, days, start_date })
    });
    if (!res.ok) throw new Error('Scenario forecast failed');
    const data = await res.json();
    const transformed = {
      labels: data.labels.map(formatDateForDisplay),
      values: data.values,
      confidence_upper: data.confidence_upper || null,
      confidence_lower: data.confidence_lower || null,
      model_metrics: {
        feature_count: data.feature_count || 0,
        features_used: data.features_used || []
      },
      scenario_applied: data.scenario_applied || scenario
    };
    setForecastData(transformed);
    setScenarioActive(true);
  } catch (err) {
    setScenarioError(err.message);
  }
  setScenarioLoading(false);
};

const clearScenario = () => {
  setScenarioActive(false);
  setScenarioError(null);
  refreshData();
};

const refreshData = () => {
    loadDataFromBackend();
  };

  const updateModelParams = (newParams) => {
    setModelParams(prev => ({ ...prev, ...newParams }));
  };

  const exportToCSV = () => {
    if (!forecastData) return;
    
    const csvContent = [
      ['Date', 'Forecasted Value', 'Confidence Upper', 'Confidence Lower'],
      ...forecastData.labels.map((label, index) => [
        label, 
        forecastData.values[index],
        forecastData.confidence_upper ? forecastData.confidence_upper[index] : '',
        forecastData.confidence_lower ? forecastData.confidence_lower[index] : ''
      ])
    ].map(row => row.join(',')).join('\n');
    
    const blob = new Blob([csvContent], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `forecast_${new Date().toISOString().split('T')[0]}.csv`;
    link.click();
    window.URL.revokeObjectURL(url);
  };

  useEffect(() => {
    loadDataFromBackend();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (modelStatus === 'loaded') {
      loadDataFromBackend();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [modelStatus, modelParams]);

  if (loading) {
    return (
      <div className="app">
        <div className="loading-container">
          <div className="loading-spinner"></div>
          <p>Loading supply chain data...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="app">
      <header className="app-header">
        <h1>🚀 ML-Powered Supply Chain Forecast</h1>
        <div className="header-actions">
          <div className="model-controls">
            <div className="control-group">
              <label htmlFor="forecast-days">Forecast Days:</label>
              <input 
                id="forecast-days"
                type="number" 
                value={modelParams.days}
                onChange={(e) => updateModelParams({ days: parseInt(e.target.value) })}
                min="1"
                max="365"
                className="control-input"
              />
            </div>
            <div className="control-group">
              <label htmlFor="start-date">Start Date:</label>
              <input 
                id="start-date"
                type="date" 
                value={modelParams.startDate}
                onChange={(e) => updateModelParams({ startDate: e.target.value })}
                className="control-input"
              />
            </div>
          </div>
          <div className="action-buttons">
            <button onClick={refreshData} className="refresh-btn">
              🔄 Refresh Data
            </button>
            <button onClick={exportToCSV} className="export-btn">
              📊 Export CSV
            </button>
          </div>
        </div>
      </header>

      {error && (
        <div className="error-banner">
          <p>⚠️ {error}</p>
        </div>
      )}

      <main className="main-content">
        <ScenarioPanel 
          onRunScenario={runScenarioForecast} 
          loading={scenarioLoading}
        />
        {scenarioActive && (
          <div className="scenario-banner">
            <span>Scenario forecast active.</span>
            <button onClick={clearScenario} className="clear-scenario-btn">Clear Scenario</button>
            {scenarioError && <span className="scenario-error">{scenarioError}</span>}
          </div>
        )}
        <section className="model-info">
          <div className="info-card">
            <h3>🤖 Model Status</h3>
            <p><strong>Status:</strong> {
              modelStatus === 'loaded' ? '✅ Backend Connected' :
              modelStatus === 'loading' ? '🔄 Loading...' :
              '📊 Using Fallback Data'
            }</p>
            <p><strong>Data Points:</strong> {historicalData?.length || 0} historical records</p>
            <p><strong>Forecast Period:</strong> {modelParams.days} days</p>
            <p><strong>Last Updated:</strong> {new Date().toLocaleString()}</p>
          </div>
        </section>

        <StatsDashboard 
          forecastData={forecastData} 
          historicalData={historicalData}
          modelMetrics={forecastData?.model_metrics}
        />

        <ForecastChart 
          data={forecastData} 
          highDemandData={highDemandData}
          monthlyPeakData={monthlyPeakData}
        />

        <section className="insights-section">
          <div className="insight-card">
            <h3>📈 Key Insights</h3>
            <ul>
              <li>Peak demand day: {forecastData?.values ? `Day ${forecastData.values.indexOf(Math.max(...forecastData.values)) + 1}` : 'Calculating...'}</li>
<li>Highest revenue day: {forecastData?.values ? `${forecastData.labels[forecastData.values.indexOf(Math.max(...forecastData.values))]} ($${Math.max(...forecastData.values).toLocaleString()})` : 'Calculating...'}</li>
<li>Lowest revenue day: {forecastData?.values ? `${forecastData.labels[forecastData.values.indexOf(Math.min(...forecastData.values))]} ($${Math.min(...forecastData.values).toLocaleString()})` : 'Calculating...'}</li>
<li>Average daily revenue: ${forecastData?.values ? Math.round(forecastData.values.reduce((sum, val) => sum + val, 0) / forecastData.values.length).toLocaleString() : 'Calculating...'}</li>
              <li>Top performing product: {highDemandData?.products && highDemandData.products.length > 0 ? highDemandData.products[0].product : 'Analyzing...'}</li>
              <li>Highest demand month: {monthlyPeakData?.months ? monthlyPeakData.months[monthlyPeakData.peak_demand.indexOf(Math.max(...monthlyPeakData.peak_demand))] : 'Analyzing...'}</li>
            </ul>
          </div>
        </section>
      </main>
    </div>
  );
};

export default App;