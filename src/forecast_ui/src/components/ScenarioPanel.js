import React, { useState } from 'react';
import PropTypes from 'prop-types';
import './ScenarioPanel.css';

const DEFAULT_SCENARIO = {
  order_qty: 1.0,
  revenue: 1.0,
  temperature: 1.0,
  price: 1.0,
  discount: 1.0,
  promotion: 1.0,
  inflation: 1.0,
};

const ScenarioPanel = ({ onRunScenario, loading }) => {
  const [scenario, setScenario] = useState(DEFAULT_SCENARIO);
  
  const [error, setError] = useState(null);

  const handleChange = (key, value) => {
    setScenario((prev) => ({ ...prev, [key]: isNaN(value) ? 0 : value }));
  };

  const handleRunScenario = async (e) => {
    e.preventDefault();
    setError(null);
    
    try {
      await onRunScenario({ scenario });
    } catch (err) {
      setError('Scenario forecast failed: ' + err.message);
    }
  };

  return (
    <div className="scenario-panel">
      <h3>🔎 Scenario Simulation</h3>
      <form onSubmit={handleRunScenario} className="scenario-form">
        <div className="scenario-fields">
          <label>
            Order Quantity Multiplier
            <input
              type="number"
              step="0.01"
              min="0"
              value={scenario.order_qty}
              onChange={e => handleChange('order_qty', parseFloat(e.target.value))}
              disabled={loading}
            />
          </label>
          <label>
            Revenue Multiplier
            <input
              type="number"
              step="0.01"
              min="0"
              value={scenario.revenue}
              onChange={e => handleChange('revenue', parseFloat(e.target.value))}
              disabled={loading}
            />
          </label>
          <label>
            Temperature Multiplier
            <input
              type="number"
              step="0.01"
              min="0"
              value={scenario.temperature}
              onChange={e => handleChange('temperature', parseFloat(e.target.value))}
              disabled={loading}
            />
          </label>
          <label>
            Price Multiplier
            <input
              type="number"
              step="0.01"
              min="0"
              value={scenario.price}
              onChange={e => handleChange('price', parseFloat(e.target.value))}
              disabled={loading}
            />
          </label>
          <label>
            Discount Multiplier
            <input
              type="number"
              step="0.01"
              min="0"
              value={scenario.discount}
              onChange={e => handleChange('discount', parseFloat(e.target.value))}
              disabled={loading}
            />
          </label>
          <label>
            Promotion Multiplier
            <input
              type="number"
              step="0.01"
              min="0"
              value={scenario.promotion}
              onChange={e => handleChange('promotion', parseFloat(e.target.value))}
              disabled={loading}
            />
          </label>
          <label>
            Inflation Multiplier
            <input
              type="number"
              step="0.01"
              min="0"
              value={scenario.inflation}
              onChange={e => handleChange('inflation', parseFloat(e.target.value))}
              disabled={loading}
            />
          </label>
          
        </div>
        <button type="submit" className="run-scenario-btn" disabled={loading} aria-busy={loading}>
          {loading ? 'Running...' : 'Run Scenario'}
        </button>
        {error && <div className="scenario-error">{error}</div>}
      </form>
      <div className="scenario-tip">Tip: Set multipliers (e.g., 1.1 for +10%) to simulate changes.</div>
    </div>
  );
};

ScenarioPanel.propTypes = {
  onRunScenario: PropTypes.func.isRequired,
  loading: PropTypes.bool
};

export default ScenarioPanel;
