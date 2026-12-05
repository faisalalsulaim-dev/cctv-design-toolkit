from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


class DoriLevel(StrEnum):
    BELOW_DETECTION = "Below detection"
    DETECTION = "Detection"
    OBSERVATION = "Observation"
    RECOGNITION = "Recognition"
    IDENTIFICATION = "Identification"


DORI_THRESHOLDS = {
    DoriLevel.DETECTION: 25,
    DoriLevel.OBSERVATION: 62.5,
    DoriLevel.RECOGNITION: 125,
    DoriLevel.IDENTIFICATION: 250,
}

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
DesignId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,31}$")]


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Camera(InputModel):
    id: DesignId
    location: Label
    model: Label
    width_px: int = Field(ge=1, le=32768)
    height_px: int = Field(ge=1, le=32768)
    hfov_deg: float = Field(ge=0.1, le=179)
    distance_m: float = Field(ge=0.01, le=10000)
    fps: float = Field(ge=0.01, le=240)
    bits_per_pixel_frame: float = Field(default=0.08, ge=0.001, le=8)
    bitrate_mbps: float | None = Field(default=None, ge=0.001, le=100000)
    target: DoriLevel | None = None
    switch_id: DesignId
    poe_w: float = Field(ge=0.01, le=1000)

    @model_validator(mode="after")
    def validate_target(self):
        if self.target is DoriLevel.BELOW_DETECTION:
            raise ValueError("Select a DORI target or leave it blank.")
        return self


class Switch(InputModel):
    id: DesignId
    model: Label
    poe_ports: int = Field(ge=1, le=512)
    poe_budget_w: float = Field(ge=0.01, le=100000)
    max_port_w: float = Field(ge=0.01, le=1000)


class Design(InputModel):
    name: Label
    retention_days: int = Field(default=30, ge=1, le=3650)
    recording_hours_per_day: float = Field(default=24, ge=0.01, le=24)
    storage_margin_percent: float = Field(default=20, ge=0, le=1000)
    switches: list[Switch] = Field(min_length=1, max_length=512)
    cameras: list[Camera] = Field(min_length=1, max_length=512)

    @model_validator(mode="after")
    def validate_assignments(self):
        switch_ids = {switch.id.casefold() for switch in self.switches}
        camera_ids = {camera.id.casefold() for camera in self.cameras}
        if len(switch_ids) != len(self.switches):
            raise ValueError("Switch IDs must be unique.")
        if len(camera_ids) != len(self.cameras):
            raise ValueError("Camera IDs must be unique.")
        for camera in self.cameras:
            if camera.switch_id.casefold() not in switch_ids:
                raise ValueError(f"Camera {camera.id} must reference an existing switch.")
        return self


class CameraResult(BaseModel):
    camera: Camera
    scene_width_m: float
    pixel_density_px_m: float
    dori: DoriLevel
    meets_target: bool | None
    bitrate_mbps: float
    bitrate_source: str
    storage_tb: float


class SwitchResult(BaseModel):
    switch: Switch
    used_ports: int
    spare_ports: int
    load_w: float
    spare_w: float
    cameras_over_port_limit: list[str]
    within_limits: bool


class DesignResult(BaseModel):
    name: str
    cameras: list[CameraResult]
    switches: list[SwitchResult]
    total_bitrate_mbps: float
    raw_storage_tb: float
    planned_storage_tb: float
    total_poe_load_w: float
