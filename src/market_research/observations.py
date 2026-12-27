"""Evidence contract for the target and ranked rivals."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator


class Observation(BaseModel):
    model_config = ConfigDict(
        frozen=True, extra="forbid", str_strip_whitespace=True, str_min_length=1
    )
    entity: str
    role: Literal["target", "rival"]
    metric: Literal["price", "feature", "event"]
    raw_value: str | int | None
    unit: str | None = None
    currency: str | None = None
    geography: str
    plan: str | None = None
    billing_period: str | None = None
    observed: date
    source_ids: tuple[str, ...] = ()
    status: Literal[
        "verified", "unknown", "contact sales", "conflicting", "unavailable"
    ]

    @model_validator(mode="after")
    def check_support(self):
        if self.status != "unknown" and not self.source_ids:
            raise ValueError("Cite evidence for reported observations.")
        if self.status == "verified" and self.raw_value is None:
            raise ValueError("Verified observations need a value.")
        if (
            self.status == "verified"
            and self.metric == "price"
            and not all((self.unit, self.currency, self.plan, self.billing_period))
        ):
            raise ValueError(
                "Price comparisons require a unit, currency, plan and billing period."
            )
        return self
