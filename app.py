from flask import Flask, render_template, request, jsonify
import requests, os, re, json
from datetime import datetime

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_TEMPLATE_DIR = "templates" if os.path.isdir(os.path.join(_BASE_DIR, "templates")) else "."
_STATIC_DIR = "static" if os.path.isdir(os.path.join(_BASE_DIR, "static")) else "."
app = Flask(__name__, template_folder=_TEMPLATE_DIR, static_folder=_STATIC_DIR, static_url_path="/static")

@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response
APP_NAME = "AALAYA"
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
USER_AGENT = "AALAYAAI/1.0 (hackathon prototype; contact: local app)"
TIMEOUT = 18

def geocode(place):
    url = "https://geocoding-api.open-meteo.com/v1/search"
    r = requests.get(url, params={"name": place, "count": 1, "language": "en", "format": "json"}, timeout=TIMEOUT)
    r.raise_for_status()
    results = r.json().get("results") or []
    if not results:
        return None
    x = results[0]
    return {
        "name": ", ".join([v for v in [x.get("name"), x.get("admin1"), x.get("country")] if v]),
        "latitude": x["latitude"], "longitude": x["longitude"],
        "country": x.get("country", ""), "admin1": x.get("admin1", "")
    }

def weather_for(lat, lon):
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat, "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m",
        "daily": "precipitation_sum,precipitation_probability_max,temperature_2m_max",
        "forecast_days": 3, "timezone": "auto"
    }
    r = requests.get(url, params=params, timeout=TIMEOUT)
    r.raise_for_status()
    d = r.json()
    cur = d.get("current", {})
    daily = d.get("daily", {})
    rain_probs = [v for v in (daily.get("precipitation_probability_max") or []) if v is not None]
    rain_sums = [v for v in (daily.get("precipitation_sum") or []) if v is not None]
    return {
        "temperature": cur.get("temperature_2m"),
        "humidity": cur.get("relative_humidity_2m"),
        "rain_now": cur.get("precipitation"),
        "wind": cur.get("wind_speed_10m"),
        "rain_next_3d": sum(rain_sums) if rain_sums else None,
        "rain_probability": max(rain_probs) if rain_probs else None,
        "source": "Open-Meteo live forecast",
        "updated": cur.get("time", "")
    }

@app.get("/")
def home():
    return render_template("index.html")

@app.get("/api/health")
def health():
    if GEMINI_API_KEY:
        return jsonify({"status": "online", "ollama": False, "cloud_ai": True, "provider": "gemini",
                        "model_ready": True, "model": GEMINI_MODEL, "models": [GEMINI_MODEL]})
    if OPENAI_API_KEY:
        return jsonify({"status": "online", "ollama": False, "cloud_ai": True, "provider": "openai",
                        "model_ready": True, "model": OPENAI_MODEL, "models": [OPENAI_MODEL]})
    ollama = False
    models = []
    try:
        data = requests.get(f"{OLLAMA_URL}/api/tags", timeout=2).json()
        models = [m.get("name", "") for m in data.get("models", [])]
        ollama = True
    except Exception:
        pass
    return jsonify({"status": "online", "ollama": ollama, "cloud_ai": False,
                    "model_ready": any(m.split(":")[0] == OLLAMA_MODEL.split(":")[0] for m in models),
                    "model": OLLAMA_MODEL, "models": models})

@app.post("/api/assess")
def assess():
    data = request.get_json(force=True)
    city = (data.get("city") or "").strip()
    issue = (data.get("issue") or "").strip()
    building_age = data.get("age", "Unknown")
    floor = data.get("floor", "Unknown")
    material = data.get("material", "Unknown")
    if not city or not issue:
        return jsonify({"error": "Enter a location and describe what you noticed."}), 400
    place = geocode(city)
    if not place:
        return jsonify({"error": "I couldn't find that location. Try a nearby city or district name."}), 404
    try:
        wx = weather_for(place["latitude"], place["longitude"])
    except Exception:
        wx = {"source": "Weather service unavailable", "humidity": None, "rain_next_3d": None,
              "rain_probability": None, "temperature": None, "wind": None, "rain_now": None}
    text = issue.lower()
    evidence = []
    risk = 12
    urgency = "Routine"
    category = "General inspection"
    recommendations = ["Photograph the affected area and note when the issue first appeared.",
                       "Recheck the area after 24–48 hours and record whether it changes."]
    patterns = [
        (["leak", "dripping", "water stain", "ceiling stain", "seepage"], 34, "Water ingress", "High", 
         ["If water is near switches or wiring, avoid the area and contact a qualified electrician.", "Arrange a plumbing or roof inspection; identify the source before repainting."]),
        (["damp", "mould", "mold", "musty", "fungus"], 27, "Damp and mould", "Medium",
         ["Improve ventilation and document the affected area.", "Find and fix the moisture source; avoid dry-brushing suspected mould."]),
        (["crack", "structural", "beam", "column", "foundation"], 38, "Structural concern", "High",
         ["Do not conceal or fill a widening crack before assessment.", "Seek an in-person inspection by a licensed structural engineer, especially if the crack is widening or doors are sticking."]),
        (["spark", "burning smell", "electric shock", "short circuit", "hot socket"], 48, "Electrical safety", "Critical",
         ["Stop using the affected circuit if safe to do so; do not touch exposed wiring.", "Contact a qualified electrician urgently. For smoke or fire, evacuate and call emergency services."]),
        (["noise", "vibration", "rattling", "grinding"], 20, "Mechanical equipment", "Medium",
         ["Record when the sound occurs and which equipment is involved.", "Arrange an HVAC, pump or appliance inspection if the noise persists or worsens."]),
        (["drain", "blocked", "clog", "smell from drain"], 23, "Drainage", "Medium",
         ["Avoid mixing chemical drain cleaners.", "Check for a local blockage and contact a plumber if multiple fixtures are affected."]),
        (["paint", "peeling", "blister"], 15, "Surface deterioration", "Routine",
         ["Check for dampness behind the affected finish before repainting.", "Photograph the area and monitor its spread."])
    ]
    urgency_rank = {"Routine": 0, "Medium": 1, "High": 2, "Critical": 3}
    matched_recommendations = []
    for terms, points, cat, level, actions in patterns:
        if any(t in text for t in terms):
            risk += points
            evidence.append("Issue description contains indicators associated with " + cat.lower() + ".")
            for action in actions:
                if action not in matched_recommendations:
                    matched_recommendations.append(action)
            if urgency_rank[level] > urgency_rank[urgency]:
                category, urgency = cat, level
            elif category == "General inspection":
                category = cat
    if matched_recommendations:
        recommendations = matched_recommendations
    if floor in ("Top floor", "Independent house") and category in ("Water ingress", "Damp and mould"):
        risk += 6
        evidence.append(f"Reported level ({floor}) increases exposure to roof, terrace or exterior water ingress.")
    elif floor != "Unknown":
        evidence.append(f"Reported property level: {floor}.")
    if material == "Brick masonry" and category in ("Water ingress", "Damp and mould", "Structural concern"):
        risk += 5
        evidence.append("Brick masonry can retain moisture or show mortar movement; inspect joints and plaster.")
    elif material != "Unknown":
        evidence.append(f"Reported construction type: {material}.")
    if wx.get("humidity") is not None and wx["humidity"] >= 80:
        risk += 10
        evidence.append(f"Live relative humidity is {wx['humidity']}%, which can increase moisture-related stress.")
    if wx.get("rain_next_3d") is not None and wx["rain_next_3d"] >= 20:
        risk += 9
        evidence.append(f"Forecast precipitation totals {wx['rain_next_3d']:.1f} mm over the next 3 days.")
    if wx.get("rain_probability") is not None and wx["rain_probability"] >= 70:
        risk += 5
        evidence.append(f"Rain probability reaches {wx['rain_probability']}% in the forecast period.")
    if building_age == "25+":
        risk += 7
        evidence.append("Reported building age is 25 years or more; age alone does not establish a defect.")
    risk = min(risk, 95)
    if urgency == "Critical" or risk >= 75:
        urgency = "Critical" if urgency == "Critical" else "High"
    elif risk >= 48 and urgency == "Routine":
        urgency = "Medium"
    completeness = 1 + bool(wx.get("humidity") is not None) + bool(wx.get("rain_next_3d") is not None) + (building_age != "Unknown")
    confidence = "Limited" if completeness <= 2 else "Moderate"
    if not evidence:
        evidence.append("No specific defect keyword was identified; this is a general screening result.")
    return jsonify({
        "place": place, "weather": wx, "risk_index": risk, "risk_band": "Elevated" if risk >= 48 else "Watch" if risk >= 28 else "Lower",
        "urgency": urgency, "category": category, "confidence": confidence,
        "evidence": evidence, "recommendations": recommendations,
        "disclaimer": "Screening guidance only — not a structural, electrical or plumbing diagnosis. A site inspection is required to confirm the cause.",
        "property_context": {"age": building_age, "floor": floor, "material": material, "issue": issue}
    })

@app.post("/api/technicians")
def technicians():
    data = request.get_json(force=True)
    city = (data.get("city") or "").strip()
    trade = (data.get("trade") or "all").lower()
    place = geocode(city)
    if not place:
        return jsonify({"error": "Location not found."}), 404
    tags = {
        "plumber": ['node["craft"="plumber"](around:12000,{lat},{lon});','way["craft"="plumber"](around:12000,{lat},{lon});'],
        "electrician": ['node["craft"="electrician"](around:12000,{lat},{lon});','way["craft"="electrician"](around:12000,{lat},{lon});'],
        "hvac": ['node["craft"~"hvac|air_conditioning|refrigeration"](around:12000,{lat},{lon});','way["craft"~"hvac|air_conditioning|refrigeration"](around:12000,{lat},{lon});'],
        "all": ['node["craft"~"plumber|electrician|hvac|air_conditioning|refrigeration"](around:12000,{lat},{lon});',
                'way["craft"~"plumber|electrician|hvac|air_conditioning|refrigeration"](around:12000,{lat},{lon});']
    }
    query = "[out:json][timeout:20];(" + "".join(x.format(lat=place["latitude"], lon=place["longitude"]) for x in tags.get(trade, tags["all"])) + ");out center tags;"
    try:
        r = requests.post("https://overpass-api.de/api/interpreter", data={"data": query},
                          headers={"User-Agent": USER_AGENT}, timeout=25)
        r.raise_for_status()
        elements = r.json().get("elements", [])
    except Exception:
        return jsonify({"place": place, "results": [], "message": "The public map directory is temporarily unavailable. Try again later.",
                        "source": "OpenStreetMap / Overpass API"}), 200
    found = []
    seen = set()
    for el in elements:
        t = el.get("tags", {})
        name = t.get("name") or t.get("brand") or t.get("operator")
        if not name:
            continue
        key = (name.lower(), t.get("craft", ""))
        if key in seen: continue
        seen.add(key)
        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lon = el.get("lon") or (el.get("center") or {}).get("lon")
        address = ", ".join([t.get(k, "") for k in ["addr:street", "addr:city", "addr:postcode"] if t.get(k)])
        found.append({
            "name": name, "trade": t.get("craft", "Service provider"),
            "address": address or "Address not supplied in map data",
            "phone": t.get("contact:phone") or t.get("phone"),
            "website": t.get("contact:website") or t.get("website"),
            "lat": lat, "lon": lon, "osm_type": el.get("type"), "osm_id": el.get("id"),
            "verified": False,
            "map_url": f"https://www.openstreetmap.org/{el.get('type')}/{el.get('id')}"
        })
    return jsonify({"place": place, "results": found[:30], "source": "OpenStreetMap contributors",
                    "notice": "These are real map-database entries, not endorsements. AALAYA has not independently verified qualifications, availability, identity or service quality. Confirm credentials, quote and insurance before hiring."})

def build_system_prompt(context):
    return (
        "You are AALAYA, a careful, warm, practical property-care assistant. "
        "Answer general property, rental, maintenance, energy, water, safety and home-care questions. "
        "Use supplied live context only when relevant. Never invent technicians, listings, prices, laws, measurements, sources or certainty. "
        "Separate observed data from inference. If evidence is insufficient, say what is missing and ask one useful question. "
        "For electrical fire, gas leak, structural movement or immediate danger, prioritize safety and qualified local emergency help. "
        "Do not claim to diagnose a building remotely. Keep replies clear, human and concise. "
        "When using weather context, mention its timestamp/source. Context: " + json.dumps(context, ensure_ascii=False)
    )

def gemini_chat(messages, context):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    contents = [
        {"role": "model" if m.get("role") == "assistant" else "user", "parts": [{"text": m.get("content", "")}]}
        for m in messages[-12:]
    ]
    payload = {
        "system_instruction": {"parts": [{"text": build_system_prompt(context)}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.35},
    }
    r = requests.post(url, headers={"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"}, json=payload, timeout=45)
    if not r.ok:
        try:
            msg = r.json().get("error", {}).get("message", r.text[:200])
        except Exception:
            msg = r.text[:200]
        raise RuntimeError(f"HTTP {r.status_code}: {msg}")
    candidates = r.json().get("candidates") or []
    parts = (candidates[0].get("content") or {}).get("parts") or [] if candidates else []
    return "".join(p.get("text", "") for p in parts)

def openai_chat(messages, context):
    payload = {
        "model": OPENAI_MODEL,
        "messages": [{"role": "system", "content": build_system_prompt(context)}] + messages[-12:],
        "temperature": 0.35,
    }
    headers = {"Authorization": f"Bearer {OPENAI_API_KEY}", "Content-Type": "application/json"}
    r = requests.post(f"{OPENAI_BASE_URL}/chat/completions", headers=headers, json=payload, timeout=45)
    r.raise_for_status()
    choices = r.json().get("choices") or []
    return (choices[0].get("message") or {}).get("content", "") if choices else ""

def ollama_chat(messages, context):
    payload = {"model": OLLAMA_MODEL, "messages": [{"role": "system", "content": build_system_prompt(context)}] + messages[-12:],
               "stream": False, "options": {"temperature": 0.35}}
    r = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=90)
    r.raise_for_status()
    return r.json().get("message", {}).get("content", "")

@app.post("/api/chat")
def chat():
    data = request.get_json(force=True)
    messages = data.get("messages") or []
    context = data.get("context") or {}
    if not messages:
        return jsonify({"error": "Send a message first."}), 400
    if GEMINI_API_KEY:
        try:
            return jsonify({"reply": gemini_chat(messages, context), "mode": "cloud-ai", "model": GEMINI_MODEL})
        except Exception as e:
            return jsonify({"reply": f"Cloud AI (Gemini) error: {e}", "mode": "setup-needed"})
    if OPENAI_API_KEY:
        try:
            return jsonify({"reply": openai_chat(messages, context), "mode": "cloud-ai", "model": OPENAI_MODEL})
        except Exception:
            return jsonify({"reply": "Cloud AI request failed. Check OPENAI_API_KEY and quota.", "mode": "setup-needed"})
    try:
        answer = ollama_chat(messages, context)
        return jsonify({"reply": answer, "mode": "local-ai", "model": OLLAMA_MODEL})
    except Exception:
        return jsonify({
            "reply": "I can help with property care, but the generative AI model is not connected yet. Install Ollama, download the model shown in the setup guide, then restart AALAYA. I won't pretend this is a live AI answer. You can still use the live weather assessment and real map-directory search.",
            "mode": "setup-needed"
        })

if __name__ == "__main__":
    app.run(host=os.getenv("HOST", "0.0.0.0"), port=int(os.getenv("PORT", "5000")), debug=False)
