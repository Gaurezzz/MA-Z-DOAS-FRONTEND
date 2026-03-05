from pydantic import BaseModel, Field, field_validator

class meditions_point(BaseModel):

    id: int = Field(..., ge=0, description="Unique identifier for the monitoring point.")
    name: str = Field(..., max_length=100, description="Human-readable label for the point (e.g. 'Station A').")
    lat: float = Field(..., ge=-90, le=90, description="Latitude in decimal degrees (−90 to 90).")
    lon: float = Field(..., ge=-180, le=180, description="Longitude in decimal degrees (−180 to 180).")
    azimuth: float = Field(..., ge=0, le=360, description="Horizontal viewing direction in degrees (0 = North, clockwise).")
    elevation: float = Field(..., ge=0, le=90, description="Vertical viewing angle above the horizon in degrees (0 = horizontal, 90 = zenith).")

    @field_validator('name')
    @classmethod
    def name_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name cannot be blank")
        return v.strip()
