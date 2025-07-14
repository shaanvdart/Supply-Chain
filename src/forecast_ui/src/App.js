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

const ForecastChart = ({ data}) => {
  if (!data || !data.labels || !data.values || data.labels.length === 0) {
    return (
      <div className="chart-container">
        <h2>Revenue Forecast</h2>
        <p>No data available for chart</p>
      </div>
    );
  }

  const maxIndex = data.values.indexOf(Math.max(...data.values));
  const pointBackgroundColors = data.values.map((_, i) =>
    i === maxIndex ? 'rgba(255, 99, 132, 1)' : 'rgba(75,192,192,1)'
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
        pointRadius: 4,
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

// 2. Forecast by Category Bar Chart Component
const ForecastByCategoryChart = ({ backendUrl }) => {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [params, setParams] = useState({
    category_type: 'product',
    forecast_days: 30,
    limit: 20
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
  if (!data) return <div>No data available</div>;

  const chartData = {
    labels: data.categories,
    datasets: [
      {
        label: 'Total Forecast',
        data: data.total_forecast,
        backgroundColor: 'rgba(59, 130, 246, 0.7)',
        borderColor: 'rgba(59, 130, 246, 1)',
        borderWidth: 1,
      },
      {
        label: 'Historical Average',
        data: data.historical_average,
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
          text: 'Demand'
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
          <label>Limit:</label>
          <input 
            type="number" 
            value={params.limit}
            onChange={(e) => setParams({...params, limit: parseInt(e.target.value)})}
            min="5" max="50"
            className="control-input"
          />
        </div>
        <button onClick={fetchData} className="refresh-btn">Refresh</button>
      </div>
      <div style={{ height: '400px' }}>
        <Bar data={chartData} options={options} />
      </div>
    </div>
  );
};

// 3. Demand Heatmap Component
const DemandHeatmap = ({ backendUrl }) => {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [params, setParams] = useState({
    x_dimension: 'date',
    y_dimension: 'product',
    days_back: 60,
    forecast_days: 30
  });

  const fetchData = async () => {
    setLoading(true);
    try {
      const response = await fetch(`${backendUrl}/api/demand-heatmap?` + 
        new URLSearchParams(params));
      const result = await response.json();
      setData(result);
    } catch (error) {
      console.error('Error fetching demand heatmap:', error);
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchData();
  }, [params]);

  if (loading) return <div className="loading-spinner">Loading demand heatmap...</div>;
  if (!data) return <div>No data available</div>;

  const getHeatmapColor = (value, min, max) => {
    const normalizedValue = (value - min) / (max - min);
    const hue = (1 - normalizedValue) * 240; // Blue to red
    return `hsl(${hue}, 70%, 50%)`;
  };

  const minValue = Math.min(...data.matrix.flat());
  const maxValue = Math.max(...data.matrix.flat());

  return (
    <div className="chart-wrapper">
      <div className="chart-controls">
        <div className="control-group">
          <label>X Dimension:</label>
          <select 
            value={params.x_dimension}
            onChange={(e) => setParams({...params, x_dimension: e.target.value})}
            className="control-input"
          >
            <option value="date">Date</option>
            <option value="day_of_week">Day of Week</option>
            <option value="product">Product</option>
            <option value="city">City</option>
          </select>
        </div>
        <div className="control-group">
          <label>Y Dimension:</label>
          <select 
            value={params.y_dimension}
            onChange={(e) => setParams({...params, y_dimension: e.target.value})}
            className="control-input"
          >
            <option value="product">Product</option>
            <option value="city">City</option>
            <option value="category">Category</option>
            <option value="day_of_week">Day of Week</option>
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
      <div className="heatmap-container">
        <h3>Demand Heatmap: {params.y_dimension} vs {params.x_dimension}</h3>
        <div className="heatmap-grid" style={{
          display: 'grid',
          gridTemplateColumns: `repeat(${data.x_labels.length}, 1fr)`,
          gap: '1px',
          backgroundColor: '#f0f0f0',
          padding: '10px'
        }}>
          {data.matrix.map((row, i) => 
            row.map((value, j) => (
              <div 
                key={`${i}-${j}`}
                className="heatmap-cell"
                style={{
                  backgroundColor: getHeatmapColor(value, minValue, maxValue),
                  padding: '4px',
                  textAlign: 'center',
                  fontSize: '10px',
                  color: value > (minValue + maxValue) / 2 ? 'white' : 'black',
                  minHeight: '20px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center'
                }}
                title={`${data.y_labels[i]} - ${data.x_labels[j]}: ${value}`}
              >
                {Math.round(value)}
              </div>
            ))
          )}
        </div>
        <div className="heatmap-legend">
          <span>Min: {minValue}</span>
          <span>Max: {maxValue}</span>
        </div>
      </div>
    </div>
  );
};

// 4. Rolling Error Metrics Component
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
  if (!data) return <div>No data available</div>;

  const chartData = {
    labels: data.dates,
    datasets: [
      {
        label: 'MAE',
        data: data.mae,
        borderColor: 'rgba(239, 68, 68, 1)',
        backgroundColor: 'rgba(239, 68, 68, 0.1)',
        fill: false,
        tension: 0.4,
        yAxisID: 'y',
      },
      {
        label: 'RMSE',
        data: data.rmse,
        borderColor: 'rgba(59, 130, 246, 1)',
        backgroundColor: 'rgba(59, 130, 246, 0.1)',
        fill: false,
        tension: 0.4,
        yAxisID: 'y',
      },
      {
        label: 'WAPE (%)',
        data: data.wape,
        borderColor: 'rgba(34, 197, 94, 1)',
        backgroundColor: 'rgba(34, 197, 94, 0.1)',
        fill: false,
        tension: 0.4,
        yAxisID: 'y1',
      },
      {
        label: 'BIAS',
        data: data.bias,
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
      <div style={{ height: '400px' }}>
        <Line data={chartData} options={options} />
      </div>
      {data.summary && (
        <div className="metrics-summary">
          <h4>Summary Statistics:</h4>
          <div className="summary-grid">
            <div className="summary-item">
              <span>Avg MAE:</span>
              <span>{data.summary.mae_mean.toFixed(2)}</span>
            </div>
            <div className="summary-item">
              <span>Avg RMSE:</span>
              <span>{data.summary.rmse_mean.toFixed(2)}</span>
            </div>
            <div className="summary-item">
              <span>Avg WAPE:</span>
              <span>{data.summary.wape_mean.toFixed(2)}%</span>
            </div>
            <div className="summary-item">
              <span>Avg BIAS:</span>
              <span>{data.summary.bias_mean.toFixed(2)}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

// 5. Forecast Accuracy Table Component
const ForecastAccuracyTable = ({ backendUrl }) => {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [params, setParams] = useState({
    groupby: 'daily',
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
  if (!data) return <div>No data available</div>;

  return (
    <div className="table-wrapper">
      <div className="chart-controls">
        <div className="control-group">
          <label>Group By:</label>
          <select 
            value={params.groupby}
            onChange={(e) => setParams({...params, groupby: e.target.value})}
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
      
      <h3>Forecast Accuracy by {params.groupby.charAt(0).toUpperCase() + params.groupby.slice(1)}</h3>
      
      <div className="accuracy-table-container">
        <table className="accuracy-table">
          <thead>
            <tr>
              <th>Period</th>
              <th>Actual Total</th>
              <th>Predicted Total</th>
              <th>Error</th>
              <th>Error %</th>
              <th>MAE</th>
              <th>RMSE</th>
              <th>WAPE</th>
              <th>BIAS</th>
            </tr>
          </thead>
          <tbody>
            {data.periods.map((period, index) => (
              <tr key={index}>
                <td>{period.period}</td>
                <td>{period.actual_total.toFixed(0)}</td>
                <td>{period.predicted_total.toFixed(0)}</td>
                <td>{period.error.toFixed(0)}</td>
                <td>{period.error_percent.toFixed(1)}%</td>
                <td>{period.mae.toFixed(2)}</td>
                <td>{period.rmse.toFixed(2)}</td>
                <td>{period.wape.toFixed(2)}</td>
                <td>{period.bias.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      
      {data.summary && (
        <div className="accuracy-summary">
          <h4>Overall Summary:</h4>
          <div className="summary-grid">
            <div className="summary-item">
              <span>Total Actual:</span>
              <span>{data.summary.total_actual.toFixed(0)}</span>
            </div>
            <div className="summary-item">
              <span>Total Predicted:</span>
              <span>{data.summary.total_predicted.toFixed(0)}</span>
            </div>
            <div className="summary-item">
              <span>Overall Error:</span>
              <span>{data.summary.overall_error.toFixed(0)}</span>
            </div>
            <div className="summary-item">
              <span>Overall Error %:</span>
              <span>{data.summary.overall_error_percent.toFixed(1)}%</span>
            </div>
            <div className="summary-item">
              <span>Avg MAE:</span>
              <span>{data.summary.avg_mae.toFixed(2)}</span>
            </div>
            <div className="summary-item">
              <span>Avg RMSE:</span>
              <span>{data.summary.avg_rmse.toFixed(2)}</span>
            </div>
            <div className="summary-item">
              <span>Avg WAPE:</span>
              <span>{data.summary.avg_wape.toFixed(2)}%</span>
            </div>
            <div className="summary-item">
              <span>Avg BIAS:</span>
              <span>{data.summary.avg_bias.toFixed(2)}</span>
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
    { id: 'demand-heatmap', label: 'Demand Heatmap', component: DemandHeatmap },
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

export default App;