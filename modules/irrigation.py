def calculate_water_litres(depth_mm, area_acres):
    """1 mm water depth over 1 square metre equals 1 litre."""
    area_square_metres = area_acres * 4046.8564224
    return depth_mm * area_square_metres
