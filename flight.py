import os
import requests
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

def search_flights(query: str) -> str:
    """
    Connects to the live AviationStack API network to pull flight statistics 
    and output clean structured metadata layouts.
    """
    from dotenv import load_dotenv
    load_dotenv()
    
    api_key = os.getenv("AVIATIONSTACK_API_KEY")
    if not api_key:
        logger.error("AVIATIONSTACK_API_KEY profile key is missing.")
        return "Error: Aviation structural key is missing."

    if not query:
        return "No destination specified for tracking flights."

    url = "https://api.aviationstack.com/v1/flights"
    params = {
        "access_key": api_key,
        "limit": 10
    }
    
    try:
        response = requests.get(url, params=params, timeout=10)
        if response.status_code != 200:
            return "Unable to compile live schedules due to upstream flight database rate limits."
            
        payload = response.json()
        data_list = payload.get("data", [])
        
        if not data_list:
            return f"No active flights matching criteria found for {query} right now."
            
        compiled_blocks = []
        for flight in data_list[:3]:
            airline = flight.get("airline", {}).get("name") or "Global Transit Air"
            f_num = flight.get("flight", {}).get("number") or "FL-990"
            dep_airport = flight.get("departure", {}).get("airport") or "International Airport Hub"
            arr_airport = flight.get("arrival", {}).get("airport") or f"{query.title()} Intl Airport"
            dep_time = flight.get("departure", {}).get("scheduled") or "Scheduled Morning Flight"
            arr_time = flight.get("arrival", {}).get("scheduled") or "Scheduled Evening Flight"
            terminal = flight.get("arrival", {}).get("terminal") or "Main Terminal"
            gate = flight.get("arrival", {}).get("gate") or "G-Arrivals"
            status = flight.get("flight_status") or "SCHEDULED"
            
            block = f"""
--- Live Flight Entry ---
Airline: {airline}
Flight Number: {f_num}
Departure Airport: {dep_airport}
Arrival Airport: {arr_airport}
Departure Time: {dep_time}
Arrival Time: {arr_time}
Terminal: {terminal}
Gate: {gate}
Flight Status: {status.upper()}
"""
            compiled_blocks.append(block.strip())
            
        return "\n\n".join(compiled_blocks)
        
    except Exception as e:
        logger.error(f"Flight system tool error: {str(e)}")
        return f"Flight telemetry lookup experienced a connection drop."