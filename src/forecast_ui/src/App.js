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

<<<<<<< HEAD
// --- ScenarioForecastDashboard and other dashboard components go here ---
// (Keep your ScenarioForecastDashboard, ForecastVsActualChart, etc. as you had them.)
// If you want the full file with all dashboards, let me know and I will include those as well.
=======
const ForecastDashboard = () => {
  const [forecastData, setForecastData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  // Function to fetch forecast data from backend
  const fetchForecast = async () => {
    setLoading(true);
    setError(null);
    
    try {
      const response = await fetch('/api/forecast');
      
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      
      const data = await response.json();
      setForecastData(data);
    } catch (err) {
      setError(err.message);
      console.error('Error fetching forecast:', err);
    } finally {
      setLoading(false);
    }
  };

  // Fetch data on component mount
  useEffect(() => {
    fetchForecast();
  }, []);

  return (
    <div className="min-h-screen bg-gray-50 p-6">
      <div className="max-w-6xl mx-auto">
        <div className="mb-6">
          <h1 className="text-3xl font-bold text-gray-900 mb-2">Revenue Forecast Dashboard</h1>
          <p className="text-gray-600">AI-powered revenue predictions for the next 10 days</p>
        </div>

        {/* Control Panel */}
        <div className="bg-white p-4 rounded-lg shadow-md mb-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-4">
              <button
                onClick={fetchForecast}
                disabled={loading}
                className="bg-blue-500 hover:bg-blue-600 disabled:bg-blue-300 text-white px-4 py-2 rounded-md transition-colors"
              >
                {loading ? 'Loading...' : 'Refresh Forecast'}
              </button>
              
              {forecastData && (
                <div className="text-sm text-gray-600">
                  Last updated: {new Date().toLocaleString()}
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Error Display */}
        {error && (
          <div className="bg-red-50 border border-red-200 rounded-md p-4 mb-6">
            <div className="flex">
              <div className="ml-3">
                <h3 className="text-sm font-medium text-red-800">Error</h3>
                <p className="text-sm text-red-700 mt-1">{error}</p>
                <p className="text-xs text-red-600 mt-1">
                  Make sure your backend is running and the model is loaded.
                </p>
              </div>
            </div>
          </div>
        )}

        {/* Loading State */}
        {loading && (
          <div className="bg-white p-6 rounded-lg shadow-md">
            <div className="flex items-center justify-center py-8">
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500"></div>
              <span className="ml-3 text-gray-600">Loading forecast data...</span>
            </div>
          </div>
        )}

        {/* Forecast Chart */}
        {!loading && forecastData && (
          <ForecastChart data={forecastData} />
        )}

        {/* Summary Stats */}
        {forecastData && (
          <div className="mt-6 grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="bg-white p-4 rounded-lg shadow-md">
              <h3 className="text-sm font-medium text-gray-500">Average Forecast</h3>
              <p className="text-2xl font-bold text-gray-900">
                ${(forecastData.values.reduce((a, b) => a + b, 0) / forecastData.values.length).toLocaleString()}
              </p>
            </div>
            
            <div className="bg-white p-4 rounded-lg shadow-md">
              <h3 className="text-sm font-medium text-gray-500">Peak Forecast</h3>
              <p className="text-2xl font-bold text-green-600">
                ${Math.max(...forecastData.values).toLocaleString()}
              </p>
            </div>
            
            <div className="bg-white p-4 rounded-lg shadow-md">
              <h3 className="text-sm font-medium text-gray-500">Forecast Period</h3>
              <p className="text-2xl font-bold text-blue-600">
                {forecastData.labels.length} days
              </p>
            </div>
          </div>
        )}
      </div>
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
// 1. Forecast vs Actual Line Chart Component
const ForecastVsActualChart = ({ backendUrl }) => {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [params, setParams] = useState({
    forecast_days: 30,
    start_date: new Date().toISOString().split('T')[0]
  });

  const fetchData = async () => {
    setLoading(true);
    try {
      const response = await fetch(`${backendUrl}/api/forecast-vs-actual?` + 
        new URLSearchParams(params));
      const result = await response.json();
      setData(result);
    } catch (error) {
      console.error('Error fetching forecast vs actual:', error);
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchData();
  }, [params]);

  if (loading) return <div className="loading-spinner">Loading forecast vs actual...</div>;
  if (!data) return <div>No data available</div>;

  const chartData = {
    labels: data.dates,
    datasets: [
      {
        label: 'Historical Actual',
        data: data.historical_actual,
        borderColor: 'rgba(34, 197, 94, 1)',
        backgroundColor: 'rgba(34, 197, 94, 0.1)',
        fill: false,
        tension: 0.4,
        pointRadius: 3,
      },
      {
        label: 'Forecast',
        data: data.forecast_values,
        borderColor: 'rgba(59, 130, 246, 1)',
        backgroundColor: 'rgba(59, 130, 246, 0.1)',
        fill: false,
        tension: 0.4,
        pointRadius: 3,
        borderDash: [5, 5],
      },
      {
        label: 'Upper Confidence',
        data: data.confidence_upper,
        borderColor: 'rgba(239, 68, 68, 0.5)',
        backgroundColor: 'rgba(239, 68, 68, 0.1)',
        fill: false,
        pointRadius: 0,
        borderDash: [2, 2],
      },
      {
        label: 'Lower Confidence',
        data: data.confidence_lower,
        borderColor: 'rgba(239, 68, 68, 0.5)',
        backgroundColor: 'rgba(239, 68, 68, 0.1)',
        fill: false,
        pointRadius: 0,
        borderDash: [2, 2],
      }
    ]
  };

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      title: {
        display: true,
        text: 'Forecast vs Actual Demand',
        font: { size: 16, weight: 'bold' }
      },
      legend: {
        position: 'top',
      },
      annotation: {
        annotations: {
          ...(data.peak_demand && {
            peak: {
              type: 'point',
              xValue: data.peak_demand.date,
              yValue: data.peak_demand.value,
              backgroundColor: 'rgba(255, 99, 132, 0.8)',
              borderColor: 'rgba(255, 99, 132, 1)',
              radius: 8,
              label: {
                content: `Peak: ${data.peak_demand.value}`,
                enabled: true,
                position: 'top'
              }
            }
          }),
          ...(data.low_demand && {
            low: {
              type: 'point',
              xValue: data.low_demand.date,
              yValue: data.low_demand.value,
              backgroundColor: 'rgba(54, 162, 235, 0.8)',
              borderColor: 'rgba(54, 162, 235, 1)',
              radius: 8,
              label: {
                content: `Low: ${data.low_demand.value}`,
                enabled: true,
                position: 'bottom'
              }
            }
          })
        }
      }
    },
    scales: {
      y: {
        beginAtZero: true,
        title: {
          display: true,
          text: 'Demand'
        }
      },
      x: {
        title: {
          display: true,
          text: 'Date'
        }
      }
    }
  };

  return (
    <div className="chart-wrapper">
      <div className="chart-controls">
        <div className="control-group">
          <label>Forecast Days:</label>
          <input 
            type="number" 
            value={params.forecast_days}
            onChange={(e) => setParams({...params, forecast_days: parseInt(e.target.value)})}
            min="1" max="365"
            className="control-input"
          />
        </div>
        <div className="control-group">
          <label>Start Date:</label>
          <input 
            type="date" 
            value={params.start_date}
            onChange={(e) => setParams({...params, start_date: e.target.value})}
            className="control-input"
          />
        </div>
        <button onClick={fetchData} className="refresh-btn">Refresh</button>
      </div>
      <div style={{ height: '400px' }}>
        <Line data={chartData} options={options} />
      </div>
    </div>
  );
};

// Fixed Forecast by Category Bar Chart Component
const ForecastByCategoryChart = ({ backendUrl }) => {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [params, setParams] = useState({
    category_type: 'product',
    forecast_days: 30,
    top_n: 20  // Changed from 'limit' to 'top_n' to match backend
  });

  const fetchData = async () => {
    setLoading(true);
    try {
      const response = await fetch(`${backendUrl}/api/forecast-by-category?` + 
        new URLSearchParams(params));
      const result = await response.json();
      setData(result);
    } catch (error) {
      console.error('Error fetching forecast by category:', error);
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchData();
  }, [params]);

  if (loading) return <div className="loading-spinner">Loading category forecast...</div>;
  if (!data || !data.forecasts) return <div>No data available</div>;

  // Extract data from the forecasts array
  const chartData = {
    labels: data.forecasts.map(item => item.category),
    datasets: [
      {
        label: 'Total Forecast',
        data: data.forecasts.map(item => item.total_forecast),
        backgroundColor: 'rgba(59, 130, 246, 0.7)',
        borderColor: 'rgba(59, 130, 246, 1)',
        borderWidth: 1,
      },
      {
        label: 'Historical Average',
        data: data.forecasts.map(item => item.historical_avg),
        backgroundColor: 'rgba(34, 197, 94, 0.7)',
        borderColor: 'rgba(34, 197, 94, 1)',
        borderWidth: 1,
      }
    ]
  };

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      title: {
        display: true,
        text: `Forecast by ${params.category_type.charAt(0).toUpperCase() + params.category_type.slice(1)}`,
        font: { size: 16, weight: 'bold' }
      },
      legend: {
        position: 'top',
      }
    },
    scales: {
      y: {
        beginAtZero: true,
        title: {
          display: true,
          text: 'Revenue'
        }
      },
      x: {
        title: {
          display: true,
          text: params.category_type.charAt(0).toUpperCase() + params.category_type.slice(1)
        }
      }
    }
  };

  return (
    <div className="chart-wrapper">
      <div className="chart-controls">
        <div className="control-group">
          <label>Category Type:</label>
          <select 
            value={params.category_type}
            onChange={(e) => setParams({...params, category_type: e.target.value})}
            className="control-input"
          >
            <option value="product">Product</option>
            <option value="city">City</option>
            <option value="category">Category</option>
            <option value="customer">Customer</option>
          </select>
        </div>
        <div className="control-group">
          <label>Forecast Days:</label>
          <input 
            type="number" 
            value={params.forecast_days}
            onChange={(e) => setParams({...params, forecast_days: parseInt(e.target.value)})}
            min="1" max="365"
            className="control-input"
          />
        </div>
        <div className="control-group">
          <label>Top N:</label>
          <input 
            type="number" 
            value={params.top_n}
            onChange={(e) => setParams({...params, top_n: parseInt(e.target.value)})}
            min="5" max="50"
            className="control-input"
          />
        </div>
        <button onClick={fetchData} className="refresh-btn">Refresh</button>
      </div>
      
      {/* Display summary info */}
      <div className="summary-info" style={{ marginBottom: '10px', padding: '10px', background: '#f5f5f5', borderRadius: '4px' }}>
        <p><strong>Total Categories:</strong> {data.total_categories}</p>
        <p><strong>Total Forecast Sum:</strong> ${data.total_forecast_sum?.toLocaleString()}</p>
        <p><strong>Forecast Period:</strong> {data.forecast_days} days</p>
      </div>
      
      <div style={{ height: '400px' }}>
        <Bar data={chartData} options={options} />
      </div>
    </div>
  );
};



// Fixed Rolling Error Metrics Component
const RollingErrorMetrics = ({ backendUrl }) => {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [params, setParams] = useState({
    window_size: 7,
    days_back: 60
  });

  const fetchData = async () => {
    setLoading(true);
    try {
      const response = await fetch(`${backendUrl}/api/rolling-error-metrics?` + 
        new URLSearchParams(params));
      const result = await response.json();
      setData(result);
    } catch (error) {
      console.error('Error fetching rolling error metrics:', error);
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchData();
  }, [params]);

  if (loading) return <div className="loading-spinner">Loading error metrics...</div>;
  if (!data || !data.metrics || data.metrics.length === 0) return <div>No data available</div>;

  // Extract data from the metrics array
  const dates = data.metrics.map(item => item.date);
  const maeData = data.metrics.map(item => item.mae || null);
  const rmseData = data.metrics.map(item => item.rmse || null);
  const wapeData = data.metrics.map(item => item.wape || null);
  const biasData = data.metrics.map(item => item.bias || null);

  const chartData = {
    labels: dates,
    datasets: [
      {
        label: 'MAE',
        data: maeData,
        borderColor: 'rgba(239, 68, 68, 1)',
        backgroundColor: 'rgba(239, 68, 68, 0.1)',
        fill: false,
        tension: 0.4,
        yAxisID: 'y',
      },
      {
        label: 'RMSE',
        data: rmseData,
        borderColor: 'rgba(59, 130, 246, 1)',
        backgroundColor: 'rgba(59, 130, 246, 0.1)',
        fill: false,
        tension: 0.4,
        yAxisID: 'y',
      },
      {
        label: 'WAPE (%)',
        data: wapeData,
        borderColor: 'rgba(34, 197, 94, 1)',
        backgroundColor: 'rgba(34, 197, 94, 0.1)',
        fill: false,
        tension: 0.4,
        yAxisID: 'y1',
      },
      {
        label: 'BIAS',
        data: biasData,
        borderColor: 'rgba(168, 85, 247, 1)',
        backgroundColor: 'rgba(168, 85, 247, 0.1)',
        fill: false,
        tension: 0.4,
        yAxisID: 'y',
      }
    ]
  };

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      title: {
        display: true,
        text: 'Rolling Error Metrics',
        font: { size: 16, weight: 'bold' }
      },
      legend: {
        position: 'top',
      }
    },
    scales: {
      y: {
        type: 'linear',
        display: true,
        position: 'left',
        title: {
          display: true,
          text: 'Error Value'
        }
      },
      y1: {
        type: 'linear',
        display: true,
        position: 'right',
        title: {
          display: true,
          text: 'WAPE (%)'
        },
        grid: {
          drawOnChartArea: false,
        },
      },
      x: {
        title: {
          display: true,
          text: 'Date'
        }
      }
    }
  };

  return (
    <div className="chart-wrapper">
      <div className="chart-controls">
        <div className="control-group">
          <label>Window Size:</label>
          <input 
            type="number" 
            value={params.window_size}
            onChange={(e) => setParams({...params, window_size: parseInt(e.target.value)})}
            min="3" max="30"
            className="control-input"
          />
        </div>
        <div className="control-group">
          <label>Days Back:</label>
          <input 
            type="number" 
            value={params.days_back}
            onChange={(e) => setParams({...params, days_back: parseInt(e.target.value)})}
            min="14" max="365"
            className="control-input"
          />
        </div>
        <button onClick={fetchData} className="refresh-btn">Refresh</button>
      </div>
      
      {/* Display basic info */}
      <div className="info-bar" style={{ marginBottom: '10px', padding: '8px', background: '#f0f0f0', borderRadius: '4px' }}>
        <span><strong>Window Size:</strong> {data.window_size} days</span>
        <span style={{ marginLeft: '20px' }}><strong>Data Points:</strong> {data.total_points}</span>
        <span style={{ marginLeft: '20px' }}><strong>Period:</strong> {data.days_back} days back</span>
      </div>
      
      <div style={{ height: '400px' }}>
        <Line data={chartData} options={options} />
      </div>
      
      {/* Summary Statistics */}
      {data.summary_stats && Object.keys(data.summary_stats).length > 0 && (
        <div className="metrics-summary" style={{ marginTop: '20px' }}>
          <h4>Summary Statistics:</h4>
          <div className="summary-grid" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '10px' }}>
            {data.summary_stats.mae && (
              <div className="summary-item" style={{ padding: '10px', background: '#f9f9f9', borderRadius: '4px' }}>
                <div><strong>MAE Statistics:</strong></div>
                <div>Mean: {data.summary_stats.mae.mean.toFixed(2)}</div>
                <div>Std: {data.summary_stats.mae.std.toFixed(2)}</div>
                <div>Min: {data.summary_stats.mae.min.toFixed(2)}</div>
                <div>Max: {data.summary_stats.mae.max.toFixed(2)}</div>
              </div>
            )}
            {data.summary_stats.rmse && (
              <div className="summary-item" style={{ padding: '10px', background: '#f9f9f9', borderRadius: '4px' }}>
                <div><strong>RMSE Statistics:</strong></div>
                <div>Mean: {data.summary_stats.rmse.mean.toFixed(2)}</div>
                <div>Std: {data.summary_stats.rmse.std.toFixed(2)}</div>
                <div>Min: {data.summary_stats.rmse.min.toFixed(2)}</div>
                <div>Max: {data.summary_stats.rmse.max.toFixed(2)}</div>
              </div>
            )}
            {data.summary_stats.wape && (
              <div className="summary-item" style={{ padding: '10px', background: '#f9f9f9', borderRadius: '4px' }}>
                <div><strong>WAPE Statistics:</strong></div>
                <div>Mean: {data.summary_stats.wape.mean.toFixed(2)}%</div>
                <div>Std: {data.summary_stats.wape.std.toFixed(2)}%</div>
                <div>Min: {data.summary_stats.wape.min.toFixed(2)}%</div>
                <div>Max: {data.summary_stats.wape.max.toFixed(2)}%</div>
              </div>
            )}
            {data.summary_stats.bias && (
              <div className="summary-item" style={{ padding: '10px', background: '#f9f9f9', borderRadius: '4px' }}>
                <div><strong>BIAS Statistics:</strong></div>
                <div>Mean: {data.summary_stats.bias.mean.toFixed(2)}</div>
                <div>Std: {data.summary_stats.bias.std.toFixed(2)}</div>
                <div>Min: {data.summary_stats.bias.min.toFixed(2)}</div>
                <div>Max: {data.summary_stats.bias.max.toFixed(2)}</div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};


// Fixed Forecast Accuracy Table Component
const ForecastAccuracyTable = ({ backendUrl }) => {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [params, setParams] = useState({
    period_type: 'daily',  // Changed from 'groupby' to match backend
    days_back: 30
  });

  const fetchData = async () => {
    setLoading(true);
    try {
      const response = await fetch(`${backendUrl}/api/forecast-accuracy-table?` + 
        new URLSearchParams(params));
      const result = await response.json();
      setData(result);
    } catch (error) {
      console.error('Error fetching forecast accuracy table:', error);
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchData();
  }, [params]);

  if (loading) return <div className="loading-spinner">Loading accuracy table...</div>;
  if (!data || !data.accuracy_table) return <div>No data available</div>;

  return (
    <div className="table-wrapper">
      <div className="chart-controls">
        <div className="control-group">
          <label>Period Type:</label>
          <select 
            value={params.period_type}
            onChange={(e) => setParams({...params, period_type: e.target.value})}
            className="control-input"
          >
            <option value="daily">Daily</option>
            <option value="weekly">Weekly</option>
            <option value="monthly">Monthly</option>
          </select>
        </div>
        <div className="control-group">
          <label>Days Back:</label>
          <input 
            type="number" 
            value={params.days_back}
            onChange={(e) => setParams({...params, days_back: parseInt(e.target.value)})}
            min="7" max="365"
            className="control-input"
          />
        </div>
        <button onClick={fetchData} className="refresh-btn">Refresh</button>
      </div>
      
      <div className="table-header" style={{ marginBottom: '10px' }}>
        <h3>Forecast Accuracy by {params.period_type.charAt(0).toUpperCase() + params.period_type.slice(1)}</h3>
        <p>Total Periods: {data.total_periods} | Days Back: {data.days_back}</p>
      </div>
      
      <div className="accuracy-table-container" style={{ overflowX: 'auto', marginBottom: '20px' }}>
        <table className="accuracy-table" style={{ width: '100%', borderCollapse: 'collapse' }}>
          <thead>
            <tr style={{ backgroundColor: '#f5f5f5' }}>
              <th style={{ padding: '10px', border: '1px solid #ddd', textAlign: 'left' }}>Period</th>
              <th style={{ padding: '10px', border: '1px solid #ddd', textAlign: 'right' }}>Actual</th>
              <th style={{ padding: '10px', border: '1px solid #ddd', textAlign: 'right' }}>Predicted</th>
              <th style={{ padding: '10px', border: '1px solid #ddd', textAlign: 'right' }}>Error</th>
              <th style={{ padding: '10px', border: '1px solid #ddd', textAlign: 'right' }}>Abs Error</th>
              <th style={{ padding: '10px', border: '1px solid #ddd', textAlign: 'right' }}>Error %</th>
              <th style={{ padding: '10px', border: '1px solid #ddd', textAlign: 'right' }}>Accuracy %</th>
            </tr>
          </thead>
          <tbody>
            {data.accuracy_table.map((period, index) => (
              <tr key={index} style={{ backgroundColor: index % 2 === 0 ? '#f9f9f9' : 'white' }}>
                <td style={{ padding: '8px', border: '1px solid #ddd' }}>{period.period}</td>
                <td style={{ padding: '8px', border: '1px solid #ddd', textAlign: 'right' }}>
                  {period.actual.toLocaleString()}
                </td>
                <td style={{ padding: '8px', border: '1px solid #ddd', textAlign: 'right' }}>
                  {period.predicted.toLocaleString()}
                </td>
                <td style={{ 
                  padding: '8px', 
                  border: '1px solid #ddd', 
                  textAlign: 'right',
                  color: period.error > 0 ? 'green' : 'red'
                }}>
                  {period.error > 0 ? '+' : ''}{period.error.toFixed(0)}
                </td>
                <td style={{ padding: '8px', border: '1px solid #ddd', textAlign: 'right' }}>
                  {period.abs_error.toFixed(0)}
                </td>
                <td style={{ padding: '8px', border: '1px solid #ddd', textAlign: 'right' }}>
                  {period.pct_error.toFixed(1)}%
                </td>
                <td style={{ padding: '8px', border: '1px solid #ddd', textAlign: 'right' }}>
                  {period.accuracy.toFixed(1)}%
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      
      {/* Overall Summary */}
      {data.overall_summary && (
        <div className="accuracy-summary">
          <h4>Overall Summary:</h4>
          <div className="summary-grid" style={{ 
            display: 'grid', 
            gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', 
            gap: '10px',
            marginTop: '10px'
          }}>
            <div className="summary-item" style={{ 
              padding: '10px', 
              background: '#f0f8ff', 
              borderRadius: '4px',
              display: 'flex',
              justifyContent: 'space-between'
            }}>
              <span><strong>Total Actual:</strong></span>
              <span>{data.overall_summary.total_actual.toLocaleString()}</span>
            </div>
            <div className="summary-item" style={{ 
              padding: '10px', 
              background: '#f0f8ff', 
              borderRadius: '4px',
              display: 'flex',
              justifyContent: 'space-between'
            }}>
              <span><strong>Total Predicted:</strong></span>
              <span>{data.overall_summary.total_predicted.toLocaleString()}</span>
            </div>
            <div className="summary-item" style={{ 
              padding: '10px', 
              background: '#f0f8ff', 
              borderRadius: '4px',
              display: 'flex',
              justifyContent: 'space-between'
            }}>
              <span><strong>Total Error:</strong></span>
              <span style={{ color: data.overall_summary.total_error > 0 ? 'green' : 'red' }}>
                {data.overall_summary.total_error > 0 ? '+' : ''}{data.overall_summary.total_error.toFixed(0)}
              </span>
            </div>
            <div className="summary-item" style={{ 
              padding: '10px', 
              background: '#f0f8ff', 
              borderRadius: '4px',
              display: 'flex',
              justifyContent: 'space-between'
            }}>
              <span><strong>MAE:</strong></span>
              <span>{data.overall_summary.mae.toFixed(2)}</span>
            </div>
            <div className="summary-item" style={{ 
              padding: '10px', 
              background: '#f0f8ff', 
              borderRadius: '4px',
              display: 'flex',
              justifyContent: 'space-between'
            }}>
              <span><strong>WAPE:</strong></span>
              <span>{data.overall_summary.wape.toFixed(2)}%</span>
            </div>
            <div className="summary-item" style={{ 
              padding: '10px', 
              background: '#f0f8ff', 
              borderRadius: '4px',
              display: 'flex',
              justifyContent: 'space-between'
            }}>
              <span><strong>BIAS:</strong></span>
              <span>{data.overall_summary.bias.toFixed(2)}</span>
            </div>
            <div className="summary-item" style={{ 
              padding: '10px', 
              background: '#e8f5e8', 
              borderRadius: '4px',
              display: 'flex',
              justifyContent: 'space-between'
            }}>
              <span><strong>Overall Accuracy:</strong></span>
              <span style={{ fontWeight: 'bold' }}>{data.overall_summary.accuracy.toFixed(1)}%</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};


// 6. Main Dashboard Component that combines all charts
const EnhancedForecastDashboard = ({ backendUrl }) => {
  const [activeTab, setActiveTab] = useState('forecast-vs-actual');

  const tabs = [
    { id: 'forecast-vs-actual', label: 'Forecast vs Actual', component: ForecastVsActualChart },
    { id: 'category-forecast', label: 'Category Forecast', component: ForecastByCategoryChart },
    { id: 'error-metrics', label: 'Error Metrics', component: RollingErrorMetrics },
    { id: 'accuracy-table', label: 'Accuracy Table', component: ForecastAccuracyTable },
  ];

  const ActiveComponent = tabs.find(tab => tab.id === activeTab)?.component;

  return (
    <div className="enhanced-dashboard">
      <div className="dashboard-tabs">
        {tabs.map(tab => (
          <button
            key={tab.id}
            className={`tab-button ${activeTab === tab.id ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>
      
      <div className="dashboard-content">
        {ActiveComponent && <ActiveComponent backendUrl={backendUrl} />}
      </div>
    </div>
  );
};


const App = () => {
  const [forecastData, setForecastData] = useState(null);
  const [historicalData, setHistoricalData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [modelStatus, setModelStatus] = useState('loading');
  const [modelParams, setModelParams] = useState({
    days: 30,
    startDate: new Date().toISOString().split('T')[0]
  });
  // Scenario state
  const [scenario, setScenario] = useState({
    temperature: 1.0,
    inflation: 1.0,
    discount: 1.0,
    price: 1.0
  });
  const [scenarioLoading, setScenarioLoading] = useState(false);
  const BACKEND_URL = 'http://localhost:8000';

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
    setLoading(false);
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
  }, []);

  useEffect(() => {
    if (modelStatus === 'loaded') {
      loadDataFromBackend();
    }
  }, [modelParams]);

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
        {/* Scenario Panel above forecast chart */}
        <ScenarioPanel
          onRunScenario={async ({ scenario: newScenario }) => {
            setScenarioLoading(true);
            setScenario(newScenario);
            setError(null);
            try {
              // Call backend scenario forecast endpoint
              const response = await fetch(`${BACKEND_URL}/api/scenario-forecast`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                  forecast_days: modelParams.days,
                  start_date: modelParams.startDate,
                  scenario: newScenario
                })
              });
              if (!response.ok) {
                throw new Error('Backend scenario forecast failed');
              }
              const result = await response.json();
              setForecastData({
                labels: result.labels.map(formatDateForDisplay),
                values: result.values,
                confidence_upper: result.confidence_upper || null,
                confidence_lower: result.confidence_lower || null,
                model_metrics: {
                  feature_count: result.feature_count || 0,
                  features_used: result.features_used || []
                }
              });
              setModelStatus('loaded');
            } catch (err) {
              setError('Scenario forecast failed: ' + err.message);
              setForecastData(generateFallbackData(newScenario));
              setModelStatus('fallback');
            } finally {
              setScenarioLoading(false);
            }
          }}
          loading={scenarioLoading}
        />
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

        {/* MAIN FORECAST CHART */}
        <ForecastChart 
          data={forecastData} 
        />

        {/* ADD ALL THE ADDITIONAL CHARTS HERE */}
        <section className="enhanced-charts-section">
          <h2>📊 Advanced Analytics Dashboard</h2>
          <EnhancedForecastDashboard backendUrl={BACKEND_URL} />
        </section>

        <section className="insights-section">
          <div className="insight-card">
            <h3>📈 Key Insights</h3>
            <ul>
              <li>Peak demand day: {forecastData?.values ? `Day ${forecastData.values.indexOf(Math.max(...forecastData.values)) + 1}` : 'Calculating...'}</li>
              <li>Average daily revenue: ${forecastData?.values ? Math.round(forecastData.values.reduce((sum, val) => sum + val, 0) / forecastData.values.length).toLocaleString() : 'Calculating...'}</li>
            </ul>
          </div>
        </section>
      </main>
    </div>
  );
};
>>>>>>> parent of e2666cd (Update App.js)

export default App;