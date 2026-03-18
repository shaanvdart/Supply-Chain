import React, { useState, useEffect } from 'react';
import './DailyForecastControl.css';

const DailyForecastControl = ({ onDailyForecast, loading, dataSummary }) => {
  const deriveForecastDays = (start, end) => {
    const s = new Date(start);
    const e = new Date(end);
    if (isNaN(s.getTime()) || isNaN(e.getTime()) || e < s) {
      throw new Error('End Date must be on or after Start Date.');
    }
    const msPerDay = 24 * 60 * 60 * 1000;
    return Math.round((e - s) / msPerDay) + 1; // inclusive
  };

  const [params, setParams] = useState({
    sku_id: '',
    channel: '',
    location: '',
    start_date: new Date().toISOString().split('T')[0],
    end_date: new Date(Date.now() + 30 * 24 * 60 * 60 * 1000).toISOString().split('T')[0],
    forecast_days: 30,
    granularity_level: 'sku_channel_location'
  });

  const [options, setOptions] = useState({
    skus: [],
    channels: [],
    locations: [],
    customers: []
  });

  useEffect(() => {
    const fetchOptions = async () => {
      try {
        const response = await fetch('http://localhost:8000/api/customer-orders/options');
        if (response.ok) {
          const data = await response.json();
          setOptions(data);
        }
      } catch (error) {
        console.error('Error fetching options:', error);
      }
    };
    fetchOptions();
  }, []);

  const [error, setError] = useState(null);

  const handleChange = (param, value) => {
    setParams(prev => {
      const next = { ...prev, [param]: value };
      if ((param === 'start_date' || param === 'end_date') && next.start_date && next.end_date) {
        try {
          next.forecast_days = deriveForecastDays(next.start_date, next.end_date);
          setError(null);
        } catch (err) {
          setError(err.message);
        }
      }
      return next;
    });
  };

  const handleSubmit = () => {
    try {
      const days = deriveForecastDays(params.start_date, params.end_date);
      const next = { ...params, forecast_days: days };
      setParams(next);
      setError(null);
      onDailyForecast(next);
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="control-panel card">
      <div className="panel-header">
        <h3 className="panel-title">Daily Forecast</h3>
      </div>
      <div className="tab-content">
        <div className="form-grid grid-4">
          <div className="form-group">
            <label className="form-label">SKU ID</label>
            <select
              value={params.sku_id}
              onChange={(e) => handleChange('sku_id', e.target.value)}
              className="form-input"
            >
              <option value="">All SKUs (Optional)</option>
              {options.skus.map(sku => (
                <option key={sku} value={sku}>{sku}</option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Channel</label>
            <select
              value={params.channel}
              onChange={(e) => handleChange('channel', e.target.value)}
              className="form-input"
            >
              <option value="">All Channels (Optional)</option>
              {options.channels.map(ch => (
                <option key={ch} value={ch}>{ch}</option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Location</label>
            <select
              value={params.location}
              onChange={(e) => handleChange('location', e.target.value)}
              className="form-input"
            >
              <option value="">All Locations (Optional)</option>
              {options.locations.map(loc => (
                <option key={loc} value={loc}>{loc}</option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Granularity</label>
            <select
              value={params.granularity_level}
              onChange={(e) => handleChange('granularity_level', e.target.value)}
              className="form-input"
            >
              <option value="sku_channel_location">SKU + Channel + Location</option>
              <option value="sku_channel">SKU + Channel</option>
              <option value="sku">SKU Only</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Start Date</label>
            <input
              type="date"
              value={params.start_date}
              onChange={(e) => handleChange('start_date', e.target.value)}
              className="form-input"
            />
          </div>
          <div className="form-group">
            <label className="form-label">End Date</label>
            <input
              type="date"
              value={params.end_date}
              onChange={(e) => handleChange('end_date', e.target.value)}
              className="form-input"
            />
          </div>
          <div className="form-group">
            <label className="form-label">Forecast Days (derived)</label>
            <input
              type="text"
              value={params.start_date && params.end_date ? params.forecast_days : '—'}
              readOnly
              className="form-input"
            />
          </div>
        </div>
        <div className="form-actions">
          <button
            onClick={handleSubmit}
            className="btn btn-primary"
            disabled={loading}
          >
            {loading ? 'Loading...' : 'Generate Daily Forecast'}
          </button>
          {error && <div className="form-error">{error}</div>}
        </div>
      </div>

    </div>
  );
};

export default DailyForecastControl;
