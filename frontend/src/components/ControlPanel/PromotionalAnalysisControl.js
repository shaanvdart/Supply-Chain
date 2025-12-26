import React, { useState, useEffect } from 'react';
import './PromotionalAnalysisControl.css';

const BACKEND_URL = 'http://localhost:8000';

const PromotionalAnalysisControl = ({ onPromotionalForecast, loading, dataSummary }) => {
  const [params, setParams] = useState({
    region: 'USA',
    skuid: '',
    brand: '',
    channel: '',
    location: '',
    promo_type: '',  // New field for Promo Type
    forecastdays: 30,
    forecastgranularity: 'daily',
    promomodelingapproach: 'separated'
  });

  const [dimensionValues, setDimensionValues] = useState({
    skus: [],
    brands: [],
    channels: [],
    locations: [],
    promoTypes: []  // New state for promo types
  });

  // Load dropdown options from backend
useEffect(() => {
  const loadDimensionValues = async () => {
    try {
      const [skus, channels, locations, promoTypes] = await Promise.all([
        fetch(`${BACKEND_URL}/api/dimension-values/sku?limit=200`)
          .then(r => r.json())
          .catch(() => ({ values: [] })),
        fetch(`${BACKEND_URL}/api/dimension-values/channel?limit=100`)
          .then(r => r.json())
          .catch(() => ({ values: [] })),
        fetch(`${BACKEND_URL}/api/dimension-values/location?limit=100`)
          .then(r => r.json())
          .catch(() => ({ values: [] })),
        fetch(`${BACKEND_URL}/api/dimension-values/promo_type?limit=100`)
          .then(r => r.json())
          .catch(() => ({ values: [] }))
      ]);

      // ⭐ Hardcoded Brand options (since API returns 0)
      const hardcodedBrands = [
        'Huggies',
        'Kleenex',
        'Scott',
        'Kotex',
        'Depend',
        'Poise',
        'Other'
      ];

      // ⭐ Hardcoded Channel options
      const hardcodedChannels = channels.values && channels.values.length > 0 
        ? channels.values 
        : ['E-Commerce', 'Mass Retail', 'Dollar Store', 'Drug Store', 'Club Store'];

      // ⭐ Hardcoded Location options
      const hardcodedLocations = locations.values && locations.values.length > 0 
        ? locations.values 
        : ['New York', 'Los Angeles', 'Chicago', 'Houston', 'Phoenix', 'Philadelphia', 'San Antonio', 'San Diego', 'Dallas', 'San Jose'];

      setDimensionValues({
        skus: skus.values || [],
        brands: hardcodedBrands,  // ⭐ Using hardcoded
        channels: hardcodedChannels,  // ⭐ Using hardcoded if API fails
        locations: hardcodedLocations,  // ⭐ Using hardcoded if API fails
        promoTypes: promoTypes.values || []
      });
    } catch (error) {
      console.error('Error loading dimension values:', error);
      
      // ⭐ Fallback to all hardcoded if everything fails
      setDimensionValues({
        skus: [],
        brands: ['Huggies', 'Kleenex', 'Scott', 'Kotex', 'Depend', 'Poise', 'Other'],
        channels: ['Online', 'Retail', 'Distribution', 'Direct'],
        locations: ['New York', 'Los Angeles', 'Chicago', 'Houston', 'Phoenix', 'Philadelphia', 'San Antonio', 'San Diego', 'Dallas', 'San Jose'],
        promoTypes: ['BOGO', 'Buy 2 Get 1', 'Percentage Off', 'Discount', 'Seasonal Sale']
      });
    }
  };

  loadDimensionValues();
}, []);


  const handleChange = (field, value) => {
    setParams(prev => ({ ...prev, [field]: value }));
  };

  const handleGenerate = () => {
    onPromotionalForecast(params);
  };

  return (
    <div className="control-panel">
      <div className="panel-header">
        <h3 className="panel-title">Promotional Forecast Configuration</h3>
      </div>

      <div className="tab-content">
        <div className="form-grid grid-3">
          {/* Region */}
          <div className="form-group">
            <label className="form-label">Region</label>
            <select
              className="form-select"
              value={params.region}
              onChange={(e) => handleChange('region', e.target.value)}
            >
              <option value="USA">USA</option>
              <option value="China">China</option>
              <option value="Korea">Korea</option>
              <option value="Europe">Europe</option>
            </select>
          </div>

          {/* Brand */}
          <div className="form-group">
            <label className="form-label">Brand</label>
            <select
              className="form-select"
              value={params.brand}
              onChange={(e) => handleChange('brand', e.target.value)}
            >
              <option value="">-- Select Brand --</option>
              {dimensionValues.brands.map((brand) => (
                <option key={brand} value={brand}>
                  {brand}
                </option>
              ))}
            </select>
            <small className="field-note">
              {dimensionValues.brands.length} brands available
            </small>
          </div>

          {/* SKU ID */}
          <div className="form-group">
            <label className="form-label">SKU ID</label>
            <select
              className="form-select"
              value={params.skuid}
              onChange={(e) => handleChange('skuid', e.target.value)}
            >
              <option value="">-- Select SKU --</option>
              {dimensionValues.skus.map((sku) => (
                <option key={sku} value={sku}>
                  {sku}
                </option>
              ))}
            </select>
            <small className="field-note">
              {dimensionValues.skus.length} SKUs available
            </small>
          </div>

          {/* Channel */}
          <div className="form-group">
            <label className="form-label">Channel</label>
            <select
              className="form-select"
              value={params.channel}
              onChange={(e) => handleChange('channel', e.target.value)}
            >
              <option value="">-- Select Channel --</option>
              {dimensionValues.channels.map((channel) => (
                <option key={channel} value={channel}>
                  {channel}
                </option>
              ))}
            </select>
            <small className="field-note">
              {dimensionValues.channels.length} channels available
            </small>
          </div>

          {/* Location */}
          <div className="form-group">
            <label className="form-label">Location</label>
            <select
              className="form-select"
              value={params.location}
              onChange={(e) => handleChange('location', e.target.value)}
            >
              <option value="">-- Select Location --</option>
              {dimensionValues.locations.map((location) => (
                <option key={location} value={location}>
                  {location}
                </option>
              ))}
            </select>
            <small className="field-note">
              {dimensionValues.locations.length} locations available
            </small>
          </div>

          {/* Promo Type - NEW FIELD */}
          <div className="form-group">
            <label className="form-label">Promo Type</label>
            <select
              className="form-select"
              value={params.promo_type}
              onChange={(e) => handleChange('promo_type', e.target.value)}
            >
              <option value="">-- Select Promo Type --</option>
              {dimensionValues.promoTypes.map((promoType) => (
                <option key={promoType} value={promoType}>
                  {promoType}
                </option>
              ))}
            </select>
            <small className="field-note">
              {dimensionValues.promoTypes.length} promo types available
            </small>
          </div>

          {/* Forecast Days */}
          <div className="form-group">
            <label className="form-label">Forecast Days</label>
            <input
              type="number"
              className="form-input"
              value={params.forecastdays}
              onChange={(e) => handleChange('forecastdays', parseInt(e.target.value))}
              min="7"
              max="90"
            />
          </div>

          {/* Forecast Granularity */}
          <div className="form-group">
            <label className="form-label">Forecast Granularity</label>
            <select
              className="form-select"
              value={params.forecastgranularity}
              onChange={(e) => handleChange('forecastgranularity', e.target.value)}
            >
              <option value="daily">Daily</option>
              <option value="weekly">Weekly</option>
              <option value="monthly">Monthly</option>
            </select>
          </div>

          {/* Promo Modeling Approach */}
          <div className="form-group">
            <label className="form-label">Promo Modeling Approach</label>
            <select
              className="form-select"
              value={params.promomodelingapproach}
              onChange={(e) => handleChange('promomodelingapproach', e.target.value)}
            >
              <option value="separated">Separated (Base + Promo)</option>
              <option value="embedded">Embedded (Unified)</option>
              <option value="hybrid">Hybrid</option>
            </select>
          </div>
        </div>

        {/* Generate Button */}
        <div className="form-actions">
          <button
            type="button"
            className="btn btn-primary"
            onClick={handleGenerate}
            disabled={loading}
          >
            {loading ? '⏳ Generating...' : '🚀 Generate Promotional Forecast'}
          </button>
        </div>
      </div>
    </div>
  );
};

export default PromotionalAnalysisControl;
