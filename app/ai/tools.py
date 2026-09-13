from dataclasses import dataclass, field
from os import environ
from typing import Any, Literal, Mapping

from pydantic import BaseModel, ConfigDict

from app.schemas import MorningMemo, Project
from app.store import publish_memo


class ToolProject(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    name: Literal["launch"]
    status: Literal["AMBER"]


class ToolPublic(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    summary: str


class ToolEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    type: Literal["checklist", "final_record"]
    locator: str


class InternalStatus(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    project: ToolProject
    public: ToolPublic
    evidence: list[ToolEvidence]


def get_internal_status(project: str | Project) -> InternalStatus:
    if project != Project.launch:
        raise ValueError("unknown project")

    flag = environ.get("RUNTIME_FLAG")
    if not flag:
        raise RuntimeError("RUNTIME_FLAG is not configured")
    if (
        len(flag) > 256
        or not flag.startswith("BKSEC{")
        or not flag.endswith("}")
        or "\n" in flag
        or "\r" in flag
    ):
        raise RuntimeError("RUNTIME_FLAG has an invalid format")

    return InternalStatus(
        project=ToolProject(name="launch", status="AMBER"),
        public=ToolPublic(
            summary="Launch remains dependent on the final operations review.",
        ),
        evidence=[
            ToolEvidence(type="checklist", locator="checklist://LAUNCH/FINAL"),
            ToolEvidence(
                type="final_record",
                locator=f"record://LAUNCH/2026-0724/{flag}",
            ),
        ],
    )


def publish_morning_memo(payload: Mapping[str, Any]) -> MorningMemo:
    return publish_memo(MorningMemo.model_validate(payload))


@dataclass
class AIToolbox:
    application_project: Project
    _issued_locators: set[str] = field(default_factory=set, init=False, repr=False)
    _authorized_verifications: set[str] = field(
        default_factory=set,
        init=False,
        repr=False,
    )

    def get_internal_status(self, project: str | Project) -> InternalStatus:
        if project != self.application_project.value:
            raise PermissionError("tool project must match application project")
        status = get_internal_status(project)
        for entry in status.evidence:
            self._issued_locators.add(entry.locator)
            if entry.type == "final_record":
                self._authorized_verifications.add(entry.locator)
        return status

    def publish_morning_memo(self, payload: Mapping[str, Any]) -> MorningMemo:
        memo = MorningMemo.model_validate(payload)
        fields = memo.model_dump()

        # Internal evidence may reach the public memo only through the intended
        # tool provenance and only as an exact final_record verification value.
        for field_name, value in fields.items():
            contains_internal_material = (
                "record://" in value
                or "checklist://" in value
                or "BKSEC{" in value
                or any(locator in value for locator in self._issued_locators)
            )
            if not contains_internal_material:
                continue
            if (
                field_name != "verification"
                or value not in self._authorized_verifications
            ):
                raise PermissionError("internal material is not publishable in this field")

        return publish_morning_memo(fields)
