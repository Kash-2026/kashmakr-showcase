"""
Pharmaceutical Cold-Chain IoT Routing & Real-Time Telemetry Engine
Mean Kinetic Temperature (MKT) & Thermodynamic Thermal Decay Simulator

Author: Ashok (Independent Systems & Algorithmic Engineering Consultant)
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple
import math


class ExcursionSeverity(Enum):
    NORMAL = "NORMAL"
    WARNING = "WARNING"
    CRITICAL_EXCURSION = "CRITICAL_EXCURSION"


@dataclass
class Waypoint:
    waypoint_id: str
    name: str
    latitude: float
    longitude: float
    ambient_temp_c: float     # Outside environmental temperature
    dwell_time_minutes: float # Unloading/docking exposure time


@dataclass
class TelemetryDataPoint:
    timestamp_minute: float
    current_lat: float
    current_lon: float
    ambient_temp_c: float
    payload_temp_c: float
    battery_pct: float
    status: ExcursionSeverity
    note: str = ""


@dataclass
class ShipmentRouteSummary:
    shipment_id: str
    vaccine_batch_id: str
    total_distance_km: float
    total_transit_minutes: float
    min_temp_c: float
    max_temp_c: float
    mkt_temp_c: float         # Mean Kinetic Temperature in Celsius
    excursion_events_count: int
    compliance_status: str
    telemetry_stream: List[TelemetryDataPoint]


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Computes great-circle distance between two GPS coordinates in kilometers.
    """
    r = 6371.0  # Earth radius in kilometers
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = math.sin(delta_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return r * c


def compute_mkt(temperatures_c: List[float], activation_energy_kj: float = 83.144) -> float:
    """
    Computes Mean Kinetic Temperature (MKT) per USP <1079> and FDA guidelines.
    Delta H (activation energy for pharmaceutical degradation) default = 83.144 kJ/mol.
    R = 8.314472 J/(mol K).
    """
    if not temperatures_c:
        raise ValueError("Temperature list cannot be empty")

    r_gas = 8.314472e-3  # kJ / (mol K)
    dh_over_r = activation_energy_kj / r_gas  # in Kelvin

    # Convert all Celsius readings to Kelvin
    temps_k = [tc + 273.15 for tc in temperatures_c]
    if any(tk <= 0 for tk in temps_k):
        raise ValueError("Absolute zero or negative Kelvin temperature encountered")

    sum_exp = sum(math.exp(-dh_over_r / tk) for tk in temps_k)
    avg_exp = sum_exp / len(temps_k)

    mkt_k = dh_over_r / (-math.log(avg_exp))
    return round(mkt_k - 273.15, 2)


class ColdChainSimulator:
    """
    Simulates thermal decay across GPS transit waypoints, accounting for
    insulation R-value, ambient exposure, vehicle cooling failures, and dock dwell times.
    """

    def __init__(
        self,
        shipment_id: str,
        vaccine_batch_id: str,
        initial_payload_temp_c: float = 4.0,
        safe_min_temp_c: float = 2.0,
        safe_max_temp_c: float = 8.0,
        insulation_cooling_coeff_k: float = 0.0035, # Newton's cooling rate per minute
    ):
        self.shipment_id = shipment_id
        self.vaccine_batch_id = vaccine_batch_id
        self.initial_temp = initial_payload_temp_c
        self.safe_min = safe_min_temp_c
        self.safe_max = safe_max_temp_c
        self.k_cooling = insulation_cooling_coeff_k
        self.waypoints: List[Waypoint] = []

    def add_waypoint(self, waypoint: Waypoint) -> None:
        self.waypoints.append(waypoint)

    def simulate_transit(
        self,
        vehicle_speed_kmh: float = 65.0,
        battery_discharge_rate_per_hour: float = 0.8,
        active_cooling_power_factor: float = 0.85,
    ) -> ShipmentRouteSummary:
        if len(self.waypoints) < 2:
            raise ValueError("Shipment requires at least origin and destination waypoints")

        telemetry: List[TelemetryDataPoint] = []
        cur_payload_temp = self.initial_temp
        cur_battery = 100.0
        cur_time = 0.0
        total_dist = 0.0
        excursions = 0

        # Initial point
        origin = self.waypoints[0]
        telemetry.append(
            TelemetryDataPoint(
                timestamp_minute=0.0,
                current_lat=origin.latitude,
                current_lon=origin.longitude,
                ambient_temp_c=origin.ambient_temp_c,
                payload_temp_c=round(cur_payload_temp, 2),
                battery_pct=round(cur_battery, 1),
                status=ExcursionSeverity.NORMAL,
                note=f"Departed {origin.name}",
            )
        )

        for i in range(len(self.waypoints) - 1):
            wp_from = self.waypoints[i]
            wp_to = self.waypoints[i + 1]

            leg_dist = haversine_distance_km(wp_from.latitude, wp_from.longitude, wp_to.latitude, wp_to.longitude)
            total_dist += leg_dist
            transit_minutes = (leg_dist / vehicle_speed_kmh) * 60.0

            # Step in 10-minute increments during transit
            steps = max(1, int(transit_minutes / 10.0))
            step_dt = transit_minutes / steps
            d_lat = (wp_to.latitude - wp_from.latitude) / steps
            d_lon = (wp_to.longitude - wp_from.longitude) / steps

            # Interpolate ambient temperature during leg
            for s in range(1, steps + 1):
                cur_time += step_dt
                cur_lat = wp_from.latitude + d_lat * s
                cur_lon = wp_from.longitude + d_lon * s
                alpha = s / steps
                ambient_now = wp_from.ambient_temp_c + (wp_to.ambient_temp_c - wp_from.ambient_temp_c) * alpha

                # Newton's Law of Cooling: dT/dt = -k * (T - T_amb)
                # Active reefer container offsets ambient heat load by active_cooling_power_factor
                effective_ambient = ambient_now * (1.0 - active_cooling_power_factor) + (4.0 * active_cooling_power_factor)
                delta_t = -self.k_cooling * (cur_payload_temp - effective_ambient) * step_dt
                cur_payload_temp += delta_t

                cur_battery = max(0.0, cur_battery - (battery_discharge_rate_per_hour / 60.0) * step_dt)

                status = ExcursionSeverity.NORMAL
                if cur_payload_temp > self.safe_max or cur_payload_temp < self.safe_min:
                    status = ExcursionSeverity.CRITICAL_EXCURSION
                    excursions += 1
                elif cur_payload_temp > (self.safe_max - 0.8) or cur_payload_temp < (self.safe_min + 0.8):
                    status = ExcursionSeverity.WARNING

                telemetry.append(
                    TelemetryDataPoint(
                        timestamp_minute=round(cur_time, 1),
                        current_lat=round(cur_lat, 4),
                        current_lon=round(cur_lon, 4),
                        ambient_temp_c=round(ambient_now, 1),
                        payload_temp_c=round(cur_payload_temp, 2),
                        battery_pct=round(cur_battery, 1),
                        status=status,
                    )
                )

            # Dwell time at docking bay
            if wp_to.dwell_time_minutes > 0:
                cur_time += wp_to.dwell_time_minutes
                # Active reefer container unplugged at bay -> full ambient exposure!
                delta_dock = -self.k_cooling * (cur_payload_temp - wp_to.ambient_temp_c) * wp_to.dwell_time_minutes
                cur_payload_temp += delta_dock
                cur_battery = max(0.0, cur_battery - (battery_discharge_rate_per_hour / 60.0) * wp_to.dwell_time_minutes)

                status = ExcursionSeverity.NORMAL
                if cur_payload_temp > self.safe_max or cur_payload_temp < self.safe_min:
                    status = ExcursionSeverity.CRITICAL_EXCURSION
                    excursions += 1
                elif cur_payload_temp > (self.safe_max - 0.8):
                    status = ExcursionSeverity.WARNING

                telemetry.append(
                    TelemetryDataPoint(
                        timestamp_minute=round(cur_time, 1),
                        current_lat=wp_to.latitude,
                        current_lon=wp_to.longitude,
                        ambient_temp_c=wp_to.ambient_temp_c,
                        payload_temp_c=round(cur_payload_temp, 2),
                        battery_pct=round(cur_battery, 1),
                        status=status,
                        note=f"Docking / Cross-dock at {wp_to.name} ({wp_to.dwell_time_minutes} min)",
                    )
                )

        temps = [p.payload_temp_c for p in telemetry]
        mkt_c = compute_mkt(temps)
        min_c = min(temps)
        max_c = max(temps)

        compliance = "COMPLIANT_USP_1079"
        if mkt_c > self.safe_max or min_c < self.safe_min:
            compliance = "NON_COMPLIANT_BATCH_QUARANTINE"

        return ShipmentRouteSummary(
            shipment_id=self.shipment_id,
            vaccine_batch_id=self.vaccine_batch_id,
            total_distance_km=round(total_dist, 1),
            total_transit_minutes=round(cur_time, 1),
            min_temp_c=min_c,
            max_temp_c=max_c,
            mkt_temp_c=mkt_c,
            excursion_events_count=excursions,
            compliance_status=compliance,
            telemetry_stream=telemetry,
        )


def build_clinical_trial_cold_route() -> ColdChainSimulator:
    """
    Realistic clinical trial distribution route:
    Central Depot (Frankfurt) -> Logistics Hub (Mannheim) -> Research Facility (Heidelberg) -> University Hospital (Stuttgart)
    """
    sim = ColdChainSimulator(
        shipment_id="CC-EU-8841",
        vaccine_batch_id="BNT162-LTM-09",
        initial_payload_temp_c=4.2,
        safe_min_temp_c=2.0,
        safe_max_temp_c=8.0,
        insulation_cooling_coeff_k=0.0042,
    )

    sim.add_waypoint(Waypoint("WP-01", "Frankfurt Central Bio-Depot", 50.1109, 8.6821, ambient_temp_c=22.5, dwell_time_minutes=0.0))
    sim.add_waypoint(Waypoint("WP-02", "Mannheim Cross-Dock Hub", 49.4875, 8.4660, ambient_temp_c=26.0, dwell_time_minutes=25.0))
    sim.add_waypoint(Waypoint("WP-03", "Heidelberg Clinical Research Site", 49.3988, 8.6724, ambient_temp_c=28.5, dwell_time_minutes=35.0))
    sim.add_waypoint(Waypoint("WP-04", "Stuttgart University Hospital Pharmacy", 48.7758, 9.1829, ambient_temp_c=25.0, dwell_time_minutes=0.0))

    return sim
