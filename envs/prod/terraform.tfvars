environment           = "prod"
raw_retention_days    = 365
force_destroy         = false
projection_start_date = "2026-12-01"
schedule_expression   = "rate(1 hour)"

cities = [
  { name = "Muenchen", latitude = 48.1374, longitude = 11.5755 },
  { name = "Augsburg", latitude = 48.3705, longitude = 10.8978 },
  { name = "Ingolstadt", latitude = 48.7665, longitude = 11.4258 },
  { name = "Rosenheim", latitude = 47.8561, longitude = 12.1289 },
  { name = "Landshut", latitude = 48.5372, longitude = 12.1522 },
]
