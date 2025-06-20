'''src/utils/constants.py'''
import os
from datetime import datetime

PIPELINE_VERSION = "2025.06.19"

def get_run_timestamp():
    # Returns timestamp in ISO format with local time and UTC
    now = datetime.now()
    now_utc = datetime.utcnow()
    return {
        "local": now.strftime("%Y-%m-%dT%H:%M:%S"),
        "utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    }

import os

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
# IMPORTANT: Keep these in sync with schema.yaml and schema_registry!
CRITICAL_COLS = [
    "Days for shipping (real)",
    "Days for shipment (scheduled)",
    "Benefit per order",
    "Sales per customer",
    "Delivery Status",
    "Late_delivery_risk",
    "Category Id",
    "Category Name",
    "Type",
    "Customer City",
    "order date (DateOrders)",
    "shipping date (DateOrders)",
    "Customer Email",
    "Customer Fname",
    "Customer Id",
    "Customer Segment",
    "Customer State",
    "Customer Street",
    "Customer Zipcode",
    "Department Id",
    "Department Name",
    "Market",
    "Order City",
    "Order Country",
    "Order Customer Id",
    "Order Id",
    "Order Item Cardprod Id",
    "Order Item Discount",
    "Order Item Discount Rate",
    "Order Item Id",
    "Order Item Product Price",
    "Order Item Profit Ratio",
    "Order Item Quantity",
    "Order Item Total",
    "Order Profit Per Order",
    "Order Region",
    "Order State",
    "Order Status",
    "Order Zipcode",
    "Product Card Id",
    "Product Category Id",
    "Product Description",
    "Product Image",
    "Product Name",
    "Product Price",
    "Product Status",
    "Shipping Mode",
    "Customer Lname"
]

NUMERIC_COLS = [
    "Days for shipping (real)",
    "Days for shipment (scheduled)",
    "Benefit per order",
    "Sales per customer",
]

CATEGORICAL_COLS = ["Type", "Delivery Status", "Category Name", "Customer City"]

DATA_PATH = "data/raw/DataCoSupplyChainDataset.csv"
ENCODING = "ISO-8859-1"
MODEL_PATH = "models/"