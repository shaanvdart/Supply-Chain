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
]

NUMERIC_COLS = [
    "Days for shipping (real)",
    "Days for shipment (scheduled)",
    "Benefit per order",
    "Sales per customer",
]

CATEGORICAL_COLS = ["Type", "Delivery Status", "Category Name", "Customer City"]

DATA_PATH = "DataCoSupplyChainDataset.csv"
ENCODING = "ISO-8859-1"
