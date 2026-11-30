from pydantic import BaseModel, ConfigDict, Field


class Student(BaseModel):
    name: str = Field(min_length=1)
    age: int = Field(ge=1, le=120)
    gender: str = Field(min_length=1)
    course: str = Field(min_length=1)

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class StudentReportRequest(BaseModel):
    students: list[Student] = Field(
        min_length=10,
        max_length=10,
        description="Provide exactly 10 student records.",
    )

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)