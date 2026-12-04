
import os
from pathlib import Path

import requests
import phonenumbers

from flask import Flask, render_template, request
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env", override=True)

app = Flask(__name__)

WEATHER_API_KEY = os.getenv("OPENWEATHERMAP_API_KEY")
D360_API_KEY = os.getenv("D360_API_KEY")
D360_API_URL = os.getenv("D360_API_URL")


# Validate international WhatsApp number
def format_phone_number(country_code, number):
    try:
        phone = phonenumbers.parse(
            country_code + number, None
        )

        if not phonenumbers.is_valid_number(phone):
            return None

        return phonenumbers.format_number(
            phone,
            phonenumbers.PhoneNumberFormat.E164
        )

    except phonenumbers.NumberParseException:
        return None


# Fetch real-time weather
def fetch_weather(city):

    if not WEATHER_API_KEY:
        return None, "Weather API key is missing."

    url = (
        "https://api.openweathermap.org"
        "/data/2.5/weather"
    )

    params = {
        "q": city,
        "appid": WEATHER_API_KEY,
        "units": "metric"
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=15
        )

        data = response.json()

        if response.status_code != 200:
            return None, data.get(
                "message",
                "Unable to fetch weather."
            )

        return {
            "city": data["name"],
            "country": data["sys"]["country"],
            "temperature": data["main"]["temp"],
            "feels_like": data["main"]["feels_like"],
            "humidity": data["main"]["humidity"],
            "pressure": data["main"]["pressure"],
            "description": data["weather"][0]["description"],
            "condition": data["weather"][0]["main"],
            "icon": data["weather"][0]["icon"],
            "wind_speed": data["wind"]["speed"]
        }, None

    except (requests.RequestException, ValueError):
        return None, "Weather service is unavailable."


# Generate outfit recommendation
def recommend_outfit(weather):

    temp = weather["temperature"]
    condition = weather["condition"].lower()

    if temp >= 35:
        outfit = (
            "Wear loose cotton clothing, shorts or "
            "lightweight trousers, sunglasses and a cap."
        )

    elif temp >= 25:
        outfit = (
            "Wear a comfortable cotton t-shirt, "
            "lightweight pants and breathable footwear."
        )

    elif temp >= 18:
        outfit = (
            "Wear a casual t-shirt, jeans or "
            "lightweight trousers with comfortable shoes."
        )

    elif temp >= 10:
        outfit = (
            "Wear a full-sleeve shirt, light jacket, "
            "jeans and closed shoes."
        )

    elif temp >= 0:
        outfit = (
            "Wear a warm sweater, winter jacket, "
            "thick trousers and warm shoes."
        )

    else:
        outfit = (
            "Wear thermal clothing, a heavy winter coat, "
            "gloves, scarf and insulated boots."
        )

    if condition in ["rain", "drizzle", "thunderstorm"]:
        outfit += (
            " Carry an umbrella or waterproof jacket "
            "and wear water-resistant footwear."
        )

    elif condition == "snow":
        outfit += (
            " Wear waterproof winter boots "
            "and additional warm layers."
        )

    return outfit


# Generate weather safety tips
def generate_safety_tips(weather):

    tips = []
    temp = weather["temperature"]
    condition = weather["condition"].lower()

    if temp >= 30:
        tips.append("Drink plenty of water.")
        tips.append("Use sunscreen when outdoors.")
        tips.append("Avoid prolonged exposure to direct sunlight.")

    elif temp < 10:
        tips.append("Keep yourself warm with layered clothing.")
        tips.append("Avoid prolonged exposure to cold weather.")

    if condition in ["rain", "drizzle"]:
        tips.append("Carry an umbrella or raincoat.")
        tips.append("Be careful on slippery roads.")

    if condition == "thunderstorm":
        tips.append("Stay indoors during thunderstorms.")
        tips.append("Avoid open areas and tall trees.")

    if condition == "snow":
        tips.append("Be careful on icy roads.")

    if weather["humidity"] >= 75:
        tips.append("Wear breathable clothing in humid weather.")

    if weather["wind_speed"] >= 10:
        tips.append("Be cautious during strong winds.")

    if not tips:
        tips.append("Stay hydrated throughout the day.")
        tips.append("Wear comfortable clothing.")
        tips.append("Check weather updates before travelling.")

    return tips


# Automatically send WhatsApp message
def send_whatsapp_message(
    name, number, weather, outfit, safety_tips
):

    if not D360_API_KEY or not D360_API_URL:
        return False, "WhatsApp API credentials are missing."

    recipient = number.lstrip("+")

    tips_text = "\n".join(
        f"- {tip}" for tip in safety_tips
    )

    message = (
        "*VIBECAST - WEATHER REPORT*\n\n"
        f"Hello {name}!\n\n"

        "*CURRENT WEATHER*\n"
        f"Location: {weather['city']}, "
        f"{weather['country']}\n"
        f"Temperature: {weather['temperature']:.1f}°C\n"
        f"Feels Like: {weather['feels_like']:.1f}°C\n"
        f"Humidity: {weather['humidity']}%\n"
        f"Pressure: {weather['pressure']} hPa\n"
        f"Weather: {weather['description'].title()}\n"
        f"Wind Speed: {weather['wind_speed']} m/s\n\n"

        "*OUTFIT RECOMMENDATION*\n"
        f"{outfit}\n\n"

        "*SAFETY TIPS*\n"
        f"{tips_text}\n\n"

        "Thank you for using VibeCast!\n"
        "Your Weather. Your Style."
    )

    headers = {
        "D360-API-KEY": D360_API_KEY,
        "Content-Type": "application/json"
    }

    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": recipient,
        "type": "text",
        "text": {
            "body": message
        }
    }

    try:
        response = requests.post(
            D360_API_URL,
            headers=headers,
            json=payload,
            timeout=30
        )

        if response.ok:
            return True, (
                "WhatsApp message accepted successfully. "
                "Please check your WhatsApp."
            )

        app.logger.warning(
            "360dialog request failed: HTTP %s",
            response.status_code
        )

        return False, (
            f"WhatsApp request failed "
            f"(HTTP {response.status_code}). "
            "Ensure your number is registered "
            "with the 360dialog testing bot."
        )

    except requests.RequestException:
        return False, "Unable to connect to WhatsApp service."


# Home page
@app.route("/")
def index():
    return render_template("index.html")


# Process user submission
@app.route("/submit", methods=["POST"])
def submit():

    name = request.form.get("name", "").strip()

    country_code = request.form.get(
        "country_code", "+91"
    ).strip()

    number = request.form.get("number", "").strip()
    city = request.form.get("city", "").strip()

    consent = request.form.get("consent")

    if not name or not number or not city:
        return render_template(
            "index.html",
            error="Please complete all fields."
        ), 400

    if not consent:
        return render_template(
            "index.html",
            error="Please consent to receive the WhatsApp report."
        ), 400

    formatted_number = format_phone_number(
        country_code, number
    )

    if not formatted_number:
        return render_template(
            "index.html",
            error="Please enter a valid WhatsApp number."
        ), 400

    weather, error = fetch_weather(city)

    if error:
        return render_template(
            "index.html",
            error=error
        ), 400

    outfit = recommend_outfit(weather)

    safety_tips = generate_safety_tips(weather)

    whatsapp_success, whatsapp_status = (
        send_whatsapp_message(
            name,
            formatted_number,
            weather,
            outfit,
            safety_tips
        )
    )

    return render_template(
        "details.html",
        name=name,
        number=formatted_number,
        weather=weather,
        outfit=outfit,
        safety_tips=safety_tips,
        whatsapp_success=whatsapp_success,
        whatsapp_status=whatsapp_status
    )


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5001,
        debug=False
    )
