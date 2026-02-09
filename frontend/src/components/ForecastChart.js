import React, { useState, useEffect } from 'react';
import PropTypes from 'prop-types';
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

const ForecastChart = ({ forecastsData }) => {
  const [highDemandData, setHighDemandData] = useState(null);
  const [monthlyPeakData, setMonthlyPeakData] = useState(null);

  useEffect(() => {
    const fetchChartData = async () => {
      try {
        const highDemandRes = await fetch('http://localhost:8001/api/high-demand-products');
        const highDemandJson = await highDemandRes.json();
        setHighDemandData(highDemandJson);

        const monthlyPeakRes = await fetch('http://localhost:8001/api/monthly-peak-demand');
        const monthlyPeakJson = await monthlyPeakRes.json();
        setMonthlyPeakData(monthlyPeakJson);
      } catch (error) {
        console.error('Error fetching additional chart data:', error);
      }
    };

    fetchChartData();
  }, []);

  if (!forecastsData || forecastsData.length === 0) {
    return (
      <div className="chart-container">
        <h2>Forecast Comparison</h2>
        <p>No forecast data selected for comparison.</p>
      </div>
    );
  }

  const colors = [
    'rgba(255, 99, 132, 1)', // Red
    'rgba(54, 162, 235, 1)', // Blue
    'rgba(255, 206, 86, 1)', // Yellow
    'rgba(75, 192, 192, 1)', // Green
    'rgba(153, 102, 255, 1)', // Purple
    'rgba(255, 159, 64, 1)', // Orange
  ];

  const datasets = forecastsData.map((forecast, index) => {
    const forecastValues = forecast.data.map(item => parseFloat(item.total_forecast));
    const forecastDates = forecast.data.map(item => item.dates);

    // Assuming all forecasts have the same dates for simplicity in labels
    const labels = forecastDates;

    return {
      label: `Version: ${forecast.versionId}`, // Use versionId as label for now
      data: forecastValues,
      borderColor: colors[index % colors.length],
      backgroundColor: colors[index % colors.length].replace('1)', '0.2)'),
      fill: false,
      tension: 0.4,
      pointRadius: 3,
    };
  });

  const forecastChartData = {
    labels: forecastsData[0].data.map(item => item.dates), // Use dates from the first forecast for labels
    datasets: datasets,
  };

  const highDemandChartData = highDemandData && {
    labels: highDemandData.products,
    datasets: [
      {
        label: 'High Demand Products',
        data: highDemandData.demand,
        backgroundColor: 'rgba(255, 99, 132, 0.6)',
        borderColor: 'rgba(255, 99, 132, 1)',
        borderWidth: 1,
      },
    ],
  };

  const monthlyPeakChartData = monthlyPeakData && {
    labels: monthlyPeakData.months,
    datasets: [
      {
        label: 'Monthly Peak Demand',
        data: monthlyPeakData.peak_demand,
        backgroundColor: 'rgba(75, 192, 192, 0.6)',
        borderColor: 'rgba(75, 192, 192, 1)',
        borderWidth: 1,
      },
    ],
  };

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    animation: {
      duration: 1200,
      easing: 'easeOutQuart',
    },
    plugins: {
      legend: {
        position: 'top',
      },
      title: {
        display: true,
        font: {
          size: 18,
        },
      },
    },
    scales: {
      y: {
        beginAtZero: false,
        ticks: {
          callback: (value) => `${value.toLocaleString()}`,
        },
        title: {
          display: true,
          text: 'Total Forecast',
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
    <div>
      <div className="chart-container" style={{ height: '400px' }}>
        <h2>Forecast Comparison Chart</h2>
        <Line data={forecastChartData} options={{ ...options, plugins: { ...options.plugins, title: { ...options.plugins.title, text: 'Forecast Comparison Chart' } } }} />
      </div>
      {highDemandChartData && (
        <div className="chart-container" style={{ height: '400px', marginTop: '20px' }}>
          <h2>High Demand Products</h2>
          <Bar data={highDemandChartData} options={{ ...options, plugins: { ...options.plugins, title: { ...options.plugins.title, text: 'Top 10 High Demand Products' } }, scales: { y: { beginAtZero: true, title: { display: true, text: 'Total Demand' } }, x: { title: { display: true, text: 'Product' } } } }} />
        </div>
      )}
      {monthlyPeakChartData && (
        <div className="chart-container" style={{ height: '400px', marginTop: '20px' }}>
          <h2>Monthly Peak Demand</h2>
          <Line data={monthlyPeakChartData} options={{ ...options, plugins: { ...options.plugins, title: { ...options.plugins.title, text: 'Monthly Peak Product Demand' } }, scales: { y: { beginAtZero: true, title: { display: true, text: 'Peak Order Quantity' } }, x: { title: { display: true, text: 'Month' } } } }} />
        </div>
      )}
    </div>
  );
};

ForecastChart.propTypes = {
  forecastsData: PropTypes.arrayOf(
    PropTypes.shape({
      versionId: PropTypes.string.isRequired,
      data: PropTypes.arrayOf(
        PropTypes.shape({
          dates: PropTypes.string.isRequired,
          total_forecast: PropTypes.string.isRequired,
        })
      ).isRequired,
    })
  ),
};

export default ForecastChart;



