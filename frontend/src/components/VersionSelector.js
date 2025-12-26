
import React, { useState, useEffect } from 'react';
import './VersionSelector.css';

const BACKEND_URL = 'http://localhost:8000';

const VersionSelector = ({ onSelectionChange }) => {
  const [versions, setVersions] = useState([]);
  const [selectedVersions, setSelectedVersions] = useState([]);
  const [error, setError] = useState(null);
  const [isLoading, setIsLoading] = useState(false);

  const fetchVersions = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await fetch(`${BACKEND_URL}/api/forecast-versions`);
      if (!response.ok) {
        throw new Error('Failed to fetch forecast versions');
      }
      const data = await response.json();
      setVersions(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchVersions();
  }, []);

  const handleVersionChange = (event) => {
    const versionId = event.target.value;
    const isChecked = event.target.checked;

    let newSelectedVersions;
    if (isChecked) {
      newSelectedVersions = [...selectedVersions, versionId];
    } else {
      newSelectedVersions = selectedVersions.filter((id) => id !== versionId);
    }

    setSelectedVersions(newSelectedVersions);
    onSelectionChange(newSelectedVersions);
  };

  return (
    <div className="version-selector">
      <h3>Compare Forecast Versions</h3>
      {isLoading && <p>Loading versions...</p>}
      {error && <p className="error">Error: {error}</p>}
      <div className="version-list">
        {versions.map((version) => (
          <div key={version.version_id} className="version-item">
            <input
              type="checkbox"
              id={version.version_id}
              value={version.version_id}
              checked={selectedVersions.includes(version.version_id)}
              onChange={handleVersionChange}
            />
            <label htmlFor={version.version_id}>
              <span className="version-name">{version.name}</span>
              <span className="version-date">
                {new Date(version.created_at).toLocaleString()}
              </span>
            </label>
          </div>
        ))}
      </div>
      <button onClick={fetchVersions} disabled={isLoading}>
        Refresh Versions
      </button>
    </div>
  );
};

export default VersionSelector;
