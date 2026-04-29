"""
GEO_DATA — Countries and cities pre-mapped to Apollo-accepted location strings.
Apollo's person_locations field accepts "City, State, Country" format.
"""

GEO = {
    "North America": {
        "United States": [
            "New York, New York, United States",
            "Los Angeles, California, United States",
            "San Francisco, California, United States",
            "Chicago, Illinois, United States",
            "Boston, Massachusetts, United States",
            "Austin, Texas, United States",
            "Seattle, Washington, United States",
            "Miami, Florida, United States",
            "Denver, Colorado, United States",
            "Atlanta, Georgia, United States",
            "Dallas, Texas, United States",
            "Washington, District of Columbia, United States",
        ],
        "Canada": [
            "Toronto, Ontario, Canada",
            "Vancouver, British Columbia, Canada",
            "Montreal, Quebec, Canada",
        ],
    },
    "Europe": {
        "United Kingdom": [
            "London, England, United Kingdom",
            "Manchester, England, United Kingdom",
            "Edinburgh, Scotland, United Kingdom",
        ],
        "Germany": [
            "Berlin, Berlin, Germany",
            "Munich, Bavaria, Germany",
            "Frankfurt, Hesse, Germany",
        ],
        "Netherlands": [
            "Amsterdam, North Holland, Netherlands",
        ],
        "France": [
            "Paris, Ile-de-France, France",
        ],
        "Sweden": [
            "Stockholm, Stockholm County, Sweden",
        ],
    },
    "Middle East": {
        "United Arab Emirates": [
            "Dubai, Dubai, United Arab Emirates",
            "Abu Dhabi, Abu Dhabi, United Arab Emirates",
        ],
        "Saudi Arabia": [
            "Riyadh, Riyadh, Saudi Arabia",
        ],
    },
    "Asia Pacific": {
        "India": [
            "Mumbai, Maharashtra, India",
            "Bangalore, Karnataka, India",
            "Delhi, Delhi, India",
            "Hyderabad, Telangana, India",
            "Pune, Maharashtra, India",
            "Gurugram, Haryana, India",
            "Chennai, Tamil Nadu, India",
        ],
        "Singapore": [
            "Singapore, Central Region, Singapore",
        ],
        "Australia": [
            "Sydney, New South Wales, Australia",
            "Melbourne, Victoria, Australia",
        ],
        "Japan": [
            "Tokyo, Tokyo, Japan",
        ],
    },
}

# Flat list for quick lookup
ALL_CITIES = []
for region, countries in GEO.items():
    for country, cities in countries.items():
        for city in cities:
            ALL_CITIES.append({"region": region, "country": country, "city": city})

def get_apollo_locations(selected_cities):
    """Takes a list of city strings, returns Apollo-ready location list."""
    return [c for c in selected_cities if c]

def geo_to_json():
    """Returns the GEO dict as JSON for the frontend."""
    return GEO
