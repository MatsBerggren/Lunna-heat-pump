# Type stubs för Home Assistant development
# Detta hjälper IDE:t att förstå Home Assistant imports utan att installera hela paketet

# homeassistant.const
from typing import final

@final
class Platform:
    SENSOR: str = "sensor"
    BINARY_SENSOR: str = "binary_sensor"
    SWITCH: str = "switch"
    NUMBER: str = "number"  
    SELECT: str = "select"

@final
class UnitOfPressure:
    BAR: str = "bar"
    
# Lägg till fler konstanter här vid behov