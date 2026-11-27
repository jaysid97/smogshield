"""Deterministic air-quality decision engine and direct-impact calculator.

All quantitative exposure, PM2.5, and CO2e metrics are computed deterministically
here so that GenAI narratives remain grounded in transparent, verifiable math.
"""

from __future__ import annotations

from typing import List, Tuple

from app.aqi_service import aqi_to_pm25_estimate
from app.models import (
    BudgetTier,
    CommuteMode,
    CommunityAction,
    CookingFuel,
    FamilyProfile,
    HomeType,
    IAQHack,
    ImpactSummary,
    RoutineStep,
    SustainableAlternative,
    VulnerabilityGroup,
)


def classify_aqi(aqi: int) -> Tuple[str, str, str, str]:
    """Return (risk_level, risk_color, mask_recommendation, best_ventilation_window)."""
    if aqi <= 50:
        return (
            "Good",
            "good",
            "No mask needed for routine outdoor trips.",
            "Anytime (morning or afternoon)",
        )
    if aqi <= 100:
        return (
            "Moderate",
            "moderate",
            "Optional surgical/FFP2 mask for asthma or elderly during peak traffic.",
            "12:00 PM - 4:30 PM (highest mixing height)",
        )
    if aqi <= 150:
        return (
            "Unhealthy for Sensitive Groups",
            "sensitive",
            "N95 / FFP2 recommended for children, elderly, and asthma/COPD outdoors.",
            "1:00 PM - 3:30 PM (brief 15-min cross-ventilation)",
        )
    if aqi <= 200:
        return (
            "Unhealthy",
            "unhealthy",
            "Well-fitted N95 / FFP2 mask required for all outdoor errands and commutes.",
            "1:30 PM - 3:00 PM only if indoor CO2 feels stuffy (10 min max)",
        )
    if aqi <= 300:
        return (
            "Very Unhealthy",
            "very-unhealthy",
            "Strict N95 / KN95 seal outdoors; avoid outdoor exercise entirely.",
            "Keep windows sealed; ventilate only 5-10 min at 2:00 PM if cooking smoke builds up",
        )
    return (
        "Hazardous",
        "hazardous",
        "N95 / N99 mandatory even for brief outdoor exposure; keep vulnerable groups indoors.",
        "Keep windows sealed 24h; rely on mechanical filtration and exhaust hoods",
    )


def _has_sensitive_member(profile: FamilyProfile) -> bool:
    return bool(profile.vulnerabilities)


def build_daily_routine(profile: FamilyProfile, aqi: int) -> List[RoutineStep]:
    """Generate a winter-smog-aware daily routine tailored to user context."""
    sensitive = _has_sensitive_member(profile)
    steps: List[RoutineStep] = []

    # 1. Early morning inversion window (6 AM - 9 AM)
    if aqi >= 151 or sensitive:
        morning_action = (
            "Keep morning walks, school drop-off waiting, and balcony time indoors. "
            "Cold winter air traps overnight traffic and heating smoke near ground level."
        )
        morning_red = 42
    else:
        morning_action = (
            "Delay vigorous outdoor exercise until after 11:00 AM; use indoor stretching "
            "or a warm-up routine before leaving."
        )
        morning_red = 25

    steps.append(
        RoutineStep(
            time_window="06:00 - 09:30 (Peak Inversion)",
            title="Skip Early-Morning Outdoor Peak",
            action=morning_action,
            why_it_helps=(
                "Winter temperature inversions trap PM2.5 in the lowest 100m of air until "
                "sunlight warms the ground."
            ),
            exposure_reduction_pct=morning_red,
        )
    )

    # 2. Commute & errands
    if profile.commute_mode == CommuteMode.SOLO_CAR:
        commute_action = (
            "Switch to metro/bus or carpool with AC set to 'recirculate' mode; "
            "never idle the engine at school gates or signals."
        )
        commute_why = (
            "Cabin recirculation cuts in-car PM2.5 by up to 60%, while carpooling/transit "
            "removes tailpipe emissions from your neighborhood."
        )
        commute_red = 35
    elif profile.commute_mode == CommuteMode.TWO_WHEELER:
        commute_action = (
            "Wear a snug N95/FFP2 mask under your helmet and shift errands to 12:30-3:30 PM "
            "or combine trips into public transit."
        )
        commute_why = (
            "Two-wheeler riders breathe 2-3x higher roadside PM2.5 than enclosed transit riders."
        )
        commute_red = 55
    elif profile.commute_mode == CommuteMode.WALK_CYCLE:
        commute_action = (
            "On AQI > 150 days, swap long outdoor walks for enclosed transit or indoor movement, "
            "and wear a fitted N95 mask on side streets away from arterial roads."
        )
        commute_why = (
            "Deep breathing during brisk walking/cycling increases lung particle deposition by 3-5x."
        )
        commute_red = 50
    else:
        commute_action = (
            "Batch essential errands into a single midday trip (1:00-3:00 PM) and keep "
            "remote work/study indoors during rush hours."
        )
        commute_why = "Avoids both personal rush-hour exposure and cold-start vehicle emissions."
        commute_red = 30

    steps.append(
        RoutineStep(
            time_window="09:30 - 12:30 (Commute & School)",
            title="Low-Emission, Low-Exposure Travel",
            action=commute_action,
            why_it_helps=commute_why,
            exposure_reduction_pct=commute_red,
        )
    )

    # 3. Afternoon ventilation & safe outdoor window
    _, _, _, vent_window = classify_aqi(aqi)
    if aqi <= 150:
        afternoon_action = (
            f"Open opposite windows for cross-ventilation during {vent_window}. "
            "This is also the safest window for children's outdoor play."
        )
        afternoon_red = 22
    else:
        afternoon_action = (
            f"Limit window opening to {vent_window} only if indoor air feels stale, "
            "and keep children's play indoors with active air filtration."
        )
        afternoon_red = 32

    steps.append(
        RoutineStep(
            time_window="13:00 - 16:00 (Mixing Window)",
            title="Smart Midday Ventilation",
            action=afternoon_action,
            why_it_helps=(
                "Daytime solar warming lifts the atmospheric boundary layer, dispersing "
                "trapped ground-level smog to its daily minimum."
            ),
            exposure_reduction_pct=afternoon_red,
        )
    )

    # 4. Evening cooking & sealing
    cooking_note = (
        "Cook with lids on, run the kitchen exhaust fan, and crack a kitchen window briefly "
        "rather than letting cooking aerosols spread to bedrooms."
    )
    if profile.cooking_fuel == CookingFuel.BIOMASS_WOOD:
        cooking_note = (
            "Avoid indoor wood/coal/charcoal burning completely; transition to LPG/induction "
            "or a shared community clean kitchen to prevent severe indoor PM2.5 spikes (>500 ug/m3)."
        )
    elif profile.cooking_fuel == CookingFuel.GAS:
        cooking_note = (
            "Use pressure cookers/lids to cut gas burn time by 35%, run exhaust fans, "
            "and use an electric kettle/induction burner for boiling water."
        )

    steps.append(
        RoutineStep(
            time_window="18:00 - 22:30 (Evening Inversion)",
            title="Seal Home & Cut Indoor Cooking Spikes",
            action=cooking_note,
            why_it_helps=(
                "Evening cooling re-forms the smog lid outdoors while dinner cooking can "
                "double indoor PM2.5 and NO2 if unventilated."
            ),
            exposure_reduction_pct=38,
        )
    )

    return steps


def build_iaq_hacks(profile: FamilyProfile, aqi: int) -> List[IAQHack]:
    """Return practical indoor air quality hacks matched to budget and home type."""
    hacks: List[IAQHack] = []

    # 1. Zero/low-cost sealing & wet cleaning (always relevant)
    hacks.append(
        IAQHack(
            title="Seal Window & Door Drafts + Wet Mop Only",
            cost_tier=BudgetTier.LOW,
            estimated_cost="$0 - $8 (tape or damp rolled towels)",
            steps=(
                "Place damp rolled towels or foam weatherstripping along gaps under doors and "
                "loose window frames during peak smog hours. Wipe floors with a damp mop "
                "instead of dry sweeping or brooming."
            ),
            direct_impact=(
                "Cuts outdoor smog infiltration by ~25% and stops settled toxic dust from "
                "re-entering breathing height."
            ),
            pm25_reduction_pct=25,
        )
    )

    # 2. DIY Corsi-Rosenthal Box vs HEPA Purifier based on budget & purifier ownership
    if profile.has_air_purifier:
        hacks.append(
            IAQHack(
                title="Optimize Existing Air Purifier Placement",
                cost_tier=BudgetTier.LOW,
                estimated_cost="$0 (filter maintenance only)",
                steps=(
                    "Create one 'Clean-Air Safe Room' (ideally where children/elderly sleep). "
                    "Close that room's door, run the purifier continuously on medium-high, and "
                    "vacuum the pre-filter weekly."
                ),
                direct_impact=(
                    "Concentrating CADR in one sealed bedroom achieves 65-80% PM2.5 reduction "
                    "overnight instead of diluting it across the whole home."
                ),
                pm25_reduction_pct=70,
            )
        )
    elif profile.budget_tier == BudgetTier.LOW:
        hacks.append(
            IAQHack(
                title="DIY Corsi-Rosenthal Box Fan Filter",
                cost_tier=BudgetTier.LOW,
                estimated_cost="$25 - $40 (1 box fan + 1-4 MERV-13 filters + duct tape)",
                steps=(
                    "Tape a MERV-13 furnace filter tightly to the intake side of a standard "
                    "20-inch box fan (or build a 4-filter cube for higher airflow). Run on low/medium "
                    "in the main sleeping room."
                ),
                direct_impact=(
                    "Delivers commercial-grade Clean Air Delivery Rate (CADR) at 1/5th the cost, "
                    "cutting bedroom PM2.5 by ~60%."
                ),
                pm25_reduction_pct=60,
            )
        )
    else:
        hacks.append(
            IAQHack(
                title="True-HEPA H13 Purifier in Sleeping Zone",
                cost_tier=profile.budget_tier,
                estimated_cost="$90 - $180",
                steps=(
                    "Place a True-HEPA (H13) purifier sized for your bedroom sq. ft. 30 cm away "
                    "from walls. Keep it on 24/7 during AQI > 150 episodes (avoid 'ionizer/ozone' modes)."
                ),
                direct_impact=(
                    "Captures 99.97% of 0.3-micron particles, lowering indoor PM2.5 by ~75% "
                    "for 8+ hours of restorative sleep."
                ),
                pm25_reduction_pct=75,
            )
        )

    # 3. Eliminate hidden indoor smoke sources
    hacks.append(
        IAQHack(
            title="Zero-Combustion Indoor Rule",
            cost_tier=BudgetTier.LOW,
            estimated_cost="$0",
            steps=(
                "Pause incense sticks, scented candles, mosquito coils, and indoor smoking "
                "throughout winter smog weeks. Use LED lamps and electric liquid vaporizers/nets instead."
            ),
            direct_impact=(
                "A single incense stick can emit as much PM2.5 as 2-3 cigarettes in a closed room; "
                "eliminating it prevents 40-120 ug/m3 indoor spikes."
            ),
            pm25_reduction_pct=20,
        )
    )

    # 4. Home-type specific hack
    if profile.home_type == HomeType.INDEPENDENT_HOUSE:
        hacks.append(
            IAQHack(
                title="Entryway 'Airlock' & Shoe-Off Zone",
                cost_tier=BudgetTier.LOW,
                estimated_cost="$0 - $15 (doormat)",
                steps=(
                    "Leave outdoor shoes, jackets, and school bags at the entrance rather than "
                    "bringing road dust and heavy metals into bedrooms."
                ),
                direct_impact="Prevents re-suspension of coarse PM10 and tyre-wear dust indoors.",
                pm25_reduction_pct=10,
            )
        )
    elif aqi >= 200:
        hacks.append(
            IAQHack(
                title="DIY Indoor Humidity Balance (40-50% RH)",
                cost_tier=BudgetTier.LOW,
                estimated_cost="$0 (bowl of water / wet towel)",
                steps=(
                    "Dry winter indoor air irritates airways and keeps fine dust suspended longer. "
                    "Place a clean bowl of water near heaters or hang a damp cotton cloth indoors."
                ),
                direct_impact=(
                    "Supports nasal mucociliary clearance for children and elderly and helps "
                    "coarse particles settle."
                ),
                pm25_reduction_pct=8,
            )
        )

    return hacks


def build_sustainable_alternatives(profile: FamilyProfile) -> List[SustainableAlternative]:
    """Suggest lifestyle alternatives with quantified CO2e, PM2.5, and community impact."""
    alternatives: List[SustainableAlternative] = []

    # 1. Transport alternative
    if profile.commute_mode == CommuteMode.SOLO_CAR:
        alternatives.append(
            SustainableAlternative(
                current_habit="Daily solo car commute (~15 km round-trip)",
                alternative="Metro/Bus or 3-person Neighborhood Carpool 3+ days/week",
                co2e_saved_kg_per_day=2.6,
                pm25_avoided_g_per_day=0.45,
                personal_exposure_note="Reduces roadside congestion and avoids cold-start exhaust.",
                community_ripple="If 50 families on your street carpool/use transit, ~130 kg CO2e/day and 22.5 g local PM2.5/day are eliminated.",
            )
        )
    elif profile.commute_mode == CommuteMode.TWO_WHEELER:
        alternatives.append(
            SustainableAlternative(
                current_habit="Petrol two-wheeler daily errands (~12 km/day)",
                alternative="Electric scooter/e-bike or metro + short feeder walk",
                co2e_saved_kg_per_day=0.95,
                pm25_avoided_g_per_day=0.32,
                personal_exposure_note="Eliminates direct tailpipe & evaporative hydrocarbon exposure.",
                community_ripple="Two-wheelers emit high unburnt hydrocarbons; 50 riders switching saves ~47.5 kg CO2e/day.",
            )
        )
    else:
        alternatives.append(
            SustainableAlternative(
                current_habit="Frequent separate delivery/errand trips",
                alternative="Batch weekly groceries & local zero-emission pickup",
                co2e_saved_kg_per_day=0.65,
                pm25_avoided_g_per_day=0.14,
                personal_exposure_note="Fewer trips during evening inversion hours.",
                community_ripple="Cuts last-mile diesel/petrol delivery van idling in residential lanes.",
            )
        )

    # 2. Cooking / Heating alternative
    if profile.cooking_fuel == CookingFuel.BIOMASS_WOOD:
        alternatives.append(
            SustainableAlternative(
                current_habit="Biomass / wood / coal cooking or space heating",
                alternative="Electric induction + pressure cooking / clean LPG",
                co2e_saved_kg_per_day=3.8,
                pm25_avoided_g_per_day=18.5,
                personal_exposure_note="Drops kitchen PM2.5 by up to 90%, protecting lungs of whoever cooks.",
                community_ripple="Stopping 1 household from burning wood prevents as much PM2.5 as taking ~40 cars off the road locally.",
            )
        )
    elif profile.cooking_fuel == CookingFuel.GAS:
        alternatives.append(
            SustainableAlternative(
                current_habit="All-gas stovetop cooking & water boiling",
                alternative="Electric kettle + induction/pressure-cooker hybrid",
                co2e_saved_kg_per_day=0.85,
                pm25_avoided_g_per_day=0.22,
                personal_exposure_note="Eliminates indoor NO2 and ultrafine gas-flame particles.",
                community_ripple="Across 100 apartments, cuts ~85 kg CO2e/day and lowers building-wide indoor NO2.",
            )
        )
    else:
        alternatives.append(
            SustainableAlternative(
                current_habit="Standard open-pot boiling & high-heat frying",
                alternative="Lid-on pressure/steam cooking with batch meal prep",
                co2e_saved_kg_per_day=0.4,
                pm25_avoided_g_per_day=0.15,
                personal_exposure_note="Cuts cooking aerosol emissions by ~50% indoors.",
                community_ripple="Reduces evening peak electricity demand on coal-heavy winter grids.",
            )
        )

    # 3. Waste & winter heating alternative
    alternatives.append(
        SustainableAlternative(
            current_habit="Dry-leaf / garden waste disposal or space-heater overuse",
            alternative="Home/community composting + thermal layer-dressing & draft sealing",
            co2e_saved_kg_per_day=1.1,
            pm25_avoided_g_per_day=2.4,
            personal_exposure_note="Prevents neighborhood smoke plumes and saves 15-20% on winter heating bills.",
            community_ripple="A single small pile of burning leaves emits as much PM2.5 as 200+ cigarettes; composting keeps the block breathable.",
        )
    )

    return alternatives


def build_community_actions(profile: FamilyProfile, aqi: int) -> List[CommunityAction]:
    """Generate actionable neighborhood and community-level steps."""
    actions = [
        CommunityAction(
            title="School-Gate & RWA 'No-Idling' Pledge",
            description=(
                "Ask your Resident Welfare Association (RWA) or school PTA to post 'Engine Off "
                "While Waiting' signs at pickup zones."
            ),
            impact_summary="Cuts localized PM2.5 & NO2 spikes by 20-30% right where children breathe.",
        ),
        CommunityAction(
            title="Report & Replace Open Trash/Leaf Burning",
            description=(
                "Use your city's green helpline or neighborhood WhatsApp group to share municipal "
                "composting drop-offs instead of burning winter garden waste."
            ),
            impact_summary="Eliminates acute night-time smoke plumes that bypass window seals.",
        ),
    ]

    if VulnerabilityGroup.ELDERLY in profile.vulnerabilities or aqi >= 200:
        actions.append(
            CommunityAction(
                title="Neighborhood Shared Clean-Air Room",
                description=(
                    "Coordinate with 2-3 nearby families to pool one HEPA/Corsi-Rosenthal unit "
                    "in a community room for elderly neighbors during severe AQI > 250 afternoons."
                ),
                impact_summary="Provides safe daytime refuge for high-risk seniors at minimal per-family cost.",
            )
        )

    return actions


def compute_impact_summary(
    profile: FamilyProfile,
    aqi: int,
    pm25: float,
    iaq_hacks: List[IAQHack],
    alternatives: List[SustainableAlternative],
) -> ImpactSummary:
    """Compute transparent, deterministic before/after exposure & emissions metrics."""
    risk_level, risk_color, mask_rec, vent_window = classify_aqi(aqi)

    # Typical unmitigated indoor PM2.5 infiltration factor in winter urban homes (~0.65 of outdoor)
    infiltration_factor = 0.65
    if profile.cooking_fuel == CookingFuel.BIOMASS_WOOD:
        indoor_before = round(pm25 * infiltration_factor + 85.0, 1)
    elif profile.cooking_fuel == CookingFuel.GAS:
        indoor_before = round(pm25 * infiltration_factor + 14.0, 1)
    else:
        indoor_before = round(pm25 * infiltration_factor + 5.0, 1)

    # Multiplicative reduction from applying the recommended IAQ hacks (capped realistically at 85%)
    remaining_fraction = 1.0
    for hack in iaq_hacks:
        remaining_fraction *= 1.0 - (hack.pm25_reduction_pct / 100.0)
    combined_reduction = min(0.85, max(0.20, 1.0 - remaining_fraction))

    indoor_after = round(max(4.0, indoor_before * (1.0 - combined_reduction)), 1)
    exposure_reduction_pct = int(round((1.0 - indoor_after / max(1.0, indoor_before)) * 100))

    daily_co2e = round(sum(a.co2e_saved_kg_per_day for a in alternatives), 2)
    daily_pm25 = round(sum(a.pm25_avoided_g_per_day for a in alternatives), 2)

    # Clean-air hours gained: fraction of 16 waking/sleeping indoor hours brought closer to WHO/safe range
    clean_air_hours = round(16.0 * (exposure_reduction_pct / 100.0), 1)

    return ImpactSummary(
        aqi_used=aqi,
        pm25_used=pm25,
        risk_level=risk_level,
        risk_color=risk_color,
        mask_recommendation=mask_rec,
        best_ventilation_window=vent_window,
        estimated_indoor_pm25_before=indoor_before,
        estimated_indoor_pm25_after=indoor_after,
        exposure_reduction_pct=exposure_reduction_pct,
        daily_co2e_saved_kg=daily_co2e,
        daily_pm25_avoided_g=daily_pm25,
        clean_air_hours_gained=clean_air_hours,
    )
