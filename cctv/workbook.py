from collections import Counter
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from cctv.models import Design, DesignResult


def add_table(sheet, headers, rows):
    sheet.append(headers)
    for row, values in enumerate(rows, start=2):
        for column, value in enumerate(values, 1):
            cell = sheet.cell(row=row, column=column, value=value)
            if isinstance(value, str):
                cell.data_type = "s"
            if isinstance(value, float):
                cell.number_format = "0.00####"
            if row % 2 == 0:
                cell.fill = PatternFill("solid", fgColor="EFF5F8")

    for header in sheet[1]:
        header.fill = PatternFill("solid", fgColor="172F42")
        header.font = Font(bold=True, color="FFFFFF")
        header.alignment = Alignment(vertical="center")
    for column in sheet.columns:
        width = max(len(str(cell.value)) for cell in column if cell.value is not None)
        sheet.column_dimensions[get_column_letter(column[0].column)].width = min(54, width + 3)
    sheet.row_dimensions[1].height = 25
    sheet.freeze_panes = "B2"
    sheet.auto_filter.ref = sheet.dimensions


def camera_rows(result: DesignResult):
    target_check = {True: "Meets target", False: "Below target", None: "—"}
    for row in result.cameras:
        camera = row.camera
        yield (
            camera.id, camera.location, camera.model, camera.width_px, camera.height_px,
            camera.hfov_deg, camera.distance_m, row.scene_width_m, row.pixel_density_px_m,
            row.dori.value, camera.target.value if camera.target else None,
            target_check[row.meets_target], camera.fps, camera.bits_per_pixel_frame,
            row.bitrate_mbps, row.bitrate_source, row.storage_tb, camera.switch_id, camera.poe_w,
        )


def boq_rows(design: Design, result: DesignResult):
    cameras = Counter(camera.model for camera in design.cameras)
    for model, quantity in sorted(cameras.items()):
        yield "Camera", model, quantity, "ea", None

    switches = Counter(
        (switch.model, switch.poe_ports, switch.poe_budget_w, switch.max_port_w)
        for switch in design.switches
    )
    for (model, ports, budget, port_limit), quantity in sorted(switches.items()):
        specification = f"{ports} PoE ports, {budget:g} W total, {port_limit:g} W/port"
        yield "PoE switch", model, quantity, "ea", specification

    yield (
        "Recording storage", "Usable capacity across recording system",
        result.planned_storage_tb, "TB", "Calculated minimum including storage margin",
    )


def build_workbook(design: Design, result: DesignResult) -> BytesIO:
    book = Workbook()
    book.properties.creator = "CCTV Design Toolkit"
    summary = book.active
    summary.title = "Design Summary"
    add_table(summary, ("Metric", "Value", "Unit"), [
        ("Project", design.name, None),
        ("Coverage basis", "IEC 62676-4:2014 DORI thresholds", None),
        ("Retention", design.retention_days, "days"),
        ("Recording per day", design.recording_hours_per_day, "h"),
        ("Storage margin", design.storage_margin_percent, "%"),
        ("Cameras", len(design.cameras), "ea"),
        ("Aggregate bitrate", result.total_bitrate_mbps, "Mbps"),
        ("Raw storage", result.raw_storage_tb, "TB"),
        ("Planned usable storage", result.planned_storage_tb, "TB"),
        ("Total camera PoE demand", result.total_poe_load_w, "W"),
    ])
    add_table(book.create_sheet("Camera Schedule"), (
        "Camera ID", "Location", "Camera model", "Width (px)", "Height (px)", "HFOV (°)",
        "Distance (m)", "Scene width (m)", "Density (px/m)", "Achieved DORI", "Target DORI",
        "Coverage check", "FPS", "Bits/px/frame", "Bitrate (Mbps)", "Bitrate source",
        "Raw storage (TB)", "Switch ID", "PoE demand (W)",
    ), camera_rows(result))
    add_table(book.create_sheet("Bill of Quantities"), (
        "Item type", "Model or requirement", "Quantity", "Unit", "Specification",
    ), boq_rows(design, result))
    add_table(book.create_sheet("PoE Budget"), (
        "Switch ID", "Model", "Used ports", "Available ports", "Spare ports", "Load (W)",
        "Budget (W)", "Spare (W)", "Max per port (W)", "Cameras over port limit", "Status",
    ), (
        (
            row.switch.id, row.switch.model, row.used_ports, row.switch.poe_ports, row.spare_ports,
            row.load_w, row.switch.poe_budget_w, row.spare_w, row.switch.max_port_w,
            ", ".join(row.cameras_over_port_limit), "Within limits" if row.within_limits else "Review required",
        )
        for row in result.switches
    ))
    output = BytesIO()
    book.save(output)
    output.seek(0)
    return output
