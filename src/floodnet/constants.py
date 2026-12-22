"""Constants shared by the other modules: colors, time zone, gauges."""

from datetime import datetime, timezone

# Colorblind-friendly palette (Paul Tol's bright scheme)
COLORBLIND_PALETTE = [
    "#4477AA",  # blue
    "#EE6677",  # red
    "#228833",  # green
    "#CCBB44",  # yellow
    "#66CCEE",  # cyan
    "#AA3377",  # purple
    "#BBBBBB",  # grey
    "#EE9944",  # orange
]

# Local time zone for analysis and display. Handles the EST/EDT switch, so
# label it "ET", never "EST".
NYC_TZ = "America/New_York"

# Flood events have no ID column; these columns together identify an event.
EVENT_KEY = ["sensor_id", "flood_start_time"]

# Mean synodic month and new-moon epoch (METHODS.md, "Moon phase"), used to
# group high waters into lunar months for the block bootstrap.
SYNODIC_DAYS = 29.530589
NEW_MOON_EPOCH = datetime(2000, 1, 6, 14, 20, tzinfo=timezone.utc)

# Rain gauges used by the Engineering notebooks (ENGINEERING.md, "Rain gauge for a
# sensor"). Coordinates from the Iowa Environmental Mesonet station tables.
RAIN_GAUGES = [
    # (station id, name, network, latitude, longitude)
    ("NYSMBRON", "Bronx (NYS Mesonet)", "NYSM", 40.87248, -73.89352),
    ("NYSMBKLN", "Brooklyn (NYS Mesonet)", "NYSM", 40.63176, -73.95368),
    ("NYSMMANH", "Manhattan (NYS Mesonet)", "NYSM", 40.76754, -73.96448),
    ("NYSMQUEE", "Queens (NYS Mesonet)", "NYSM", 40.73434, -73.81586),
    ("NYSMSTAT", "Staten Island (NYS Mesonet)", "NYSM", 40.60401, -74.14850),
    ("NYC", "Central Park (ASOS)", "ASOS", 40.77900, -73.96925),
    ("LGA", "LaGuardia Airport (ASOS)", "ASOS", 40.77945, -73.88028),
    ("JFK", "JFK Airport (ASOS)", "ASOS", 40.63861, -73.76222),
]

# Tide gauges used by the Engineering notebooks (ENGINEERING.md, "Tide gauge for a
# sensor"). All report 6-minute water level in feet above NAVD88. NOAA's Bergen
# Point gauge (Kill Van Kull) is left out: it has no published NAVD88 tie.
TIDE_GAUGES = [
    # (station id, name, agency, latitude, longitude)
    ("8518750", "The Battery", "NOAA", 40.70056, -74.01417),
    ("8516945", "Kings Point", "NOAA", 40.81028, -73.76500),
    ("8531680", "Sandy Hook", "NOAA", 40.46694, -74.00944),
    ("01311850", "Jamaica Bay at Inwood", "USGS", 40.61747, -73.75764),
    ("01311875", "Rockaway Inlet near Floyd Bennett Field", "USGS",
     40.57419, -73.88550),
    ("01311145", "East Rockaway Inlet at Atlantic Beach", "USGS", 40.59297, -73.73736),
]

# The invented street of notebooks 11 and 12: round illustrative values with no
# grounded basis, not measurements of any street (ENGINEERING.md, "Toy street").
TOY_STREET = {
    "area_acres": 1.0,     # contributing area, acres (1 acre = 43,560 ft²)
    "runoff_share": 0.9,   # share of rain that runs off a mostly paved area
    "inlet_cfs": 1.0,      # most the inlet can take, ft³/s
    "pond_ft2": 2_000,     # area of the low spot where water collects, ft²
}

# 1 in/hr of rain on 1 acre is about 1.008 ft³/s.
CFS_PER_ACRE_IN_HR = 43_560 / 12 / 3600
