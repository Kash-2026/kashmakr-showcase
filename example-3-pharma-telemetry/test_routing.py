"""
Unit and integration tests for Pharma Cold-Chain IoT Routing & Telemetry Engine.
"""

import math
import pytest
from cold_chain_routing import (
    haversine_distance_km,
    compute_mkt,
    ColdChainSimulator,
    Waypoint,
    ExcursionSeverity,
    build_clinical_trial_cold_route,
)


def test_haversine_accuracy():
    # Frankfurt (50.1109, 8.6821) to Mannheim (49.4875, 8.4660) ~ 71.5 km
    dist = haversine_distance_km(50.1109, 8.6821, 49.4875, 8.4660)
    assert 68.0 < dist < 76.0

    # Same location distance is 0
    assert haversine_distance_km(50.0, 8.0, 50.0, 8.0) == 0.0


def test_mkt_calculation_thermodynamics():
    # When all readings are equal, MKT must equal the constant temperature
    const_temps = [5.0, 5.0, 5.0, 5.0, 5.0]
    assert compute_mkt(const_temps) == 5.0

    # Because MKT emphasizes higher temperatures due to exponential Arrhenius weighting,
    # MKT of fluctuating series must be strictly higher than simple arithmetic mean!
    fluctuating = [2.0, 4.0, 6.0, 8.0, 10.0]
    arithmetic_mean = sum(fluctuating) / len(fluctuating)
    mkt = compute_mkt(fluctuating)
    assert mkt > arithmetic_mean

    with pytest.raises(ValueError):
        compute_mkt([])


def test_cold_chain_route_simulation():
    sim = build_clinical_trial_cold_route()
    summary = sim.simulate_transit(vehicle_speed_kmh=70.0)

    assert summary.shipment_id == "CC-EU-8841"
    assert summary.total_distance_km > 150.0
    assert summary.total_transit_minutes > 150.0
    assert len(summary.telemetry_stream) >= 15

    # Verify battery drain monotonicity
    batteries = [p.battery_pct for p in summary.telemetry_stream]
    for i in range(len(batteries) - 1):
        assert batteries[i] >= batteries[i + 1]

    # Verify MKT is populated and valid
    assert 2.0 <= summary.mkt_temp_c <= 10.0
