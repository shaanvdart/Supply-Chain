import { useState, useEffect } from 'react';

const BACKEND_URL = 'http://localhost:8000';

/**
 * Custom hook to fetch dimension values dynamically from API/dataset
 * Provides consistent dropdown values across all components
 * 
 * Usage:
 * const { dimensionValues, loading, error } = useDimensionValues(['sku', 'brand', 'channel', 'location']);
 */
export const useDimensionValues = (dimensions = []) => {
  const [dimensionValues, setDimensionValues] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!dimensions || dimensions.length === 0) {
      setLoading(false);
      return;
    }

    const loadDimensionValues = async () => {
      setLoading(true);
      setError(null);

      try {
        // Create fetch promises for all requested dimensions
        const fetchPromises = dimensions.map(dimension =>
          fetch(`${BACKEND_URL}/api/dimension-values/${dimension}?limit=500`)
            .then(r => r.json())
            .then(data => ({
              [dimension]: data.values || []
            }))
            .catch(err => {
              console.error(`Error fetching ${dimension}:`, err);
              return { [dimension]: [] };
            })
        );

        // Execute all fetches in parallel
        const results = await Promise.all(fetchPromises);

        // Merge all results into single object
        const merged = results.reduce((acc, curr) => ({
          ...acc,
          ...curr
        }), {});

        setDimensionValues(merged);

        // Log loaded values
        console.log('✅ Loaded dimension values from dataset:');
        Object.entries(merged).forEach(([key, values]) => {
          console.log(`   ${key}: ${values.length} values`);
        });

      } catch (err) {
        console.error('Error loading dimension values:', err);
        setError(`Failed to load dropdown values: ${err.message}`);
      } finally {
        setLoading(false);
      }
    };

    loadDimensionValues();
  }, [dimensions.join(',')]); // Re-run when dimensions array changes

  return {
    dimensionValues,
    loading,
    error
  };
};

export default useDimensionValues;
