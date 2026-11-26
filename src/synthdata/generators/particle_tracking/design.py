"""Physical and imaging parameters for two matched fluorescence observations."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ParticleTrackingDesign(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    generator: Literal["particle_tracking"] = "particle_tracking"
    seed: int = Field(29, ge=0, le=2**53 - 1)
    frames: int = Field(72, ge=2, le=512)
    size_px: int = Field(96, ge=16, le=512, description="Width and height of the square field in pixels.")
    pixel_size_um: float = Field(0.1, ge=0.01, le=10)
    frame_interval_s: float = Field(0.2, ge=0.001, le=60)
    particles: int = Field(24, ge=1, le=256)
    free_diffusion_um2_s: float = Field(0.12, ge=0, le=100)
    bound_diffusion_um2_s: float = Field(0.014, ge=0, le=100)
    binding_radius_um: float = Field(0.32, gt=0, le=100, description="Maximum center-to-center capture distance.")
    binding_probability: float = Field(0.7, ge=0, le=1, description="Binding chance per eligible pair per frame.")
    unbinding_probability: float = Field(0.09, ge=0, le=1, description="Release chance per bound pair per frame.")
    psf_sigma_px: float = Field(1.15, ge=0.5, le=6, description="Standard deviation of each Gaussian spot.")
    bright_peak_photons: float = Field(60, gt=0, le=10000, description="Peak expected signal of one bright spot.")
    dim_peak_photons: float = Field(9, ge=0, le=10000, description="Peak expected signal of one dim spot.")
    background_photons: float = Field(14, ge=0, le=15000, description="Mean background count per pixel and frame.")

    @model_validator(mode="after")
    def validate_movie(self):
        if self.dim_peak_photons > self.bright_peak_photons:
            raise ValueError("dim_peak_photons must be at most bright_peak_photons")
        if self.frames * self.size_px**2 > 32_000_000:
            raise ValueError("frames × size_px² must be at most 32 million pixels per observation")
        if self.frames * self.particles > 65_536:
            raise ValueError("frames × particles must be at most 65,536 track positions")
        return self
