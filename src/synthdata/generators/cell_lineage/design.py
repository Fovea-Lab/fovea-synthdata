"""Parameters for the 2D microcolony time-lapse."""

from math import floor
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CellLineageDesign(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    generator: Literal["cell_lineage"] = "cell_lineage"
    seed: int = Field(7, ge=0, le=2**32 - 1)
    frames: int = Field(36, ge=2, le=120)
    size_px: int = Field(192, ge=96, le=512)
    pixel_size_um: float = Field(0.125, ge=0.065, le=0.25)
    frame_interval_s: float = Field(300, ge=1, le=1800)
    founders: int = Field(2, ge=1, le=6, description="Number of cells in the first frame.")
    generation_time_s: float = Field(3600, ge=900, le=14400,
                                    description="Mean simulated time between divisions, in seconds.")
    noise_sd: float = Field(3, ge=0, le=40, description="Camera noise in 8-bit intensity units.")

    @model_validator(mode="after")
    def _check_sampled_colony(self):
        if self.frames * self.size_px**2 > 16_777_216:
            raise ValueError("frames × size_px² must be at most 16,777,216 pixels per movie")
        fastest_cycle = 0.9 * self.generation_time_s
        if self.frame_interval_s > fastest_cycle / 2:
            raise ValueError("sample at least twice per shortest cell cycle by reducing frame_interval_s")
        # The fastest possible cell starts at most 60% of the way to division.
        elapsed = (self.frames - 1) * self.frame_interval_s
        divisions = floor(0.6 + elapsed / fastest_cycle)
        if divisions > 6 or self.founders * 2**divisions > 64:
            raise ValueError("this schedule can exceed 64 cells; shorten the movie or lengthen the cell cycle")
        field_um = self.size_px * self.pixel_size_um
        largest_population = self.founders * 2**divisions
        if field_um < 10 or largest_population * 5 > 0.48 * field_um**2:
            raise ValueError("increase field size or shorten the movie to leave room for the colony")
        return self
