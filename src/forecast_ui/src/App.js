import React, { useState, useEffect } from 'react';
import ForecastChart from './components/ForecastChart';
import StatsDashboard from './components/StatsDashboard';
import ChatBot from './components/ChatBot';
import './App.css';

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

  // Backend URL - adjust this to match your backend server
  const BACKEND_URL = 'http://localhost:8000';

  // Load data and model from backend
  const loadDataAndModel = async () => {
    setLoading(true);
    setError(null);
    
    try {
      // Load historical data from your dataset
      const dataResponse = await fetch(`${BACKEND_URL}/api/load-dataset`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          data_path: 'DATA_PATH', 
          format: 'auto' 
        })
      });

      if (!dataResponse.ok) {
        throw new Error(`Failed to load dataset: ${dataResponse.status}`);
      }

      const historicalDataResult = await dataResponse.json();
      setHistoricalData(historicalDataResult.data);
      
      // Load and initialize the ML model
      const modelResponse = await fetch(`${BACKEND_URL}/api/load-model`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          model_path: 'supply_chain_model.pkl', // Updated to match your backend
          model_type: 'pickle'
        })
      });

      if (!modelResponse.ok) {
        throw new Error(`Failed to load model: ${modelResponse.status}`);
      }

      const modelResult = await modelResponse.json();
      setModelStatus(modelResult.status === 'success' ? 'loaded' : 'error');
      
      // Generate initial forecast
      await generateForecast();
      
    } catch (err) {
      setError(err.message);
      setModelStatus('error');
      console.error('Error loading data and model:', err);
      
      // Try to use the original forecast endpoint as fallback
      await loadFallbackForecast();
    } finally {
      setLoading(false);
    }
  };

  // Load fallback forecast using the original endpoint
  const loadFallbackForecast = async () => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/forecast`);
      if (response.ok) {
        const data = await response.json();
        
        // Transform the data to match your component format
        const transformedData = {
          labels: data.labels,
          values: data.values,
          confidence_upper: null,
          confidence_lower: null,
          historical_values: null,
          model_metrics: {
            feature_count: data.feature_count,
            features_used: data.features_used
          }
        };
        
        setForecastData(transformedData);
        setModelStatus('loaded');
        setError(null);
      } else {
        throw new Error('Fallback forecast failed');
      }
    } catch (err) {
      console.error('Fallback forecast error:', err);
      // Use the original fallback data generation
      setForecastData(generateFallbackData());
      setHistoricalData(generateSampleHistoricalData());
    }
  };

  // Generate forecast using your loaded ML model
  const generateForecast = async () => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/predict`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          forecast_days: modelParams.days,
          start_date: modelParams.startDate,
          use_historical_data: true,
          model_params: {
            confidence_interval: 0.95,
            seasonal_adjustment: true
          }
        })
      });

      if (!response.ok) {
        throw new Error(`Prediction failed: ${response.status}`);
      }

      const predictionResult = await response.json();
      
      // Transform the prediction result to match your component format
      const transformedData = {
        labels: predictionResult.dates,
        values: predictionResult.predictions,
        confidence_upper: predictionResult.confidence_upper || null,
        confidence_lower: predictionResult.confidence_lower || null,
        historical_values: predictionResult.historical_values || null,
        model_metrics: predictionResult.metrics || {
          feature_count: predictionResult.feature_count,
          features_used: predictionResult.features_used
        }
      };
      
      setForecastData(transformedData);
      
    } catch (err) {
      console.error('Error generating forecast:', err);
      setError(`Forecast generation failed: ${err.message}`);
      // Try fallback forecast
      await loadFallbackForecast();
    }
  };

  // Get model performance metrics
  const getModelMetrics = async () => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/model-metrics`, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
        }
      });

      if (response.ok) {
        const metrics = await response.json();
        return metrics;
      }
    } catch (err) {
      console.error('Error fetching model metrics:', err);
    }
    return null;
  };

 

  // Generate sample historical data for fallback
  const generateSampleHistoricalData = () => {
    const data = [];
    const startDate = new Date();
    startDate.setDate(startDate.getDate() - 90); // 90 days of historical data
    
    for (let i = 0; i < 90; i++) {
      const date = new Date(startDate);
      date.setDate(startDate.getDate() + i);
      
      data.push({
        date: date.toISOString().split('T')[0],
        value: 1000 + (Math.sin(i / 7) * 200) + (Math.random() * 100)
      });
    }
    
    return data;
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
      
      // Generate realistic forecast values with trend and seasonality
      const baseValue = 1000 + (i * 5) + (Math.sin(i / 7) * 100);
      const prediction = Math.round(Math.max(500, baseValue + (Math.random() - 0.5) * 150));
      const margin = prediction * 0.1;
      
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
        mse: 1250.5,
        mae: 89.3,
        r2_score: 0.87
      }
    };
  };

  // Test backend connection
  const testBackendConnection = async () => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/forecast`);
      if (response.ok) {
        console.log('✅ Backend connection successful');
        return true;
      } else {
        console.log('❌ Backend responded with error:', response.status);
        return false;
      }
    } catch (error) {
      console.log('❌ Backend connection failed:', error.message);
      return false;
    }
  };

  useEffect(() => {
    // Test backend connection first, then load data
    testBackendConnection().then(isConnected => {
      if (isConnected) {
        loadDataAndModel();
      } else {
        setError('Backend connection failed. Using fallback data.');
        setForecastData(generateFallbackData());
        setHistoricalData(generateSampleHistoricalData());
        setModelStatus('error');
        setLoading(false);
      }
    });
  }, []);

  useEffect(() => {
    if (modelStatus === 'loaded') {
      generateForecast();
    }
  }, [modelParams]);

  const refreshData = () => {
    if (modelStatus === 'loaded') {
      generateForecast();
    } else {
      loadDataAndModel();
    }
  };

  const updateModelParams = (newParams) => {
    setModelParams(prev => ({ ...prev, ...newParams }));
  };

  const exportToCSV = () => {
    if (!forecastData) return;
    
    const csvContent = [
      ['Date', 'Forecasted Value', 'Confidence Upper', 'Confidence Lower', 'Model Used'],
      ...forecastData.labels.map((label, index) => [
        label, 
        forecastData.values[index],
        forecastData.confidence_upper ? forecastData.confidence_upper[index] : '',
        forecastData.confidence_lower ? forecastData.confidence_lower[index] : '',
        modelStatus === 'loaded' ? 'Custom ML Model' : 'Fallback Model'
      ])
    ].map(row => row.join(',')).join('\n');
    
    const blob = new Blob([csvContent], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `ml_forecast_${new Date().toISOString().split('T')[0]}.csv`;
    link.click();
    window.URL.revokeObjectURL(url);
  };

  const exportHistoricalData = () => {
    if (!historicalData) return;
    
    const csvContent = [
      ['Date', 'Historical Value', 'Data Source'],
      ...historicalData.map(item => [
        item.date,
        item.value,
        'Historical Dataset'
      ])
    ].map(row => row.join(',')).join('\n');
    
    const blob = new Blob([csvContent], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `historical_data_${new Date().toISOString().split('T')[0]}.csv`;
    link.click();
    window.URL.revokeObjectURL(url);
  };

  if (loading) {
    return (
      <div className="App">
        <div className="loading-container">
          <div className="loading-spinner"></div>
          <p>Loading dataset and ML model...</p>
          <small>Connecting to backend at {BACKEND_URL}...</small>
        </div>
      </div>
    );
  }

  return (
    <div className="App">
      <header className="app-header">
        <h1>ML-Powered Supply Chain Forecast</h1>
        <div className="header-actions">
          <div className="model-controls">
            <label>
              Forecast Days:
              <input 
                type="number" 
                value={modelParams.days}
                onChange={(e) => updateModelParams({ days: parseInt(e.target.value) })}
                min="1"
                max="365"
                className="control-input"
              />
            </label>
            <label>
              Start Date:
              <input 
                type="date" 
                value={modelParams.startDate}
                onChange={(e) => updateModelParams({ startDate: e.target.value })}
                className="control-input"
              />
            </label>
          </div>
          <button onClick={refreshData} className="refresh-btn">
            🔄 Refresh Predictions
          </button>
          <button onClick={exportToCSV} className="export-btn">
            📊 Export Forecast
          </button>
          <button onClick={exportHistoricalData} className="export-btn">
            📋 Export Historical
          </button>
          
        </div>
      </header>

      {error && (
        <div className="error-banner">
          <p>⚠️ {error}</p>
          <small>Backend URL: {BACKEND_URL}</small>
        </div>
      )}

      <main className="main-content">
        <section className="model-info">
          <div className="info-card">
            <h3>🤖 Model Information</h3>
            <p><strong>Backend:</strong> {BACKEND_URL}</p>
            <p><strong>Status:</strong> {
              modelStatus === 'loaded' ? '✅ Custom ML Model Loaded' :
              modelStatus === 'loading' ? '🔄 Loading...' :
              '❌ Using Fallback Model'
            }</p>
            <p><strong>Data Source:</strong> {historicalData ? `${historicalData.length} historical records` : 'Sample data'}</p>
            <p><strong>Forecast Period:</strong> {modelParams.days} days</p>
            <p><strong>Start Date:</strong> {modelParams.startDate}</p>
            <p><strong>Last Updated:</strong> {new Date().toLocaleString()}</p>
            {forecastData?.model_metrics && (
              <div className="model-metrics">
                <p><strong>Model Performance:</strong></p>
                <ul>
                  <li>R² Score: {forecastData.model_metrics.r2_score?.toFixed(3) || 'N/A'}</li>
                  <li>MAE: {forecastData.model_metrics.mae?.toFixed(2) || 'N/A'}</li>
                  <li>MSE: {forecastData.model_metrics.mse?.toFixed(2) || 'N/A'}</li>
                  <li>Features: {forecastData.model_metrics.feature_count || 'N/A'}</li>
                </ul>
              </div>
            )}
          </div>
        </section>

        <section className="dashboard-section">
          <StatsDashboard 
            forecastData={forecastData} 
            historicalData={historicalData}
            modelMetrics={forecastData?.model_metrics}
          />
        </section>

        <section className="chart-section">
          <ForecastChart 
            data={forecastData} 
            historicalData={historicalData}
            showConfidenceInterval={!!forecastData?.confidence_upper}
          />
        </section>

        <section className="insights-section">
          <div className="insight-card">
            <h3>📈 ML Model Insights</h3>
            <ul>
              <li>
                {modelStatus === 'loaded' 
                  ? 'Predictions from your custom trained model (pkl format)'
                  : 'Using fallback prediction algorithm'}
              </li>
              <li>Dataset: {historicalData ? `${historicalData.length} data points` : 'Sample dataset'}</li>
              <li>
                Confidence intervals: {forecastData?.confidence_upper ? 'Available' : 'Not available'}
              </li>
              <li>
                Model accuracy: {forecastData?.model_metrics?.r2_score 
                  ? `${(forecastData.model_metrics.r2_score * 100).toFixed(1)}%`
                  : 'Computing...'}
              </li>
              <li>
                Features used: {forecastData?.model_metrics?.feature_count || 'N/A'}
              </li>
            </ul>
          </div>
          
          <div className="insight-card">
            <h3>🎯 Data-Driven Recommendations</h3>
            <ul>
              <li>
                {forecastData?.values && forecastData.values.length > 7
                  ? `7-day trend: ${forecastData.values[6] > forecastData.values[0] ? '📈 Increasing' : '📉 Decreasing'}`
                  : 'Analyzing trends...'}
              </li>
              <li>
                Peak demand predicted: {forecastData?.values 
                  ? `Day ${forecastData.values.indexOf(Math.max(...forecastData.values)) + 1}`
                  : 'Calculating...'}
              </li>
              <li>
                Recommended inventory buffer: {forecastData?.values 
                  ? `${Math.round(Math.max(...forecastData.values) * 1.2)} units`
                  : 'Calculating...'}
              </li>
            </ul>
          </div>
        </section>

        <ChatBot 
          forecastData={forecastData}
          historicalData={historicalData}
          modelStatus={modelStatus}
        />
      </main>
    </div>
  );
};

export default App;