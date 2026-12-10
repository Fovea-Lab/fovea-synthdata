"""Physical controls for a small confocal calibration phantom."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ConfocalBeadsDesign(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    generator: Literal["confocal_beads"] = "confocal_beads"
    seed: int = Field(29, ge=0, le=2**53 - 1)
    pixel_size_um: float = Field(0.08, ge=0.06, le=0.12)
    z_step_um: float = Field(0.15, ge=0.10, le=0.20)
    lateral_fwhm_um: float = Field(0.25, ge=0.20, le=0.38)
    axial_fwhm_um: float = Field(0.68, ge=0.50, le=1.00)
    focus_electrons: float = Field(
        2200, ge=400, le=12000,
        description="Expected total signal across the lateral raster for one bead at exact focus, in electrons.",
    )
    background_electrons: float = Field(24, ge=4, le=100, description="Mean background electrons per sample.")
    read_noise_electrons: float = Field(2, ge=0, le=8, description="RMS additive read noise in electrons.")
