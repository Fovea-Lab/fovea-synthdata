"""Physical parameters for the fixed whole-cell scene."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ConfocalCellDesign(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    generator: Literal["confocal_cell"] = "confocal_cell"
    seed: int = Field(37, ge=0, le=2**53 - 1)
    actin_lateral_fwhm_um: float = Field(0.24, ge=0.20, le=0.50)
    actin_axial_fwhm_um: float = Field(0.57, ge=0.40, le=1.20)
    myosin_lateral_fwhm_um: float = Field(0.29, ge=0.20, le=0.50)
    myosin_axial_fwhm_um: float = Field(0.69, ge=0.40, le=1.20)
    actin_electrons_per_source_voxel: float = Field(260, ge=40, le=600)
    myosin_electrons_per_focus: float = Field(3200, ge=500, le=9000)
    background_electrons: float = Field(18, ge=4, le=100)
    read_noise_electrons: float = Field(1.5, ge=0, le=8)
