from pydantic import BaseModel, Field, field_validator
import matplotlib.pyplot as plt
import io
import base64
import numpy as np

class MeditionsPoint(BaseModel):
    id: int = Field(..., ge=0)
    name: str = Field(..., max_length=100)
    lat: float = Field(..., ge=-90, le=90)   
    lon: float = Field(..., ge=-180, le=180) 
    azimuth: float = Field(..., ge=0, le=360) 
    elevation: float = Field(..., ge=0, le=90)

    @field_validator('name')
    @classmethod
    def name_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name cannot be blank")
        return v.strip()
