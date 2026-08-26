from datetime import datetime
from enum import StrEnum

from pydantic import Field

from core.domain.common import DomainObject, Relation, StrictModel
from core.domain.ids import ProjectId, SourceId


class SourceType(StrEnum):
    ARTICLE = "article"
    PDF = "pdf"
    VIDEO = "video"
    COURSE = "course"
    REPOSITORY = "repo"
    CHAT = "chat"
    IMAGE = "image"
    NOTE = "note"
    FILE = "file"
    FOLDER = "folder"
    URL = "url"


class SourceStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"
    FAILED = "failed"


class SourceProcessingStatus(StrictModel):
    parsed: bool = False
    indexed: bool = False
    knowledge_extracted: bool = False


class AcquisitionDetails(StrictModel):
    method: str = "user_upload"
    original_source: str = ""
    license_note: str = ""


class Source(DomainObject):
    id: SourceId
    type: SourceType
    title: str = Field(min_length=1)
    source_uri: str = ""
    local_path: str = Field(min_length=1)
    ingested_at: datetime
    author: str = ""
    published_at: datetime | None = None
    language: str = "zh-CN"
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    mime_type: str = Field(min_length=1)
    project_id: ProjectId | None = None
    processing: SourceProcessingStatus = Field(default_factory=SourceProcessingStatus)
    acquisition: AcquisitionDetails = Field(default_factory=AcquisitionDetails)
    relations: list[Relation] = Field(default_factory=list)
    status: SourceStatus = SourceStatus.ACTIVE
