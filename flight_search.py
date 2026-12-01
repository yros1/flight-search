import logging
import os
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import requests_cache

class NoFlightFoundError(RuntimeError):
    """Exception raised when no flight was found for a given city code."""

logger = logging.getLogger(__name__)


class FlightSearch:
    """Search for the cheapest flight deals through the Flights API."""

    def __init__(self):
        """Initialize the Flights API base URL."""
        self.__base_url = "https://app.100daysofpython.dev"

    def get_flights(
            self,
            destination_city_code,
            is_direct=True
    ) -> dict[str, Any]:
        """Return the cheapest flight to the given IATA city code."""
        flight_api_key = os.getenv("FLIGHTS_API_KEY")

        if not flight_api_key:
            logger.error("FLIGHTS_API_KEY environment variable is not set")
            raise RuntimeError("Environment variable FLIGHTS_API_KEY not set")

        endpoint = f"{self.__base_url}/v1/flights/search"

        tomorrow = (date.today() + timedelta(days=1)).strftime("%Y-%m-%d")
        six_month_from_today = (date.today() + timedelta(days=180)).strftime("%Y-%m-%d")

        parameters = {
            "engine": "google_flights",
            "departure_id": "LHR",
            "arrival_id": destination_city_code,
            "outbound_date": tomorrow,
            "return_date": six_month_from_today,
            "type": 1,
            "adults": 1,
            "currency": "GBP",
            "api_key": flight_api_key,
        }

        if is_direct:
            parameters["stops"] = 1 # 1 = nonstop only. Omit for any number of stops.

        cache_path = Path(__file__).parent / "Cache" / "flight_search_cache"
        cache_path.parent.mkdir(parents=True, exist_ok=True)

        session = requests_cache.CachedSession(
            cache_name=cache_path,
            backend="sqlite",
            expire_after=timedelta(hours=12),
        )

        logger.info("Searching flights to %s", destination_city_code)
        response = session.get(url=endpoint, params=parameters, timeout=30)

        response.raise_for_status()
        flights_data = response.json()

        if "error" in flights_data:
            error_message = flights_data["error"]
            logger.error("Flight API returned an error: %s", error_message)
            raise RuntimeError(
                f"Flight API returned error: {error_message}"
            )

        best_flights = flights_data.get("best_flights", [])
        other_flights = flights_data.get("other_flights", [])
        if not is_direct:
            flights = [
                flight
                for flight in best_flights + other_flights
                if flight.get("layovers")
            ]
            logger.info(f"::::::::> Found {len(flights)} indirect flights")
        else:
            flights = (
                    best_flights
                    + other_flights
            )
            logger.info(f"::::::::> Found {len(flights)} direct flights")

        if not flights:
            logger.warning("No flights found for %s", destination_city_code)
            raise NoFlightFoundError(
                f"No flights found for destination {destination_city_code}."
            )

        cheapest = min(flights, key=lambda flight: float(flight["price"]))
        logger.info("Found cheapest flight to %s", destination_city_code)
        logger.debug("::::::::> Cheapest flight \n%s", cheapest)
        return cheapest