# AI-Based Energy Theft Detection System

## Project Overview
A software-only web application that detects potential electricity theft by analyzing consumption patterns using a Random Forest classifier.

## Features
- Load or generate sample dataset
- Preprocess and train Random Forest model
- Predict "Normal" or "Potential Energy Theft" with confidence
- Store predictions in SQLite
- Dashboard with charts and history
- Login-protected prediction, reports, CSV export, and project information pages
- Input validation and a persistent light/dark theme preference

## Installation (Windows, VS Code)
1. Create virtual environment

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

2. Generate dataset (optional)

```powershell
python generate_dataset.py
```

3. Train model

```powershell
python train_model.py
```

4. Run Flask app

```powershell
python app.py
```

On first startup, a local admin user is created with username `admin` and password `change-me`.
Set `GRIDGUARD_ADMIN_USERNAME`, `GRIDGUARD_ADMIN_PASSWORD`, and `GRIDGUARD_SECRET_KEY` before starting the app to configure credentials and session signing.
Set `GRIDGUARD_DB_PATH` to override the default project-local SQLite path, and set `GRIDGUARD_DEBUG=true` only for local debugging.
Change the default password before using the application beyond local development. For deployment, run behind a production WSGI server and HTTPS.

Open `http://127.0.0.1:5000/` in your browser.

## Project Structure
See files in the repository root. Key modules:
- `generate_dataset.py` — creates sample `dataset.csv`
- `preprocessing.py` — data cleaning and pipeline
- `train_model.py` — trains and saves `model.pkl`
- `database.py` — SQLite helper functions
- `app.py` — Flask web application and routes
- `test_app.py` — end-to-end Flask regression tests

## Notes
- The system outputs "Potential Energy Theft" as a decision-support label, not a legal confirmation.
- For reproducibility, `random_state` is set in training.

## Run Tests

```powershell
python test_app.py
```

