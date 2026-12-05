from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from cctv.calculations import calculate_design
from cctv.models import Design, DesignResult
from cctv.workbook import build_workbook


ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "web"
EXAMPLE = ROOT / "examples" / "warehouse-site.json"
EXCEL_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

app = FastAPI(title="CCTV Design Toolkit", version="1.0.0")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, exc: RequestValidationError):
    detail = [{key: error[key] for key in ("loc", "msg", "type")} for error in exc.errors()]
    return JSONResponse({"detail": detail}, status_code=422)


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/example", response_model=Design)
def example():
    return Design.model_validate_json(EXAMPLE.read_text(encoding="utf-8"))


@app.post("/api/calculate", response_model=DesignResult)
def calculate(design: Design):
    return calculate_design(design)


@app.post("/api/export", response_class=Response, responses={200: {"content": {
    EXCEL_MEDIA_TYPE: {"schema": {"type": "string", "format": "binary"}},
}}})
def export(design: Design):
    output = build_workbook(design, calculate_design(design))
    return Response(
        output.getvalue(),
        media_type=EXCEL_MEDIA_TYPE,
        headers={"Content-Disposition": 'attachment; filename="cctv-design.xlsx"'},
    )
