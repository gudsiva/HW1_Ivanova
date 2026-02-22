import datetime as dt
import json
import requests
from flask import Flask, jsonify, request


API_TOKEN = "1111" 

WEATHER_API_KEY = ""

AI_API_KEY = ""

app = Flask(__name__)

class InvalidUsage(Exception):
    status_code = 400

    def __init__(self, message, status_code=None, payload=None):
        Exception.__init__(self)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        self.payload = payload

    def to_dict(self):
        rv = dict(self.payload or ())
        rv["message"] = self.message
        return rv

@app.errorhandler(InvalidUsage)
def handle_invalid_usage(error):
    response = jsonify(error.to_dict())
    response.status_code = error.status_code
    return response

def get_weather(location: str, date: str):
    """Отримує погоду з Visual Crossing API"""
    url = f"https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline/{location}/{date}?unitGroup=metric&key={WEATHER_API_KEY}&contentType=json"
    
    response = requests.get(url)
    
    if response.status_code == 200:
        data = response.json()
        day_data = data['days'][0]
        return {
            "temp_c": day_data.get("temp"),
            "wind_kph": day_data.get("windspeed"),
            "pressure_mb": day_data.get("pressure"),
            "humidity": day_data.get("humidity"),
            "conditions": day_data.get("conditions")
        }
    else:
        raise InvalidUsage(f"Weather API error: {response.text}", status_code=response.status_code)

def get_ai_recommendation(weather_data: dict, location: str):
    prompt = f"The weather in {location} today is {weather_data['temp_c']}°C, {weather_data['humidity']}% humidity, wind speed {weather_data['wind_kph']} kph, conditions: {weather_data['conditions']}. Give a strict 2-sentence recommendation: 1) What to wear. 2) Is it good weather to fly a small UAV drone?"
    
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={AI_API_KEY}"
    
    payload = {
        "contents": [{
            "parts": [{"text": prompt}]
        }]
    }
    headers = {'Content-Type': 'application/json'}
    
    try:
        response = requests.post(url, json=payload, headers=headers)
        if response.status_code == 200:
            data = response.json()
            if 'candidates' in data and len(data['candidates']) > 0:
                return data['candidates'][0]['content']['parts'][0]['text'].strip()
            return "AI provided no recommendation."
        else:
            return f"AI Error: {response.status_code} - {response.text[:50]}" 
    except Exception as e:
        return f"AI Integration Error: {str(e)}"

@app.route("/", methods=["GET", "POST"]) 
def home_page():
    return "<p><h2>Python Weather SaaS on AWS EC2 (POST/GET active)</h2></p>"

@app.route("/api/v1/weather", methods=["POST"])
def weather_endpoint():
    json_data = request.get_json()

    if not json_data:
        raise InvalidUsage("Invalid JSON payload", status_code=400)

    token = json_data.get("token")
    if token != API_TOKEN:
        raise InvalidUsage("Wrong or missing API token", status_code=403)

    requester_name = json_data.get("requester_name")
    location = json_data.get("location")
    date = json_data.get("date")

    if not all([requester_name, location, date]):
        raise InvalidUsage("Missing required fields (requester_name, location, date)", status_code=400)

    weather_info = get_weather(location, date)
    
    ai_recommendation = get_ai_recommendation(weather_info, location)

    timestamp = dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")

    result = {
        "requester_name": requester_name,
        "timestamp": timestamp,
        "location": location,
        "date": date,
        "weather": weather_info,
        "ai_recommendation": ai_recommendation
    }

    return jsonify(result)