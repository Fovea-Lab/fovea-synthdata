"""Physical controls for sample-space, inline holographic video microscopy."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PhysicalModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, validate_default=True)


Shape = Literal["sphere", "dimer"]


class Population(PhysicalModel):
    material: str = Field(min_length=1, max_length=128)
    count: int = Field(2, ge=0, le=4096)
    shape: Shape = "sphere"
    diameter_min_um: float = Field(1.3, gt=0, le=100)
    diameter_max_um: float = Field(2.1, gt=0, le=100)
    index_min: float = Field(1.405, ge=1, le=3)
    index_max: float = Field(1.410, ge=1, le=3)
    hydrodynamic_ratio: float = Field(1, gt=0, le=20, description="Drag radius divided by volume-equivalent optical radius.")
    density_contrast_kg_m3: float = Field(0, ge=-5000, le=10000, description="Particle density minus liquid density.")
    initial_angle_deg: float = Field(0, description="In-plane orientation of the dimer long axis from x toward y.")
    rotation_deg_s: float = Field(0, description="Prescribed in-plane angular speed.")

    @model_validator(mode="after")
    def ordered_intervals(self):
        if self.diameter_min_um > self.diameter_max_um or self.index_min > self.index_max:
            raise ValueError("diameter and refractive index ranges must be in ascending order")
        return self


class TrajectoryPoint(PhysicalModel):
    frame: int = Field(ge=0)
    track_id: int = Field(ge=0)
    material: str = Field(min_length=1, max_length=128)
    shape: Shape = "sphere"
    x_um: float
    y_um: float
    z_um: float
    diameter_um: float = Field(gt=0, le=100, description="Volume-equivalent diameter.")
    refractive_index: float = Field(ge=1, le=3)
    angle_deg: float = 0.


def default_populations():
    return [
        Population(material="oil", density_contrast_kg_m3=-30),
        Population(material="protein", index_min=1.350, index_max=1.380, density_contrast_kg_m3=30),
    ]


class HologramDesign(PhysicalModel):
    generator: Literal["hologram"] = "hologram"
    seed: int = Field(29, ge=0, le=2**53-1)
    frames: int = Field(15, ge=1, le=65536)
    fps: float = Field(15, gt=0, le=10000)
    width_px: int = Field(128, ge=8, le=4096)
    height_px: int = Field(128, ge=8, le=4096)
    sampling: Literal["field_of_view", "pixel_size", "magnification"] = "field_of_view"
    field_width_um: float = Field(32, gt=0, le=10000, description="Horizontal object-space field; height follows the pixel aspect ratio.")
    pixel_size_um: float = Field(.25, gt=0, le=20, description="Object-space pitch in pixel size mode.")
    sensor_pixel_um: float = Field(6.5, gt=0, le=100)
    magnification: float = Field(26, gt=0, le=1000)
    depth_um: float = Field(200, gt=0, le=10000)
    focus_z_um: float = Field(-10, lt=0, ge=-10000, description="Focus location relative to the chamber's z=0 face.")
    wavelength_um: float = Field(.532, ge=.2, le=2, description="Illumination wavelength in vacuum.")
    medium_index: float = Field(1.333, ge=1, le=3)
    temperature_k: float = Field(298.15, gt=0, le=1000)
    viscosity_mpa_s: float = Field(.89, gt=0, le=100000)
    motion: Literal["brownian", "static"] = "brownian"
    flow_x_um_s: float = 0.
    flow_y_um_s: float = 0.
    flow_z_um_s: float = 0.
    match_diameters: bool = Field(False, description="Use the same diameter quantiles across material populations.")
    blank_electrons: float = Field(6000, gt=0, le=1e7, description="Mean photoelectrons per pixel in a blank exposure.")
    gain_adu_per_electron: float = Field(1, gt=0, le=1000)
    offset_adu: float = Field(96, ge=0, le=65535)
    read_noise_electrons: float = Field(2, ge=0, le=1e5)
    shot_noise: bool = True
    populations: list[Population] = Field(default_factory=default_populations, json_schema_extra={
        "default": [p.model_dump(mode="json") for p in default_populations()]
    })
    trajectories: list[TrajectoryPoint] = Field(default_factory=list, description="Explicit particle states, one row per visible particle and frame.")

    @property
    def frame_interval_s(self):
        return 1 / self.fps

    @property
    def sample_pitch_um(self):
        if self.sampling == "field_of_view":
            return self.field_width_um / self.width_px
        if self.sampling == "magnification":
            return self.sensor_pixel_um / self.magnification
        return self.pixel_size_um

    @property
    def fov_xy_um(self):
        return (self.width_px * self.sample_pitch_um, self.height_px * self.sample_pitch_um)

    @model_validator(mode="before")
    @classmethod
    def use_external_states(cls, value):
        if isinstance(value, dict) and value.get("trajectories") and "populations" not in value:
            return {**value, "populations": []}
        return value

    @model_validator(mode="after")
    def validate_scene(self):
        width, height = self.fov_xy_um
        if max(width, height) > 10000:
            raise ValueError("the resolved field of view must be at most 10000 µm on either axis")
        if self.trajectories and self.populations:
            raise ValueError("set populations to [] when supplying explicit trajectories")
        if sum(group.count for group in self.populations) > 4096:
            raise ValueError("the combined particle count must be at most 4096")
        used = set()
        for point in self.trajectories:
            if point.frame >= self.frames:
                raise ValueError(f"trajectory frame {point.frame} falls outside this acquisition")
            if not (0 <= point.x_um <= width and 0 <= point.y_um <= height and 0 <= point.z_um <= self.depth_um):
                raise ValueError(f"trajectory frame {point.frame}, track {point.track_id} has a center outside the chamber")
            key = (point.frame, point.track_id)
            if key in used:
                raise ValueError(f"duplicate trajectory state at frame {point.frame}, track {point.track_id}")
            used.add(key)
        return self
