"""Find low-cost flights and send notifications for matching deals."""

import logging.config
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from data_manager import DataManager
from flight_search import FlightSearch, NoFlightFoundError
from notification_manager import NotificationManager

logs_directory = Path(__file__).parent / "Logs"
logs_directory.mkdir(parents=True, exist_ok=True)

config_path = Path(__file__).parent / "logging.ini"
logging.config.fileConfig(config_path, disable_existing_loggers=False)

logger = logging.getLogger(__name__)

logger.info("START APP")

load_dotenv()

data_manager = DataManager()
flight_search = FlightSearch()
notification_manager = NotificationManager()

prices = data_manager.get_prices_data()
for price in prices["prices"]:
    destination_city = price["city"]
    destination_city_code = price["iataCode"]
    expected_price = float(price["lowestPrice"])

    logger.info(
        "Checking %s (%s): target price GBP %.2f",
        destination_city,
        destination_city_code,
        expected_price,
    )

    is_direct = True
    while True:
        try:
            flight: dict[str, Any] = flight_search.get_flights(
                destination_city_code=destination_city_code,
                is_direct=is_direct,
            )
        except NoFlightFoundError:
            if is_direct:
                logger.warning(
                    "No direct flight to %s. Looking for indirect flight...",
                    destination_city,
                )
                is_direct = False
                continue
            logger.warning(
                "Neither a direct nor indirect flight to %s found.",
                destination_city,
            )
            break

        cheapest_price = float(flight["price"])
        logger.info("Flight search result for %s: %s", destination_city, flight)
        logger.info(
            "Cheapest flight to %s found for GBP %.2f",
            destination_city,
            cheapest_price,
        )

        stops = int(len(flight["flights"])) - 1 # Number of indirect flights - 1
        departure_airport_IATA_code = flight["flights"][0]["departure_airport"]["id"]
        arrival_airport_IATA_code = flight["flights"][stops]["arrival_airport"]["id"]
        departure_airport_time = flight["flights"][0]["departure_airport"]["time"]
        arrival_airport_time = flight["flights"][stops]["arrival_airport"]["time"]

        logger.debug("Departure airport IATA code: %s", departure_airport_IATA_code)
        logger.debug("Arrival airport IATA code: %s", arrival_airport_IATA_code)
        logger.debug("Departure airport time: %s", departure_airport_time)
        logger.debug("Arrival airport time: %s", arrival_airport_time)

        flight_data = {
            "departure_airport_IATA_code": departure_airport_IATA_code,
            "destination_airport_IATA_code": arrival_airport_IATA_code,
            "flight_price": cheapest_price,
            "flight_dates": {
                "departure_airport_time": departure_airport_time,
                "arrival_airport_time": arrival_airport_time,
            },
            "flight_stops": stops
        }

        if cheapest_price < expected_price:
            data_manager.update_lowest_price(
                row_id=price["id"],
                new_lowest_price=cheapest_price,
            )
            notification_manager.send_notification(flight=flight_data)
            logger.info(
                "Updated price and sent notification for %s",
                destination_city,
            )

            users: dict[str, Any] = data_manager.get_users_data()

            notification_manager.send_emails(
                flight=flight_data,
                users=users)
            break

        if is_direct:
            logger.warning(
                "Direct flight to %s is above the target. Looking for indirect flight...",
                destination_city,
            )
            is_direct = False
            continue
        logger.warning(
            "Neither a direct nor indirect flight to %s found.",
            destination_city,
        )
        break

logger.info("FINISH APP")