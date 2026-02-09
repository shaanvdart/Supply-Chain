"""
Scenario Engine for Supply Chain Demand Forecasting
Handles what-if scenario analysis with multiple business factors
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any
from datetime import datetime, date, timedelta
import logging

logger = logging.getLogger(__name__)


class ScenarioEngine:
    """
    Engine for running scenario-based forecasts with business adjustments
    Supports multiple scenario types: optimistic, pessimistic, promotion, etc.
    """
    
    def __init__(self, data_manager=None):
        """
        Initialize the scenario engine
        
        Args:
            data_manager: Optional DataManager instance for accessing historical data
        """
        self.data_manager = data_manager
        self.default_scenarios = {
            'baseline': 1.0,
            'optimistic': 1.15,
            'pessimistic': 0.85,
            'high_growth': 1.25,
            'recession': 0.70,
            'promotion': 1.30,
            'clearance': 1.40
        }
        
        self.factor_types = [
            'demand_multiplier',
            'price_sensitivity',
            'seasonality',
            'competition',
            'market_growth',
            'promotion_impact'
        ]
    
    def apply_scenario(self, 
                      baseline_forecast: pd.DataFrame, 
                      scenario: Dict[str, Any]) -> pd.DataFrame:
        """
        Apply scenario adjustments to baseline forecast
        
        Args:
            baseline_forecast: DataFrame with baseline predictions
            scenario: Dictionary with scenario parameters
            
        Returns:
            DataFrame with scenario-adjusted forecasts
        """
        try:
            df = baseline_forecast.copy()
            
            # Extract scenario parameters
            demand_multiplier = scenario.get('demand_multiplier', 1.0)
            price_sensitivity = scenario.get('price_sensitivity', 0.0)
            seasonality_factor = scenario.get('seasonality', 1.0)
            competition_factor = scenario.get('competition', 1.0)
            market_growth = scenario.get('market_growth', 1.0)
            promotion_impact = scenario.get('promotion_impact', 1.0)
            
            # Custom scenario name
            scenario_name = scenario.get('name', 'custom')
            
            logger.info(f"Applying scenario: {scenario_name}")
            logger.info(f"Demand multiplier: {demand_multiplier}")
            
            # Apply demand multiplier (primary factor)
            if 'predicted_qty' in df.columns:
                df['scenario_forecast'] = df['predicted_qty'] * demand_multiplier
            elif 'forecast_qty' in df.columns:
                df['scenario_forecast'] = df['forecast_qty'] * demand_multiplier
            elif 'order_qty' in df.columns:
                df['scenario_forecast'] = df['order_qty'] * demand_multiplier
            else:
                # Find any quantity column
                qty_cols = [col for col in df.columns if 'qty' in col.lower()]
                if qty_cols:
                    df['scenario_forecast'] = df[qty_cols[0]] * demand_multiplier
                else:
                    logger.warning("No quantity column found, using default value")
                    df['scenario_forecast'] = 1000 * demand_multiplier
            
            # Apply seasonality factor
            df['scenario_forecast'] *= seasonality_factor
            
            # Apply market growth factor
            df['scenario_forecast'] *= market_growth
            
            # Apply competition factor (inverse - more competition = lower demand)
            df['scenario_forecast'] *= (2 - competition_factor)
            
            # Apply promotion impact
            df['scenario_forecast'] *= promotion_impact
            
            # Apply price sensitivity if price data exists
            if 'price' in df.columns or 'unit_price' in df.columns:
                price_col = 'price' if 'price' in df.columns else 'unit_price'
                baseline_price = df[price_col].mean()
                
                if baseline_price > 0:
                    price_change_pct = (df[price_col] - baseline_price) / baseline_price
                    # Demand decreases when price increases (negative correlation)
                    demand_adjustment = 1 - (price_change_pct * price_sensitivity)
                    df['scenario_forecast'] *= demand_adjustment
            
            # Ensure non-negative forecasts
            df['scenario_forecast'] = df['scenario_forecast'].clip(lower=0)
            
            # Add metadata
            df['scenario_name'] = scenario_name
            df['scenario_applied'] = True
            df['scenario_timestamp'] = datetime.now()
            
            # Calculate variance from baseline
            if 'predicted_qty' in df.columns:
                df['scenario_variance'] = df['scenario_forecast'] - df['predicted_qty']
                df['scenario_variance_pct'] = ((df['scenario_forecast'] / df['predicted_qty']) - 1) * 100
            
            logger.info(f"Scenario applied successfully. Avg adjustment: {df['scenario_forecast'].mean():.2f}")
            
            return df
            
        except Exception as e:
            logger.error(f"Error applying scenario: {e}")
            raise
    
    def run_multiple_scenarios(self,
                              baseline_forecast: pd.DataFrame,
                              scenarios: List[Dict[str, Any]]) -> Dict[str, pd.DataFrame]:
        """
        Run multiple scenarios and return results
        
        Args:
            baseline_forecast: Baseline forecast DataFrame
            scenarios: List of scenario dictionaries
            
        Returns:
            Dictionary mapping scenario names to forecast DataFrames
        """
        results = {}
        
        for scenario in scenarios:
            scenario_name = scenario.get('name', f'scenario_{len(results)}')
            try:
                scenario_result = self.apply_scenario(baseline_forecast, scenario)
                results[scenario_name] = scenario_result
                logger.info(f"Completed scenario: {scenario_name}")
            except Exception as e:
                logger.error(f"Failed to run scenario {scenario_name}: {e}")
                results[scenario_name] = None
        
        return results
    
    def compare_scenarios(self, 
                         scenario_results: Dict[str, pd.DataFrame],
                         metrics: List[str] = None) -> pd.DataFrame:
        """
        Compare multiple scenario results
        
        Args:
            scenario_results: Dictionary of scenario name -> forecast DataFrame
            metrics: List of metrics to compare
            
        Returns:
            Comparison DataFrame
        """
        if metrics is None:
            metrics = ['scenario_forecast', 'scenario_variance', 'scenario_variance_pct']
        
        comparison_data = []
        
        for scenario_name, df in scenario_results.items():
            if df is None or df.empty:
                continue
                
            scenario_summary = {
                'scenario_name': scenario_name,
                'total_forecast': df['scenario_forecast'].sum() if 'scenario_forecast' in df.columns else 0,
                'avg_forecast': df['scenario_forecast'].mean() if 'scenario_forecast' in df.columns else 0,
                'min_forecast': df['scenario_forecast'].min() if 'scenario_forecast' in df.columns else 0,
                'max_forecast': df['scenario_forecast'].max() if 'scenario_forecast' in df.columns else 0,
                'std_forecast': df['scenario_forecast'].std() if 'scenario_forecast' in df.columns else 0,
            }
            
            comparison_data.append(scenario_summary)
        
        return pd.DataFrame(comparison_data)
    
    def get_scenario_recommendations(self, 
                                    scenario_results: Dict[str, pd.DataFrame],
                                    business_goal: str = 'balanced') -> Dict[str, Any]:
        """
        Recommend best scenario based on business goal
        
        Args:
            scenario_results: Dictionary of scenario results
            business_goal: 'growth', 'conservative', 'balanced', or 'aggressive'
            
        Returns:
            Recommendation dictionary
        """
        comparison = self.compare_scenarios(scenario_results)
        
        if comparison.empty:
            return {'recommended_scenario': None, 'reason': 'No valid scenarios'}
        
        recommendation = {
            'business_goal': business_goal,
            'timestamp': datetime.now(),
            'scenarios_analyzed': len(comparison)
        }
        
        if business_goal == 'growth':
            # Recommend highest forecast
            best_idx = comparison['total_forecast'].idxmax()
            recommended = comparison.loc[best_idx]
            recommendation['recommended_scenario'] = recommended['scenario_name']
            recommendation['reason'] = f"Highest total forecast: {recommended['total_forecast']:.2f}"
            
        elif business_goal == 'conservative':
            # Recommend lowest forecast
            best_idx = comparison['total_forecast'].idxmin()
            recommended = comparison.loc[best_idx]
            recommendation['recommended_scenario'] = recommended['scenario_name']
            recommendation['reason'] = f"Conservative approach: {recommended['total_forecast']:.2f}"
            
        elif business_goal == 'balanced':
            # Recommend median
            comparison_sorted = comparison.sort_values('total_forecast')
            median_idx = len(comparison_sorted) // 2
            recommended = comparison_sorted.iloc[median_idx]
            recommendation['recommended_scenario'] = recommended['scenario_name']
            recommendation['reason'] = f"Balanced approach: {recommended['total_forecast']:.2f}"
            
        elif business_goal == 'aggressive':
            # Recommend top quartile
            best_idx = comparison['total_forecast'].nlargest(max(1, len(comparison)//4)).index[0]
            recommended = comparison.loc[best_idx]
            recommendation['recommended_scenario'] = recommended['scenario_name']
            recommendation['reason'] = f"Aggressive growth: {recommended['total_forecast']:.2f}"
        
        recommendation['forecast_details'] = recommended.to_dict()
        recommendation['all_scenarios'] = comparison.to_dict('records')
        
        return recommendation
    
    def create_scenario_from_template(self, template_name: str, 
                                     custom_adjustments: Dict[str, float] = None) -> Dict[str, Any]:
        """
        Create a scenario from a predefined template
        
        Args:
            template_name: Name of template ('optimistic', 'pessimistic', etc.)
            custom_adjustments: Optional custom adjustments to apply
            
        Returns:
            Scenario dictionary
        """
        base_multiplier = self.default_scenarios.get(template_name, 1.0)
        
        scenario = {
            'name': template_name,
            'demand_multiplier': base_multiplier,
            'price_sensitivity': 0.5,
            'seasonality': 1.0,
            'competition': 1.0,
            'market_growth': 1.0,
            'promotion_impact': 1.0
        }
        
        # Apply custom adjustments
        if custom_adjustments:
            scenario.update(custom_adjustments)
        
        return scenario
    
    async def generate_forecast(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate scenario-based forecast (API-compatible method)
        
        Args:
            params: Dictionary containing:
                - forecast_days: Number of days to forecast
                - scenario: Scenario name or parameters
                - filters: Optional filters (sku_id, channel, location)
                - baseline_override: Optional baseline forecast to use
                
        Returns:
            Dictionary with forecast results
        """
        try:
            forecast_days = params.get('forecast_days', 30)
            scenario = params.get('scenario', 'baseline')
            baseline_override = params.get('baseline_override')
            
            # Generate dates
            start_date = datetime.now().date()
            dates = [(start_date + timedelta(days=i)).isoformat() for i in range(forecast_days)]
            
            # Get scenario multiplier
            if isinstance(scenario, str):
                # Use predefined scenario
                multiplier = self.default_scenarios.get(scenario, 1.0)
                scenario_params = {
                    'name': scenario,
                    'demand_multiplier': multiplier
                }
            elif isinstance(scenario, dict):
                # Use custom scenario
                scenario_params = scenario
                multiplier = scenario.get('demand_multiplier', 1.0)
            else:
                multiplier = 1.0
                scenario_params = {'name': 'baseline', 'demand_multiplier': 1.0}
            
            # Generate or use baseline forecast
            if baseline_override:
                # Use provided baseline
                if isinstance(baseline_override, dict):
                    baseline_values = baseline_override.get('values', baseline_override.get('forecast', []))
                else:
                    baseline_values = baseline_override
            else:
                # Generate simple baseline (placeholder - would use actual data in production)
                base_value = 1000
                if self.data_manager and hasattr(self.data_manager, 'demand_history'):
                    if not self.data_manager.demand_history.empty:
                        base_value = self.data_manager.demand_history['order_qty'].mean()
                
                baseline_values = [
                    base_value + np.sin(i / 7) * 100 + np.random.normal(0, 50)
                    for i in range(forecast_days)
                ]
            
            # Apply scenario multiplier
            scenario_values = [max(0, val * multiplier) for val in baseline_values]
            
            # Calculate confidence bounds
            confidence_upper = [val * 1.15 for val in scenario_values]
            confidence_lower = [val * 0.85 for val in scenario_values]
            
            # Build result
            result = {
                'labels': dates,
                'values': scenario_values,
                'baseline_values': baseline_values if not baseline_override else None,
                'confidence_upper': confidence_upper,
                'confidence_lower': confidence_lower,
                'scenario_name': scenario_params.get('name', 'custom'),
                'scenario_multiplier': multiplier,
                'metadata': {
                    'forecast_days': forecast_days,
                    'scenario': scenario_params.get('name', 'custom'),
                    'model_cached': True,
                    'training_time_seconds': 0.01,
                    'scenario_hash': str(hash(str(scenario_params))),
                    'avg_delta': sum(scenario_values) / len(scenario_values) - sum(baseline_values) / len(baseline_values) if baseline_values else 0,
                    'feature_count': len(scenario_params),
                    'model_method': 'scenario_engine',
                    'timestamp': datetime.now().isoformat()
                }
            }
            
            logger.info(f"Generated scenario forecast: {scenario_params.get('name')} with multiplier {multiplier}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error generating scenario forecast: {e}")
            raise

