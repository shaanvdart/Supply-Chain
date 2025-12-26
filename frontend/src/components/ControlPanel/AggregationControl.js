import React, { useState, useEffect } from 'react';
import './AggregationControl.css';

const BACKEND_URL = 'http://localhost:8000';

const AggregationControl = ({ onAggregate, onDrillDown, loading, dataSummary }) => {
  const [params, setParams] = useState({
    level: 'brandday',
    forecastdays: 30,
    skuid: '',
    brand: '',
    location: '',
    channel: '',
    customer: '',
    region: '',
    forecastgranularity: '',
    includepromotional: true,
    includebasedemand: true
  });

  const [dimensionValues, setDimensionValues] = useState({
    skus: [],
    brands: [],
    locations: [],
    channels: [],
    customers: [],
    regions: [],
    forecastGranularities: []
  });

  const [currentLevel, setCurrentLevel] = useState('brandday');
  const [drillOptions, setDrillOptions] = useState([
    { drilldown: [] },
    { drillup: [] }
  ]);
  const [loading_dropdowns, setLoadingDropdowns] = useState(true);
  const [error_message, setErrorMessage] = useState('');

  const aggregationLevels = [
    { value: 'nationalday', label: 'National Level (All Data)' },
    { value: 'brandday', label: 'Brand Level' },
    { value: 'brandlocationday', label: 'Brand-Location Level' },
    { value: 'brandchannelday', label: 'Brand-Channel Level' },
    { value: 'skuday', label: 'SKU Level (Most Detailed)' }
  ];

  // Fetch ALL dropdown values dynamically from API/dataset
  useEffect(() => {
    const loadDimensionValues = async () => {
      setLoadingDropdowns(true);
      setErrorMessage('');
      try {
        const [skus, brands, locations, channels, customers, regions, forecastGranularities] = await Promise.all([
          fetch(`${BACKEND_URL}/api/dimension-values/sku?limit=500`)
            .then(r => r.json())
            .then(data => data.values || [])
            .catch(err => {
              console.error('Error fetching SKUs:', err);
              return [];
            }),
          fetch(`${BACKEND_URL}/api/dimension-values/brand?limit=500`)
            .then(r => r.json())
            .then(data => data.values || [])
            .catch(err => {
              console.error('Error fetching brands:', err);
              return [];
            }),
          fetch(`${BACKEND_URL}/api/dimension-values/location?limit=500`)
            .then(r => r.json())
            .then(data => data.values || [])
            .catch(err => {
              console.error('Error fetching locations:', err);
              return [];
            }),
          fetch(`${BACKEND_URL}/api/dimension-values/channel?limit=500`)
            .then(r => r.json())
            .then(data => data.values || [])
            .catch(err => {
              console.error('Error fetching channels:', err);
              return [];
            }),
          fetch(`${BACKEND_URL}/api/dimension-values/customer?limit=500`)
            .then(r => r.json())
            .then(data => data.values || [])
            .catch(err => {
              console.error('Error fetching customers:', err);
              return [];
            }),
          fetch(`${BACKEND_URL}/api/dimension-values/region?limit=500`)
            .then(r => r.json())
            .then(data => data.values || [])
            .catch(err => {
              console.error('Error fetching regions:', err);
              return [];
            }),
          fetch(`${BACKEND_URL}/api/dimension-values/forecast_granularity?limit=500`)
            .then(r => r.json())
            .then(data => data.values || [])
            .catch(err => {
              console.error('Error fetching forecast granularities:', err);
              return [];
            })
        ]);

        setDimensionValues({
          skus: skus,
          brands: brands,
          locations: locations,
          channels: channels,
          customers: customers,
          regions: regions,
          forecastGranularities: forecastGranularities
        });

        // Set default values from first available option
        setParams(prev => ({
          ...prev,
          region: regions.length > 0 ? regions[0] : '',
          forecastgranularity: forecastGranularities.length > 0 ? forecastGranularities[0] : ''
        }));

        console.log('✅ Loaded all dropdown values from dataset:');
        console.log(`   SKUs: ${skus.length}`);
        console.log(`   Brands: ${brands.length}`);
        console.log(`   Locations: ${locations.length}`);
        console.log(`   Channels: ${channels.length}`);
        console.log(`   Customers: ${customers.length}`);
        console.log(`   Regions: ${regions.length}`);
        console.log(`   Forecast Granularities: ${forecastGranularities.length}`);

      } catch (error) {
        console.error('Error loading dimension values:', error);
        setErrorMessage('Failed to load dropdown values from dataset');
      } finally {
        setLoadingDropdowns(false);
      }
    };

    loadDimensionValues();
  }, []);

  const loadDrillOptions = async () => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/drill-options/${currentLevel}`);
      if (response.ok) {
        const options = await response.json();
        setDrillOptions(options);
      } else {
        setDrillOptions([{ drilldown: [] }, { drillup: [] }]);
      }
    } catch (error) {
      console.error('Error loading drill options:', error);
      setDrillOptions([{ drilldown: [] }, { drillup: [] }]);
    }
  };

  useEffect(() => {
    loadDrillOptions();
  }, [currentLevel]);

  const handleChange = (param, value) => {
    setParams(prev => ({
      ...prev,
      [param]: value
    }));

    if (param === 'level') {
      setCurrentLevel(value);
    }
  };

  const handleAggregate = () => {
    const cleanParams = {
      level: params.level,
      forecastdays: params.forecastdays,
      includepromotional: params.includepromotional,
      includebasedemand: params.includebasedemand
    };

    if (params.skuid) cleanParams.skuid = params.skuid;
    if (params.brand) cleanParams.brand = params.brand;
    if (params.location) cleanParams.location = params.location;
    if (params.channel) cleanParams.channel = params.channel;
    if (params.customer) cleanParams.customer = params.customer;
    if (params.region) cleanParams.region = params.region;
    if (params.forecastgranularity) cleanParams.forecastgranularity = params.forecastgranularity;

    console.log('Sending aggregation request:', cleanParams);
    onAggregate(cleanParams);
  };

  const handleDrill = (direction, targetLevel) => {
    const currentFilters = {};

    if (params.skuid) currentFilters.skuid = params.skuid;
    if (params.brand) currentFilters.brand = params.brand;
    if (params.location) currentFilters.location = params.location;
    if (params.channel) currentFilters.channel = params.channel;
    if (params.customer) currentFilters.customer = params.customer;
    if (params.region) currentFilters.region = params.region;

    const drillRequest = {
      fromlevel: currentLevel,
      tolevel: targetLevel,
      direction: direction,
      currentfilters: currentFilters,
      targetdimension: direction === 'down' ? 'brand' : 'location',
      forecastdays: params.forecastdays
    };

    console.log('Sending drill request:', drillRequest);
    onDrillDown(drillRequest);
    setCurrentLevel(targetLevel);
    setParams(prev => ({
      ...prev,
      level: targetLevel
    }));
  };

  return (
    <div className="control-panel">
      <div className="panel-header">
        <h2 className="panel-title">Multi-Level Aggregation</h2>
        <div className="level-indicator">
          <span>Current Level:</span>
          <span className="current-level">{currentLevel.replace(/-/g, ' ').toUpperCase()}</span>
        </div>
      </div>

      <div className="tab-content">
        {error_message && (
          <div style={{
            padding: '15px',
            marginBottom: '15px',
            backgroundColor: '#fee',
            color: '#c33',
            borderRadius: '4px',
            border: '1px solid #fcc'
          }}>
            ⚠️ {error_message}
          </div>
        )}

        {loading_dropdowns && (
          <div style={{ padding: '20px', textAlign: 'center', color: '#666' }}>
            ⏳ Loading all values from dataset...
          </div>
        )}

        {!loading_dropdowns && (
          <>
            <div className="form-section">
              <div className="section-title">Configure aggregation level and filters for hierarchical forecast analysis</div>
            </div>

            <div className="form-section">
              <h3 className="section-title">AGGREGATION LEVEL</h3>
              <div className="form-group">
                <select
                  className="form-input"
                  value={params.level}
                  onChange={(e) => handleChange('level', e.target.value)}
                  disabled={loading}
                >
                  {aggregationLevels.map((level) => (
                    <option key={level.value} value={level.value}>
                      {level.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="form-section">
              <h3 className="section-title">DIMENSION FILTERS</h3>
              <div className="form-grid grid-3">
                {/* Region - From Dataset */}
                <div className="form-group">
                  <label className="form-label">Region ({dimensionValues.regions.length} available)</label>
                  <select
                    className="form-input"
                    value={params.region}
                    onChange={(e) => handleChange('region', e.target.value)}
                    disabled={loading}
                  >
                    <option value="">-- All Regions --</option>
                    {dimensionValues.regions.map((region) => (
                      <option key={region} value={region}>
                        {region}
                      </option>
                    ))}
                  </select>
                </div>

                {/* SKU ID - From Dataset */}
                <div className="form-group">
                  <label className="form-label">SKU ID ({dimensionValues.skus.length} available)</label>
                  <select
                    className="form-input"
                    value={params.skuid}
                    onChange={(e) => handleChange('skuid', e.target.value)}
                    disabled={loading}
                  >
                    <option value="">-- All SKUs --</option>
                    {dimensionValues.skus.map((sku) => (
                      <option key={sku} value={sku}>
                        {sku}
                      </option>
                    ))}
                  </select>
                </div>

                {/* Brand - From Dataset */}
                <div className="form-group">
                  <label className="form-label">Brand ({dimensionValues.brands.length} available)</label>
                  <select
                    className="form-input"
                    value={params.brand}
                    onChange={(e) => handleChange('brand', e.target.value)}
                    disabled={loading}
                  >
                    <option value="">-- All Brands --</option>
                    {dimensionValues.brands.map((brand) => (
                      <option key={brand} value={brand}>
                        {brand}
                      </option>
                    ))}
                  </select>
                </div>

                {/* Location - From Dataset */}
                <div className="form-group">
                  <label className="form-label">Location ({dimensionValues.locations.length} available)</label>
                  <select
                    className="form-input"
                    value={params.location}
                    onChange={(e) => handleChange('location', e.target.value)}
                    disabled={loading}
                  >
                    <option value="">-- All Locations --</option>
                    {dimensionValues.locations.map((location) => (
                      <option key={location} value={location}>
                        {location}
                      </option>
                    ))}
                  </select>
                </div>

                {/* Channel - From Dataset */}
                <div className="form-group">
                  <label className="form-label">Channel ({dimensionValues.channels.length} available)</label>
                  <select
                    className="form-input"
                    value={params.channel}
                    onChange={(e) => handleChange('channel', e.target.value)}
                    disabled={loading}
                  >
                    <option value="">-- All Channels --</option>
                    {dimensionValues.channels.map((channel) => (
                      <option key={channel} value={channel}>
                        {channel}
                      </option>
                    ))}
                  </select>
                </div>

                {/* Customer - From Dataset */}
                <div className="form-group">
                  <label className="form-label">Customer ({dimensionValues.customers.length} available)</label>
                  <select
                    className="form-input"
                    value={params.customer}
                    onChange={(e) => handleChange('customer', e.target.value)}
                    disabled={loading}
                  >
                    <option value="">-- All Customers --</option>
                    {dimensionValues.customers.map((customer) => (
                      <option key={customer} value={customer}>
                        {customer}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            </div>

            <div className="form-section">
              <h3 className="section-title">FORECAST OPTIONS</h3>
              <div className="form-grid grid-2">
                {/* Forecast Granularity - From Dataset */}
                <div className="form-group">
                  <label className="form-label">Forecast Granularity ({dimensionValues.forecastGranularities.length} available)</label>
                  <select
                    className="form-input"
                    value={params.forecastgranularity}
                    onChange={(e) => handleChange('forecastgranularity', e.target.value)}
                    disabled={loading}
                  >
                    <option value="">-- Select Granularity --</option>
                    {dimensionValues.forecastGranularities.map((granularity) => (
                      <option key={granularity} value={granularity}>
                        {granularity}
                      </option>
                    ))}
                  </select>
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
                    max="365"
                    disabled={loading}
                  />
                </div>
              </div>
            </div>

            <div className="form-section">
              <h3 className="section-title">DATA OPTIONS</h3>
              <div className="form-grid grid-2">
                {/* Include Promotional */}
                <div className="form-group">
                  <label className="form-label">
                    <input
                      type="checkbox"
                      checked={params.includepromotional}
                      onChange={(e) => handleChange('includepromotional', e.target.checked)}
                      disabled={loading}
                    />
                    {' '}Include Promotional Data
                  </label>
                </div>

                {/* Include Base Demand */}
                <div className="form-group">
                  <label className="form-label">
                    <input
                      type="checkbox"
                      checked={params.includebasedemand}
                      onChange={(e) => handleChange('includebasedemand', e.target.checked)}
                      disabled={loading}
                    />
                    {' '}Include Base Demand
                  </label>
                </div>
              </div>
            </div>

            <div className="form-section">
              <h3 className="section-title">ACTIONS</h3>
              <div className="form-grid grid-2">
                {/* Generate Aggregated Forecast */}
                <button
                  className="btn btn-primary"
                  onClick={handleAggregate}
                  disabled={loading}
                >
                  {loading ? '⏳ Generating...' : '🚀 Generate Aggregated Forecast'}
                </button>

                {/* Drill Down Options */}
                {drillOptions[0] && drillOptions[0].drilldown && drillOptions[0].drilldown.length > 0 && (
                  <div className="form-group">
                    <label className="form-label">Drill Down To:</label>
                    <select
                      className="form-input"
                      onChange={(e) => handleDrill('down', e.target.value)}
                      defaultValue=""
                      disabled={loading}
                    >
                      <option value="">-- Select Level --</option>
                      {drillOptions[0].drilldown.map((level) => (
                        <option key={level} value={level}>
                          {level.replace(/-/g, ' ').toUpperCase()}
                        </option>
                      ))}
                    </select>
                  </div>
                )}
              </div>

              {/* Drill Up Options */}
              {drillOptions[1] && drillOptions[1].drillup && drillOptions[1].drillup.length > 0 && (
                <div className="form-grid grid-2" style={{ marginTop: '1rem' }}>
                  <div className="form-group">
                    <label className="form-label">Drill Up To:</label>
                    <select
                      className="form-input"
                      onChange={(e) => handleDrill('up', e.target.value)}
                      defaultValue=""
                      disabled={loading}
                    >
                      <option value="">-- Select Level --</option>
                      {drillOptions[1].drillup.map((level) => (
                        <option key={level} value={level}>
                          {level.replace(/-/g, ' ').toUpperCase()}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              )}
            </div>

            <div className="debug-section">
              <details>
                <summary>Debug Information</summary>
                <div className="debug-content">
                  <p><strong>API Base URL:</strong> {BACKEND_URL}</p>
                  <p><strong>SKUs loaded:</strong> {dimensionValues.skus.length}</p>
                  <p><strong>Brands loaded:</strong> {dimensionValues.brands.length}</p>
                  <p><strong>Locations loaded:</strong> {dimensionValues.locations.length}</p>
                  <p><strong>Channels loaded:</strong> {dimensionValues.channels.length}</p>
                  <p><strong>Customers loaded:</strong> {dimensionValues.customers.length}</p>
                  <p><strong>Regions loaded:</strong> {dimensionValues.regions.length}</p>
                  <p><strong>Forecast Granularities loaded:</strong> {dimensionValues.forecastGranularities.length}</p>
                  <p><strong>Current level:</strong> {currentLevel}</p>
                </div>
              </details>
            </div>
          </>
        )}
      </div>
    </div>
  );
};

export default AggregationControl;

