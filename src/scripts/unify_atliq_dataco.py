import pandas as pd
import numpy as np

# Load your datasets
orders = pd.read_csv("data/raw/atliq/fact_order_lines.csv")
customers = pd.read_csv("data/raw/atliq/dim_customers.csv")
products = pd.read_csv("data/raw/atliq/dim_products.csv")
aggregates = pd.read_csv("data/raw/atliq/fact_orders_aggregate.csv")

# Merge the datasets
orders = orders.merge(customers, on="customer_id", how="left")
orders = orders.merge(products, on="product_id", how="left")
orders = orders.merge(aggregates[['order_id', 'on_time', 'in_full']], on="order_id", how="left")

# Function to detect and parse dates (handling both with and without time)
def parse_order_date_flexible(date_str):
    """
    Parse date string trying multiple formats
    """
    if pd.isna(date_str):
        return pd.NaT
    
    # Try different date formats
    formats_to_try = ['%d/%m/%Y', '%m/%d/%Y', '%Y-%m-%d', '%d-%m-%Y', '%m-%d-%Y', '%Y-%m-%d %H:%M:%S']
    
    for fmt in formats_to_try:
        try:
            return pd.to_datetime(date_str, format=fmt)
        except ValueError:
            continue
    
    # If none of the specific formats work, try pandas' general parsing
    try:
        return pd.to_datetime(date_str, errors='coerce')
    except:
        return pd.NaT

# Apply the date parsing function
orders['order_date'] = orders['order_placement_date'].apply(parse_order_date_flexible)

# Additional feature engineering
orders["channel"] = np.where(orders["order_qty"] <= 100, "E-commerce", "Retail")
orders["customer_type"] = np.where(orders["order_qty"] <= 100, "Consumer", "Enterprise")
orders["revenue"] = orders["order_qty"] * 10  # estimate unit price
orders["delivery_status"] = np.where((orders["on_time"] == 1) & (orders["in_full"] == 1), "On-time full", "Late or partial")

# Select relevant columns after cleaning
atliq_clean = orders[[
    "order_id", "order_date", "customer_id", "city", "product_id",
    "product_name", "category", "order_qty", "revenue",
    "delivery_status", "channel", "customer_type"
]]

# Now load DataCo (same process as above)
dataco = pd.read_csv("data/raw/DataCoSupplyChainDataset.csv", encoding="ISO-8859-1")
dataco["order_id"] = "DCO-" + dataco.index.astype(str)
dataco["order_date"] = pd.to_datetime(dataco["order date (DateOrders)"], errors='coerce')
dataco["order_qty"] = 1
dataco["revenue"] = dataco["Sales per customer"]
dataco["delivery_status"] = dataco["Delivery Status"]
dataco["channel"] = np.where(dataco["Delivery Status"].str.lower().str.contains("advance", na=False), "E-commerce", "Retail")
dataco["customer_type"] = np.where(dataco["Category Name"].isin(
    ["Clothes", "Cosmetics", "Shoes", "Household", "Toys", "Sporting Goods", "Personal"]), "Consumer", "Enterprise")

# Generate placeholder columns
dataco["product_id"] = "DCO-" + dataco["Category Id"].astype(str)
dataco["product_name"] = dataco["Category Name"]
dataco["customer_id"] = "DCO-" + dataco.index.astype(str)
dataco["category"] = dataco["Category Name"]

# Select unified columns for DataCo
dataco_clean = dataco[[
    "order_id", "order_date", "customer_id", "Customer City", "product_id",
    "product_name", "category", "order_qty", "revenue",
    "delivery_status", "channel", "customer_type"
]].rename(columns={"Customer City": "city"})

# Combine the AtliQ and DataCo datasets
combined_df = pd.concat([atliq_clean, dataco_clean], ignore_index=True)

# Standardize city names (trim spaces and make title case)
combined_df['city'] = combined_df['city'].str.strip().str.title()

# Indian Cities
indian_cities = [
    "Vadodara", "Surat", "Ahmedabad"
]

# USA Cities
us_cities = [
    "Caguas", "San Jose", "Los Angeles", "Tonawanda", "Miami", "San Ramon", 
    "Freeport", "Salinas", "Peabody", "Canovanas", "Paramount", "Mount Prospect", 
    "Long Beach", "Rancho Cordova", "Billings", "Wilkes Barre", "Roseville", 
    "Bellflower", "Wheaton", "Detroit", "Dallas", "Carlisle", "Newark", "Panorama City", 
    "Atlanta", "Fremont", "Rochester", "Bayamon", "Guayama", "Juana Diaz", "Fort Washington", 
    "Bakersfield", "Corona", "Cincinnati", "Germantown", "Carrollton", "Houston", 
    "Ewa Beach", "Lakewood", "Rome", "Vista", "Fort Worth", "Fond Du Lac", "Philadelphia", 
    "Ontario", "Oviedo", "Buffalo", "Honolulu", "Oceanside", "North Tonawanda", "Clovis", 
    "Jamaica", "Granite City", "Medford", "Pomona", "Tempe", "Santa Ana", "York", "Aurora", 
    "Simi Valley", "Silver Spring", "Saint Paul", "San Antonio", "Bronx", "Greenville", 
    "Morristown", "San Diego", "Oxnard", "Albuquerque", "Amarillo", "Lutz", "Bend", 
    "East Brunswick", "Lancaster", "Hampton", "New York", "Porterville", "Portland", 
    "Strongsville", "El Paso", "Del Rio", "Bountiful", "Kent", "Plymouth", "Far Rockaway", 
    "Garden Grove", "Placentia", "Mentor", "Santa Clara", "Union", "Westminster", 
    "Pompano Beach", "Azusa", "Fort Lauderdale", "Princeton", "Perth Amboy", "Loveland", 
    "Virginia Beach", "Louisville", "Lockport", "Staten Island", "Tucson", "Cleveland", 
    "Webster", "Stockton", "Martinsburg", "Cumberland", "Pekin", "Tallahassee", "Jacksonville", 
    "Woonsocket", "Lithonia", "Oak Lawn", "Alhambra", "New Haven", "Phoenix", "Kenner", 
    "Washington", "Holland", "Morrisville", "Memphis", "Federal Way", "West Covina", 
    "Ventura", "Valrico", "Kaneohe", "Brooklyn", "Lodi", "Murfreesboro", "Carlsbad", 
    "Hamilton", "Hayward", "Bridgeton", "Bay Shore", "Palatine", "Smyrna", "Van Nuys", 
    "Opa Locka", "Edison", "Baytown", "Sylmar", "Burnsville", "Huntington Station", "Sunnyvale", 
    "Sugar Land", "Brighton", "Bismarck", "Gaithersburg", "Lilburn", "Provo", "Columbia", 
    "Marietta", "Rio Grande", "Denver", "Taylor", "Saint Charles", "Cupertino", "Springfield", 
    "Mission Viejo", "Roswell", "Ypsilanti", "Peoria", "Clementon", "Antioch", "Salt Lake City", 
    "Granada Hills", "Hempstead", "Astoria", "Gilroy", "Lenoir", "Columbus", "Albany", "Humacao", 
    "Lindenhurst", "Elyria", "Riverside", "Carson", "Mesa", "San Juan", "Vega Baja", "Mayaguez", 
    "Arecibo", "San Sebastian", "Eugene", "Algonquin", "Indianapolis", "Buena Park", "Catonsville", 
    "Jersey City", "Lombard", "New Bedford", "Newburgh", "Lansdale", "Baltimore", "Fullerton", 
    "Sacramento", "Greensboro", "Roseburg", "Modesto", "Encinitas", "Watsonville", "Meridian", 
    "Endicott", "Katy", "Visalia", "Lompoc", "Ogden", "Raleigh", "Hacienda Heights", "Union City", 
    "Hollywood", "Bolingbrook", "West Lafayette", "Woodbridge", "Weslaco", "Bell Gardens", "La Mirada", 
    "North Bergen", "Madison", "South San Francisco", "North Las Vegas", "Methuen", "Costa Mesa", 
    "Glen Burnie", "Fairfield", "Winnetka", "Mcallen", "Joliet", "Brownsville", "Pawtucket", 
    "Colorado Springs", "Quincy", "Pittsfield", "Chino", "Marion", "North Hills", "Salina", "Hyattsville", 
    "North Richland Hills", "Spring Valley", "Lawrence", "Milpitas", "Rowland Heights", "Gardena", 
    "Cicero", "Asheboro", "La Crosse", "Florissant", "Canyon Country", "Ithaca", "Allentown", "Escondido", 
    "Martinez", "Troy", "Arlington", "Davis", "Chandler", "Elgin", "Palmdale", "Massapequa", "Pittsburg", 
    "West New York", "Orlando", "Hanover", "Glendale", "Enfield", "Baldwin Park", "Chino Hills", "Toms River", 
    "Wyandotte", "Mililani", "Harvey", "Mechanicsburg", "Opelousas", "Kailua", "Norfolk", "Elmhurst", 
    "Chillicothe", "Canoga Park", "Jackson", "Moreno Valley", "New Orleans", "San Benito", "New Castle", 
    "Bloomfield", "Cypress", "Marrero", "Grand Prairie", "Greeley", "Littleton", "Longmont", "Chesapeake", 
    "Englewood", "Arlington Heights", "Tampa", "Irvington", "Forest Hills", "Dearborn", "Compton", "Garland", 
    "Waipahu", "Carmichael", "Tustin", "Anaheim", "Canton", "Stafford", "South Richmond Hill", "Middletown", 
    "West Orange", "Daly City", "Powder Springs", "Parkville", "Hialeah", "Beloit", "Aguadilla", "Carolina", 
    "Yauco", "Saint Peters", "Augusta", "Chapel Hill", "East Lansing", "Stamford", "Diamond Bar", "Milwaukee", 
    "Lawrenceville", "Manchester", "La Puente", "Victorville", "Richmond", "Eagle Pass", "Fontana", "Ballwin", 
    "New Braunfels", "Las Vegas", "Goose Creek", "Pharr", "Yonkers", "El Monte", "Reynoldsburg", "Hamtramck", 
    "Medina", "Highland", "Jonesboro", "Elk Grove", "Montebello", "Glenview", "Rock Hill", "Austin", "Scottsdale", 
    "Santa Cruz", "Oregon City", "Annandale", "Plano", "Piscataway", "El Cajon", "Hilliard", "Orange Park", 
    "Decatur", "San Pablo", "Douglasville", "Henderson", "College Station", "Round Rock", "Mesquite", "Broken Arrow", 
    "Redmond", "Findlay", "La Habra", "Laguna Hills", "San Bernardino", "Apex", "South El Monte", "Irving", 
    "Blacksburg", "Dorchester Center", "Potomac", "Winter Park", "Stone Mountain", "Goleta", "Hagerstown", "Alameda", 
    "Saint Louis", "Pico Rivera", "Chula Vista", "Hollister", "North Hollywood", "New Brunswick", "Beaverton", 
    "Chicago Heights", "Chicago", "San Francisco", "Hesperia", "Cary", "Sanford", "Laredo", "Westland", "Stockbridge", "Carol Stream", "Wichita", 
    "Olathe", "Flushing", "Lynwood", "Revere", "Westerville", "Cordova", "Hanford", "Rialto", "Mchenry", "Mission", 
    "Salem", "Duluth", "Danbury", "Frankfort", "Upland", "Rosemead", "Mount Pleasant", "Lake Forest", "West Chester", 
    "Woodside", "Norcross", "Fresno", "Zanesville", "Painesville", "Lynnwood", "Massillon", "Crystal Lake", "Rego Park", 
    "Ann Arbor", "Wyoming", "La Mesa", "Edinburg", "Howell", "Michigan City", "Sheboygan", "Moline", "Yuma", "Campbell", 
    "Charlotte", "Oakland", "San Marcos", "Walnut", "Harlingen", "Rio Rancho", "Nashville", "Annapolis", "Laguna Niguel", 
    "Santee", "West Jordan", "Hickory", "Manati", "Trujillo Alto", "Ponce", "Toa Alta", "Irwin", "South Ozone Park", 
    "Ridgewood", "Bowling Green", "Richardson", "Sun Valley", "Huntington Beach", "Fargo", "Waukegan", "Highland Park", 
    "Cerritos", "Lewisville", "Alpharetta", "New Albany", "Denton", "Temecula", "Tinley Park", "Dundalk", "Crown Point", 
    "Lawton", "Fayetteville", "Milford", "Bartlett", "Reno", "Passaic", "Reseda", "Levittown", "Wayne", "Metairie", 
    "Wheeling", "Hawthorne", "Napa", "Berwyn", "Fountain Valley", "Las Cruces", "Apopka", "Folsom", "El Centro", 
    "Jackson Heights", "Pacoima", "Hendersonville", "Clearfield", "Seattle", "Saginaw", "Conway", "Sandusky", "San Pedro", 
    "Grove City", "Knoxville", "Huntington Park", "Greensburg", "Poway", "O Fallon", "Chambersburg", "Normal", "Lynn", 
    "Bensalem", "Bristol", "Williamsport", "Longview", "Norwalk", "Bayonne", "Tulare", "National City", "Dayton", "Tracy", 
    "Summerville", "Merced", "Brockton", "Vallejo", "West Haven", "Pasadena", "South Gate", "Warren", "Clarksville", 
    "Muskegon", "Brandon", "Rancho Cucamonga", "Santa Maria", "Doylestown", "Colton", "Indio", "Plainfield", "Bellingham", 
    "Spring", "Livermore", "Santa Fe", "Palo Alto", "Henrico", "Des Plaines", "Birmingham", "Broomfield", "Guaynabo", 
    "Cayey", "Citrus Heights", "Spokane", "Dubuque", "Madera", "Everett", "Brentwood", "Morganton", "Vacaville", "Malden", 
    "Gwynn Oak", "Toa Baja", "Taunton", "Freehold", "Sumner", "Wilmington", "Ca"
]

# Function to assign country based on city
def assign_country(city):
    """
    Assign country based on city name
    """
    if pd.isna(city):
        return 'Unknown'
    
    city_clean = str(city).strip().title()
    
    if city_clean in indian_cities:
        return 'India'
    elif city_clean in us_cities:
        return 'USA'
    else:
        return 'Unknown'


# Apply the country assignment function
combined_df["country"] = combined_df["city"].apply(assign_country)

# Print out the cities that are missing to verify
missing_cities = combined_df[combined_df['country'] == 'Unknown']['city'].unique()
if missing_cities.size > 0:
    print("Missing cities: ", missing_cities)

# Save the unified dataset
combined_df.to_csv("data/processed/unified_orders.csv", index=False)

print("✅ Unified dataset saved to data/processed/unified_orders.csv")


