"""Unit tests for the SmogShield deterministic decision & impact engine."""

import unittest

from app.aqi_service import aqi_to_pm25_estimate
from app.engine import (
    build_community_actions,
    build_daily_routine,
    build_iaq_hacks,
    build_sustainable_alternatives,
    classify_aqi,
    compute_impact_summary,
)
from app.models import (
    BudgetTier,
    CommuteMode,
    CookingFuel,
    FamilyProfile,
    HomeType,
    VulnerabilityGroup,
)


class TestEngine(unittest.TestCase):
    def test_classify_aqi_tiers(self):
        self.assertEqual(classify_aqi(35)[0], "Good")
        self.assertEqual(classify_aqi(85)[0], "Moderate")
        self.assertEqual(classify_aqi(130)[0], "Unhealthy for Sensitive Groups")
        self.assertEqual(classify_aqi(180)[0], "Unhealthy")
        self.assertEqual(classify_aqi(260)[0], "Very Unhealthy")
        self.assertEqual(classify_aqi(380)[0], "Hazardous")

    def test_low_budget_recommends_corsi_rosenthal_diy(self):
        profile = FamilyProfile(
            city="Delhi",
            aqi=320,
            budget_tier=BudgetTier.LOW,
            has_air_purifier=False,
        )
        hacks = build_iaq_hacks(profile, 320)
        titles = [h.title for h in hacks]
        self.assertTrue(any("Corsi-Rosenthal" in t for t in titles))

    def test_existing_purifier_recommends_safe_room(self):
        profile = FamilyProfile(
            city="Lahore",
            aqi=290,
            budget_tier=BudgetTier.MEDIUM,
            has_air_purifier=True,
        )
        hacks = build_iaq_hacks(profile, 290)
        titles = [h.title for h in hacks]
        self.assertTrue(any("Optimize Existing Air Purifier" in t for t in titles))

    def test_biomass_cooking_and_impact_calculation(self):
        profile = FamilyProfile(
            city="Patna",
            aqi=285,
            cooking_fuel=CookingFuel.BIOMASS_WOOD,
            commute_mode=CommuteMode.TWO_WHEELER,
            home_type=HomeType.INDEPENDENT_HOUSE,
            vulnerabilities=[VulnerabilityGroup.INFANTS_CHILDREN, VulnerabilityGroup.ELDERLY],
        )
        pm25 = aqi_to_pm25_estimate(285)
        routine = build_daily_routine(profile, 285)
        hacks = build_iaq_hacks(profile, 285)
        swaps = build_sustainable_alternatives(profile)
        community = build_community_actions(profile, 285)
        impact = compute_impact_summary(profile, 285, pm25, hacks, swaps)

        self.assertEqual(len(routine), 4)
        self.assertGreaterEqual(len(community), 3)
        self.assertLess(impact.estimated_indoor_pm25_after, impact.estimated_indoor_pm25_before)
        self.assertGreater(impact.exposure_reduction_pct, 20)
        self.assertGreater(impact.daily_co2e_saved_kg, 4.0)
        self.assertGreater(impact.daily_pm25_avoided_g, 15.0)
        self.assertGreater(impact.clean_air_hours_gained, 3.0)


if __name__ == "__main__":
    unittest.main()
