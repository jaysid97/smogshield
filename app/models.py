"""Pydantic data models for SmogShield with strict input validation."""

from __future__ import annotations

from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class HomeType(str, Enum):
    APARTMENT = "apartment"
    INDEPENDENT_HOUSE = "independent_house"
    SHARED_HOUSING = "shared_housing"


class CookingFuel(str, Enum):
    GAS = "gas"
    INDUCTION = "induction"
    BIOMASS_WOOD = "biomass_wood"
    MIXED = "mixed"


class CommuteMode(str, Enum):
    SOLO_CAR = "solo_car"
    TWO_WHEELER = "two_wheeler"
    PUBLIC_TRANSIT = "public_transit"
    WALK_CYCLE = "walk_cycle"
    WORK_FROM_HOME = "work_from_home"


class BudgetTier(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class VulnerabilityGroup(str, Enum):
    INFANTS_CHILDREN = "infants_children"
    ELDERLY = "elderly"
    ASTHMA_COPD = "asthma_copd"
    PREGNANT = "pregnant"
    OUTDOOR_WORKERS = "outdoor_workers"


class FamilyProfile(BaseModel):
    """User context describing location, household vulnerabilities, and lifestyle."""

    city: str = Field(..., min_length=2, max_length=80, description="City or neighborhood name")
    aqi: Optional[int] = Field(
        default=None, ge=0, le=999, description="Current US AQI (0-999). Auto-fetched if omitted."
    )
    pm25: Optional[float] = Field(
        default=None, ge=0.0, le=1000.0, description="PM2.5 concentration in ug/m3"
    )
    household_size: int = Field(default=4, ge=1, le=20)
    vulnerabilities: List[VulnerabilityGroup] = Field(default_factory=list, max_length=5)
    home_type: HomeType = Field(default=HomeType.APARTMENT)
    cooking_fuel: CookingFuel = Field(default=CookingFuel.GAS)
    commute_mode: CommuteMode = Field(default=CommuteMode.SOLO_CAR)
    budget_tier: BudgetTier = Field(default=BudgetTier.MEDIUM)
    has_air_purifier: bool = Field(default=False)

    @field_validator("city")
    @classmethod
    def sanitize_city(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("City name cannot be empty")
        return cleaned


class RoutineStep(BaseModel):
    time_window: str
    title: str
    action: str
    why_it_helps: str
    exposure_reduction_pct: int = Field(ge=0, le=100)


class IAQHack(BaseModel):
    title: str
    cost_tier: BudgetTier
    estimated_cost: str
    steps: str
    direct_impact: str
    pm25_reduction_pct: int = Field(ge=0, le=100)


class SustainableAlternative(BaseModel):
    current_habit: str
    alternative: str
    co2e_saved_kg_per_day: float = Field(ge=0.0)
    pm25_avoided_g_per_day: float = Field(ge=0.0)
    personal_exposure_note: str
    community_ripple: str


class CommunityAction(BaseModel):
    title: str
    description: str
    impact_summary: str


class ImpactSummary(BaseModel):
    aqi_used: int
    pm25_used: float
    risk_level: str
    risk_color: str
    mask_recommendation: str
    best_ventilation_window: str
    estimated_indoor_pm25_before: float
    estimated_indoor_pm25_after: float
    exposure_reduction_pct: int
    daily_co2e_saved_kg: float
    daily_pm25_avoided_g: float
    clean_air_hours_gained: float


class PlanResponse(BaseModel):
    city: str
    aqi_source: str
    ai_mode: str
    ai_summary: str
    impact: ImpactSummary
    daily_routine: List[RoutineStep]
    iaq_hacks: List[IAQHack]
    sustainable_alternatives: List[SustainableAlternative]
    community_actions: List[CommunityAction]


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=600)
    profile: FamilyProfile

    @field_validator("question")
    @classmethod
    def sanitize_question(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("Question cannot be empty")
        return cleaned


class ChatResponse(BaseModel):
    answer: str
    ai_mode: str
    key_takeaways: List[str]
    aqi_context: int
