import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pymongo.errors import PyMongoError

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database.connection import report_collection
from app.schemas.student_schema import StudentReportRequest
from app.services.report_service import OUTPUT_DIR, generate_all_reports

app = FastAPI(
    title="Student Report Generator API",
    version="1.0.0",
    description="Backend API to generate Excel, CSV and PDF reports from student data",
)

SUPPORTED_FORMATS = {
    "excel": (
        "students.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ),
    "csv": ("students.csv", "text/csv"),
    "pdf": ("students.pdf", "application/pdf"),
}


def _download_urls(report_id: str) -> dict[str, str]:
    return {
        file_type: f"/reports/{report_id}/download/{file_type}"
        for file_type in SUPPORTED_FORMATS
    }


def _serialize_report(document: dict) -> dict:
    return {
        "report_id": document["report_id"],
        "created_at": document["created_at"].isoformat(),
        "students": document["students"],
        "files": {
            file_type: file_name
            for file_type, (file_name, _) in SUPPORTED_FORMATS.items()
            if file_type in document.get("files", {})
        },
        "download_urls": _download_urls(document["report_id"]),
    }


def _canonical_report_id(report_id: str) -> str:
    try:
        return str(UUID(report_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Report not found") from exc


@app.post("/reports")
def create_report(payload: StudentReportRequest) -> dict:
    report_id = str(uuid4())
    records = [student.model_dump() for student in payload.students]
    try:
        files = generate_all_reports(records, report_id)
        document = {
            "report_id": report_id,
            "created_at": datetime.now(timezone.utc),
            "students": records,
            "files": {file_type: str(path) for file_type, path in files.items()},
        }
        report_collection.insert_one(document)
    except PyMongoError as exc:
        raise HTTPException(
            status_code=503, detail="Unable to save report metadata to MongoDB"
        ) from exc
    except OSError as exc:
        raise HTTPException(
            status_code=500, detail="Unable to generate report files"
        ) from exc

    return {
        "report_id": report_id,
        "message": "Reports generated successfully",
        "download_urls": _download_urls(report_id),
    }


@app.get("/reports")
def list_reports() -> list[dict]:
    try:
        documents = report_collection.find().sort("created_at", -1)
        return [_serialize_report(document) for document in documents]
    except PyMongoError as exc:
        raise HTTPException(
            status_code=503, detail="Unable to retrieve reports from MongoDB"
        ) from exc


@app.get("/reports/{report_id}")
def get_report(report_id: str) -> dict:
    report_id = _canonical_report_id(report_id)
    try:
        document = report_collection.find_one({"report_id": report_id})
    except PyMongoError as exc:
        raise HTTPException(
            status_code=503, detail="Unable to retrieve report from MongoDB"
        ) from exc
    if document is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return _serialize_report(document)


@app.put("/reports/{report_id}")
def update_report(report_id: str, payload: StudentReportRequest) -> dict:
    report_id = _canonical_report_id(report_id)
    try:
        existing_report = report_collection.find_one({"report_id": report_id})
    except PyMongoError as exc:
        raise HTTPException(
            status_code=503, detail="Unable to retrieve report from MongoDB"
        ) from exc
    if existing_report is None:
        raise HTTPException(status_code=404, detail="Report not found")

    records = [student.model_dump() for student in payload.students]
    try:
        files = generate_all_reports(records, report_id)
        result = report_collection.update_one(
            {"report_id": report_id},
            {
                "$set": {
                    "students": records,
                    "files": {
                        file_type: str(path) for file_type, path in files.items()
                    },
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )
    except PyMongoError as exc:
        raise HTTPException(
            status_code=503, detail="Unable to update report in MongoDB"
        ) from exc
    except OSError as exc:
        raise HTTPException(
            status_code=500, detail="Unable to generate updated report files"
        ) from exc

    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Report not found")
    return {
        "report_id": report_id,
        "message": "Report updated successfully",
        "download_urls": _download_urls(report_id),
    }


@app.delete("/reports/{report_id}")
def delete_report(report_id: str) -> dict[str, str]:
    report_id = _canonical_report_id(report_id)
    try:
        result = report_collection.delete_one({"report_id": report_id})
    except PyMongoError as exc:
        raise HTTPException(
            status_code=503, detail="Unable to delete report from MongoDB"
        ) from exc
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Report not found")

    report_folder = OUTPUT_DIR / report_id
    try:
        if report_folder.is_dir():
            shutil.rmtree(report_folder)
    except OSError as exc:
        raise HTTPException(
            status_code=500,
            detail="Report was deleted, but its generated files could not be removed",
        ) from exc

    return {"report_id": report_id, "message": "Report deleted successfully"}


@app.get("/reports/{report_id}/download/{file_type}")
def download_report(report_id: str, file_type: str) -> FileResponse:
    report_id = _canonical_report_id(report_id)
    if file_type not in SUPPORTED_FORMATS:
        raise HTTPException(status_code=404, detail="Unsupported report format")
    try:
        document = report_collection.find_one({"report_id": report_id})
    except PyMongoError as exc:
        raise HTTPException(
            status_code=503, detail="Unable to retrieve report from MongoDB"
        ) from exc
    if document is None:
        raise HTTPException(status_code=404, detail="Report not found")
    if file_type not in document.get("files", {}):
        raise HTTPException(status_code=404, detail="Report file not found")

    file_name, media_type = SUPPORTED_FORMATS[file_type]
    file_path = OUTPUT_DIR / report_id / file_name
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Report file not found")
    return FileResponse(file_path, media_type=media_type, filename=file_name)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "Application is running"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("PORT", "8000")))
