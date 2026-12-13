# AALAYA — AI Property Intelligence

A local-first AI property intelligence prototype with:
- Flask/Python backend
- HTML, CSS and JavaScript frontend
- Live weather context from Open-Meteo
- Technician/service directory lookup from OpenStreetMap Overpass
- Optional generative chat through a local Ollama model
- Explainable maintenance screening, with clear limitations

## 1. Start the website

Requires Python 3.10 or newer.

### Windows
1. Extract the ZIP.
2. Open the `AALAYA_AI` folder.
3. Double-click `START_AALAYA.bat`, or open Command Prompt in this folder and run:

```bat
py -m pip install -r requirements.txt
py app.py
```

4. Open `http://127.0.0.1:5000`.

The first launch needs an internet connection for live weather and public map/geocoding services.

## 2. Enable human-like generative AI chat (no API key)

The website and live-data assessment start without any API key, account number, public ID or code edits. For genuinely generative, open-ended chat, install Ollama once:
1. Install Ollama for Windows from https://ollama.com/download
2. Open Command Prompt and run:

```bat
ollama pull qwen2.5:3b
```

3. Keep Ollama running, then restart AALAYA. The app connects to `http://127.0.0.1:11434` automatically.

The default model is `qwen2.5:3b`. If you have a capable computer and want a larger model, set the `OLLAMA_MODEL` environment variable before launching. No account number, API key, public ID or code editing is required.

## 3. Data and trust boundaries

- Open-Meteo supplies live forecast context. Weather is not proof of a building defect.
- OpenStreetMap/Overpass returns actual map database entries. Coverage varies by locality. Entries are **not independently verified** by AALAYA; map data does not prove licensing, qualifications, availability, quality or insurance.
- No provider is fabricated when the public map query returns no result.
- The maintenance output is an explainable screening index, **not a statistically validated probability of failure**. It uses user-described observations and available weather context. It is not trained on a labelled building-failure dataset and must not be represented as a validated predictive model.
- The AI assistant is a local language model. It can make mistakes. Verify safety-critical information with qualified professionals.
- Do not use the prototype as a substitute for emergency response, structural engineering, electrical inspection or legal advice.

## 4. Data attribution

Weather: Open-Meteo (CC BY 4.0), https://open-meteo.com/
Map data: © OpenStreetMap contributors, https://www.openstreetmap.org/copyright

## 5. Suggested hackathon next steps

To make this a validated predictive maintenance product:
- Collect consented, timestamped maintenance histories and verified repair outcomes.
- Build a labelled dataset by issue type, property age, materials, weather exposure and confirmed outcomes.
- Compare a transparent baseline with trained models using time-based holdout validation.
- Report precision, recall, calibration and false-alert rate per issue class.
- Add technician credential checks through a reliable licensing/partner source before displaying any “verified” badge.


## What is genuinely AI, and what is not

- The chat uses a local generative language model through Ollama once installed. Without Ollama, the interface clearly reports that generative chat needs setup; it does not fake AI responses.
- The maintenance screening combines issue cues and live weather context using transparent rules. It is an early prototype, not a trained predictive model and not an accuracy-validated diagnosis.
- For a real competition-grade prediction model, you will need labelled property maintenance records with confirmed outcomes. A model cannot honestly claim real-world predictive accuracy without that evidence and independent testing.
- Technician search displays only named records actually returned by OpenStreetMap. OpenStreetMap is a map directory, not a technician certification authority. AALAYA does not label these providers as verified or guaranteed reliable.
