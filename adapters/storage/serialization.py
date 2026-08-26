import hashlib
import json
from typing import TypeVar

import yaml
from pydantic import BaseModel

ModelT = TypeVar("ModelT", bound=BaseModel)


def _canonical_data(model: BaseModel) -> dict[str, object]:
    return model.model_dump(mode="json")


def serialize_model(model: BaseModel) -> str:
    return yaml.safe_dump(
        _canonical_data(model),
        allow_unicode=True,
        default_flow_style=False,
        sort_keys=True,
    )


def deserialize_model(content: str, model_type: type[ModelT]) -> ModelT:
    data = yaml.safe_load(content)
    if not isinstance(data, dict):
        raise ValueError("canonical YAML must contain an object mapping")
    return model_type.model_validate(data)


def semantic_hash(model: BaseModel) -> str:
    payload = json.dumps(
        _canonical_data(model),
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()
