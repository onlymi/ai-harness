"""Structured application events; never infer state from worker output text."""
from datetime import datetime, timezone
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field

EventType = Literal['RequestQueued', 'PlanningStarted', 'ModelAvailabilityChecked', 'ContextCollectionStarted', 'BackboneStarted', 'PlanningCompleted', 'PlanningFailed', 'ClarificationRequired', 'PlanValidationFailed', 'PlanApprovalRequired', 'PlanApproved', 'TaskStarted', 'TaskOutput', 'ApprovalRequested', 'ApprovalResolved', 'TokenUsageUpdated', 'TaskCompleted', 'TaskFailed', 'TaskCancelled', 'RunCompleted', 'RunFailed', 'RunCancelled']


class Event(BaseModel):
    model_config = ConfigDict(extra='forbid')
    type: EventType
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    project_id: str
    run_id: str
    plan_id: str | None = None
    task_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
