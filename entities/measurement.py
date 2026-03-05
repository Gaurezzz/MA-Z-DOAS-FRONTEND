from datetime import date
from pydantic import BaseModel, Field, field_validator


class Measurement(BaseModel):


    id: int = Field(..., gt=0, description="Unique measurement session ID.")
    point_id: int = Field(..., gt=0, description="ID of the associated MeditionsPoint.")
    date: date = Field(..., description="Date on which the measurements were taken.")
    gas: str = Field(..., max_length=20, description="Trace gas name (e.g. 'CHOCHO').")

    @field_validator("gas")
    @classmethod
    def normalise_gas(cls, v: str) -> str:
        """Normalise gas name: strip whitespace and convert to upper case."""
        v = v.strip()
        if not v:
            raise ValueError("gas cannot be blank")
        return v.upper()

