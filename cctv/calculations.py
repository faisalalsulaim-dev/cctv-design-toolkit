from collections import defaultdict
from math import fsum, isclose, radians, tan

from cctv.models import (
    DORI_THRESHOLDS, Camera, CameraResult, Design, DesignResult, DoriLevel,
    Switch, SwitchResult,
)


def covers(value: float, minimum: float) -> bool:
    # Treat floating-point noise at an exact boundary as equality.
    return value >= minimum or isclose(value, minimum, rel_tol=1e-12)


def classify_dori(pixel_density: float) -> DoriLevel:
    for level, threshold in reversed(DORI_THRESHOLDS.items()):
        if covers(pixel_density, threshold):
            return level
    return DoriLevel.BELOW_DETECTION


def calculate_camera(camera: Camera, recording_seconds: float) -> CameraResult:
    scene_width = 2 * camera.distance_m * tan(radians(camera.hfov_deg / 2))
    pixel_density = camera.width_px / scene_width
    estimated_mbps = (
        camera.width_px * camera.height_px * camera.fps * camera.bits_per_pixel_frame
    ) / 1_000_000
    has_override = camera.bitrate_mbps is not None
    bitrate = camera.bitrate_mbps if has_override else estimated_mbps
    return CameraResult(
        camera=camera,
        scene_width_m=scene_width,
        pixel_density_px_m=pixel_density,
        dori=classify_dori(pixel_density),
        meets_target=covers(pixel_density, DORI_THRESHOLDS[camera.target]) if camera.target else None,
        bitrate_mbps=bitrate,
        bitrate_source="Entered" if has_override else "Estimated",
        storage_tb=bitrate * recording_seconds / 8_000_000,
    )


def calculate_switch(switch: Switch, cameras: list[Camera]) -> SwitchResult:
    load = fsum(camera.poe_w for camera in cameras)
    used_ports = len(cameras)
    over_port_limit = [
        camera.id for camera in cameras if not covers(switch.max_port_w, camera.poe_w)
    ]
    return SwitchResult(
        switch=switch,
        used_ports=used_ports,
        spare_ports=switch.poe_ports - used_ports,
        load_w=load,
        spare_w=switch.poe_budget_w - load,
        cameras_over_port_limit=over_port_limit,
        within_limits=(
            covers(switch.poe_budget_w, load)
            and used_ports <= switch.poe_ports
            and not over_port_limit
        ),
    )


def calculate_design(design: Design) -> DesignResult:
    recording_seconds = design.retention_days * design.recording_hours_per_day * 3600
    cameras = [calculate_camera(camera, recording_seconds) for camera in design.cameras]
    by_switch = defaultdict(list)
    for camera in design.cameras:
        by_switch[camera.switch_id.casefold()].append(camera)
    switches = [
        calculate_switch(switch, by_switch[switch.id.casefold()]) for switch in design.switches
    ]
    raw_storage = fsum(row.storage_tb for row in cameras)
    return DesignResult(
        name=design.name,
        cameras=cameras,
        switches=switches,
        total_bitrate_mbps=fsum(row.bitrate_mbps for row in cameras),
        raw_storage_tb=raw_storage,
        planned_storage_tb=raw_storage * (1 + design.storage_margin_percent / 100),
        total_poe_load_w=fsum(row.load_w for row in switches),
    )
