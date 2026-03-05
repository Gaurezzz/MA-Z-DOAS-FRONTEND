from pydantic import BaseModel, Field, field_validator

class meditions_point(BaseModel):
    """
    Represents a fixed DOAS monitoring point in the field.

    A monitoring point defines the physical location and the full viewing
    geometry of the instrument (all azimuth and elevation angles used during
    a measurement campaign).  It acts as the anchor for one or more
    Measurement sessions (different dates or gases).
    """

    id: int = Field(..., ge=0, description="Unique identifier for the monitoring point.")
    name: str = Field(..., max_length=100, description="Human-readable label for the point (e.g. 'Station A').")
    lat: float = Field(..., ge=-90, le=90, description="Latitude in decimal degrees (−90 to 90).")
    lon: float = Field(..., ge=-180, le=180, description="Longitude in decimal degrees (−180 to 180).")
    azimuths: list[float] = Field(
        ...,
        description="List of horizontal viewing directions in degrees (0 = North, clockwise). E.g. [0, 60, 120, 180, 240, 300].",
    )
    elevations: list[float] = Field(
        ...,
        description="List of vertical viewing angles above the horizon in degrees (0 = horizontal, 90 = zenith). E.g. [0, 15, 30, 60, 75, 90].",
    )

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name cannot be blank")
        return v.strip()

    @field_validator("azimuths")
    @classmethod
    def validate_azimuths(cls, v: list[float]) -> list[float]:
        if not v:
            raise ValueError("azimuths cannot be empty")
        for a in v:
            if not (0 <= a <= 360):
                raise ValueError(f"azimuth {a} is out of range [0, 360]")
        return v

    @field_validator("elevations")
    @classmethod
    def validate_elevations(cls, v: list[float]) -> list[float]:
        if not v:
            raise ValueError("elevations cannot be empty")
        for e in v:
            if not (0 <= e <= 90):
                raise ValueError(f"elevation {e} is out of range [0, 90]")
        return v
