import React, { useState } from 'react';
import useDimensionValues from '../../hooks/useDimensionValues';
import './DailyForecastControl.css';

const BACKEND_URL = 'http://localhost:8000';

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
    skuid: '',
    channel: '',
    location: '',
    startdate: new Date().toISOString().split('T')[0],
    enddate: new Date(Date.now() + 30 * 24 * 60 * 60 * 1000).toISOString().split('T')[0],
    forecastdays: 30,
    aggregation_levels: ['sku']
  });

  const [error, setError] = useState(null);

  // Hardcoded granularity options for dashboard usage (SKU, Channel, Location based)
  const granularityOptions = [
    { label: 'SKU', value: 'sku' },
    { label: 'SKU + Channel', value: 'sku_channel' },
    { label: 'SKU + Channel + Location', value: 'sku_channel_location' }
  ];

  // Fetch dimension values for SKU/Channel/Location (not time frequencies)
  const {
    dimensionValues,
    loading: loading_dropdowns,
    error: api_error
  } = useDimensionValues(['sku', 'channel', 'location']);

  const handleChange = (param, value) => {
    setParams(prev => {
      const next = { ...prev, [param]: value };
      if (param === 'aggregation_levels') {
        // Store as array because backend expects a list
        next.aggregation_levels = [value];
      }
      if (param === 'startdate' || param === 'enddate') {
        next.startdate = next.startdate;
        next.enddate = next.enddate;
        try {
          next.forecastdays = deriveForecastDays(next.startdate, next.enddate);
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
      const days = deriveForecastDays(params.startdate, params.enddate);
      const next = { ...params, forecastdays: days };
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
        {api_error && (
          <div style={{
            padding: '15px',
            marginBottom: '15px',
            backgroundColor: '#fee',
            color: '#c33',
            borderRadius: '4px',
            border: '1px solid #fcc'
          }}>
            ⚠️ {api_error}
          </div>
        )}

        {loading_dropdowns && (
          <div style={{ padding: '20px', textAlign: 'center', color: '#666' }}>
            ⏳ Loading dropdown values...
          </div>
        )}

        {!loading_dropdowns && (
          <>
            <div className="form-grid grid-4">
              {/* SKU ID - From Dataset */}
              <div className="form-group">
                <label className="form-label">SKU ID ({dimensionValues.sku?.length || 0} available)</label>
                <select
                  value={params.skuid}
                  onChange={(e) => handleChange('skuid', e.target.value)}
                  className="form-input"
                  placeholder="Optional"
                  disabled={loading}
                >
                  <option value="">-- Select SKU --</option>
                  {(dimensionValues.sku || []).map(sku => (
                    <option key={sku} value={sku}>{sku}</option>
                  ))}
                </select>
              </div>

              {/* Channel - From Dataset */}
              <div className="form-group">
                <label className="form-label">Channel ({dimensionValues.channel?.length || 0} available)</label>
                <select
                  value={params.channel}
                  onChange={(e) => handleChange('channel', e.target.value)}
                  className="form-input"
                  placeholder="Optional"
                  disabled={loading}
                >
                  <option value="">-- Select Channel --</option>
                  {(dimensionValues.channel || []).map(channel => (
                    <option key={channel} value={channel}>{channel}</option>
                  ))}
                </select>
              </div>

              {/* Location - From Dataset */}
              <div className="form-group">
                <label className="form-label">Location ({dimensionValues.location?.length || 0} available)</label>
                <select
                  value={params.location}
                  onChange={(e) => handleChange('location', e.target.value)}
                  className="form-input"
                  placeholder="Optional"
                  disabled={loading}
                >
                  <option value="">-- Select Location --</option>
                  {(dimensionValues.location || []).map(location => (
                    <option key={location} value={location}>{location}</option>
                  ))}
                </select>
              </div>

              {/* Granularity - SKU-Based Aggregation Options */}
              <div className="form-group">
                <label className="form-label">Granularity (SKU-based)</label>
                <select
                  value={params.aggregation_levels?.[0] || ''}
                  onChange={(e) => handleChange('aggregation_levels', e.target.value)}
                  className="form-input"
                  disabled={loading}
                >
                  <option value="">-- Select Granularity --</option>
                  {granularityOptions.map(opt => (
                    <option key={opt.value} value={opt.value}>{opt.label}</option>
                  ))}
                </select>
              </div>
            </div>

            <div className="form-grid grid-3">
              {/* Start Date */}
              <div className="form-group">
                <label className="form-label">Start Date</label>
                <input
                  type="date"
                  value={params.startdate}
                  onChange={(e) => handleChange('startdate', e.target.value)}
                  className="form-input"
                  disabled={loading}
                />
              </div>

              {/* End Date */}
              <div className="form-group">
                <label className="form-label">End Date</label>
                <input
                  type="date"
                  value={params.enddate}
                  onChange={(e) => handleChange('enddate', e.target.value)}
                  className="form-input"
                  disabled={loading}
                />
              </div>

              {/* Forecast Days (Derived) */}
              <div className="form-group">
                <label className="form-label">Forecast Days (Derived)</label>
                <input
                  type="text"
                  value={params.startdate && params.enddate ? params.forecastdays : ''}
                  readOnly
                  className="form-input"
                  style={{ backgroundColor: '#f9fafb' }}
                />
              </div>
            </div>

            <div className="form-actions">
              <button
                onClick={handleSubmit}
                className="btn btn-primary"
                disabled={loading}
              >
                {loading ? '⏳ Loading...' : '🚀 Generate Daily Forecast'}
              </button>
              {error && <div className="form-error">{error}</div>}
            </div>
          </>
        )}
      </div>
    </div>
  );
};

export default DailyForecastControl;
