#!/usr/bin/env python3

import sys
import logging
from pathlib import Path
logger = logging.getLogger(__name__)


# Add root path for src import resolution
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# Import the validation pipeline
try:
    from src.pipelines.data_validation_pipeline import DataValidationPipeline
except ImportError as e:
    print(f"❌ Import Error: {e}")
    print("📋 Check your PYTHONPATH or src structure.")
    sys.exit(1)


def main() -> int:
    """
    Main entry point for the unified_orders data validation pipeline.
    """
    try:
        print("🚀 Starting Unified Orders Data Validation Pipeline")
        print("=" * 60)

        # Instantiate and run the pipeline
        pipeline = DataValidationPipeline(config_path="configs/config.yaml")
        success = pipeline.run_pipeline()

        if success:
            print("\n🎉 Pipeline completed successfully!")
            print("✅ Clean data is ready for forecasting models.")
            return 0
        else:
            print("\n❌ Pipeline finished with issues.")
            print("📋 Review logs/data_validation_report.json for insights.")
            return 1

    except KeyboardInterrupt:
        print("\n⚠️  Interrupted by user.")
        return 1

    except Exception as e:
        logger.exception(f"Unexpected error in main: {e}")
        print(f"\n❌ Critical error occurred: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
