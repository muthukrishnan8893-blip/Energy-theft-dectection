from flask import Flask, render_template, request, redirect, url_for, flash, send_file, Response, session
from functools import wraps
import os
import json
import joblib
import io
import csv
import math
from collections import Counter
from datetime import datetime
import pandas as pd
from preprocessing import NUMERIC_FEATURES, CATEGORICAL_FEATURES
import database

app = Flask(__name__)
app.secret_key = os.environ.get('GRIDGUARD_SECRET_KEY', 'development-only-change-me')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, 'model.pkl')
METRICS_PATH = os.path.join(BASE_DIR, 'model_metrics.json')

model = None
model_metrics = {}


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please sign in to continue.', 'warning')
            return redirect(url_for('login', next=request.path))
        return view(*args, **kwargs)
    return wrapped_view


def officer_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if session.get('role') not in {'admin', 'officer'}:
            flash('Officer access is required for investigation updates.', 'warning')
            return redirect(url_for('history'))
        return view(*args, **kwargs)
    return wrapped_view


def load_model():
    global model, model_metrics
    if os.path.exists(MODEL_PATH):
        try:
            model = joblib.load(MODEL_PATH)
            # Web requests must remain reliable in restricted Windows environments,
            # where joblib's parallel worker setup can fail with WinError 5.
            classifier = getattr(model, 'named_steps', {}).get('classifier')
            if classifier is not None:
                classifier.n_jobs = 1
            print('Model loaded.')
        except Exception as e:
            print('Error loading model:', e)
            model = None
    else:
        print('Model file not found at', MODEL_PATH)
    if os.path.exists(METRICS_PATH):
        try:
            with open(METRICS_PATH) as metrics_file:
                model_metrics = json.load(metrics_file)
        except (OSError, ValueError):
            model_metrics = {}


def startup():
    if app.config.get('STARTUP_DONE'):
        return
    database.initialize_database()
    database.ensure_admin_user(
        os.environ.get('GRIDGUARD_ADMIN_USERNAME', 'admin'),
        os.environ.get('GRIDGUARD_ADMIN_PASSWORD', 'change-me')
    )
    load_model()
    app.config['STARTUP_DONE'] = True


def parse_decimal(value):
    if value is None:
        raise ValueError('Missing value')
    s = str(value).strip().replace(' ', '')
    if s == '':
        raise ValueError('Empty value')
    s = s.replace(',', '.')
    return float(s)


def explain_prediction(voltage, current, power, energy, hour, consumer_type):
    reasons = []
    expected_power = voltage * current
    if voltage < 210 or voltage > 250:
        reasons.append(f'Voltage deviation detected ({voltage:g} V is outside the 210-250 V reference range).')
    if expected_power and abs(power - expected_power) / expected_power > 0.2:
        reasons.append(f'Power mismatch detected: meter reports {power:g} W against approximately {expected_power:g} W from voltage x current.')
    expected_energy = power / 1000
    if expected_energy and abs(energy - expected_energy) / expected_energy > 0.35:
        reasons.append(f'Energy mismatch detected: {energy:g} kWh differs from the expected {expected_energy:.2f} kWh for this reading.')
    if 0 <= hour <= 5 and current > 1:
        reasons.append(f'Off-peak usage detected at {hour:02d}:00 with {current:g} A current.')
    current_limits = {'Residential': 8, 'Commercial': 18, 'Industrial': 35}
    if current > current_limits.get(consumer_type, 18):
        reasons.append(f'Unusual current level for a {consumer_type.lower()} consumer ({current:g} A).')
    if not reasons:
        reasons.append('The model identified a combined consumption pattern that differs from normal reference signatures.')
    return reasons[:4]


def build_analytics(predictions):
    theft_rows = [row for row in predictions if row[8] != 'Normal']
    daily = Counter(row[10][:10] for row in theft_rows if row[10])
    periods = Counter(row[10][:7] for row in theft_rows if row[10])
    areas = Counter((row[11] or 'Central Feeder') for row in theft_rows)
    consumers = Counter(row[7] for row in theft_rows)
    high_risk = sorted(theft_rows, key=lambda row: float(row[9] or 0), reverse=True)[:5]
    return {
        'daily': dict(sorted(daily.items())[-14:]),
        'periods': dict(sorted(periods.items())[-12:]),
        'areas': dict(areas),
        'consumers': dict(consumers),
        'high_risk': high_risk
    }


@app.route('/')
@login_required
def index():
    return render_template('index.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user = database.authenticate_user(username, password)
        if user:
            session.clear()
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            next_url = request.args.get('next', '')
            if not next_url.startswith('/') or next_url.startswith('//'):
                next_url = url_for('dashboard')
            return redirect(next_url)
        flash('Invalid username or password.', 'danger')
    return render_template('login.html')


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        if len(username) < 3 or len(username) > 40:
            flash('Username must be between 3 and 40 characters.', 'danger')
        elif len(password) < 8:
            flash('Password must be at least 8 characters.', 'danger')
        elif password != confirm_password:
            flash('Passwords do not match.', 'danger')
        elif database.create_user(username, password) is None:
            flash('That username is already in use.', 'danger')
        else:
            flash('Account created successfully. Please sign in.', 'success')
            return redirect(url_for('login'))
    return render_template('signup.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been signed out.', 'success')
    return redirect(url_for('login'))


@app.route('/predict', methods=['GET','POST'])
@login_required
def predict():
    if request.method == 'GET':
        return render_template('predict.html')

    # POST: process input
    try:
        data = {}
        for field in ['Voltage','Current','Power','Energy_Consumed','Hour','Day','Consumer_Type','Area']:
            val = request.form.get(field)
            if val is None or val.strip() == '':
                flash(f'Missing input: {field}', 'danger')
                return redirect(url_for('predict'))
            data[field] = val

        # Validate numeric fields
        voltage = parse_decimal(data['Voltage'])
        current = parse_decimal(data['Current'])
        power = parse_decimal(data['Power'])
        energy = parse_decimal(data['Energy_Consumed'])
        hour = int(data['Hour'])
        day = int(data['Day'])
        consumer_type = data['Consumer_Type'].strip().title()
        area = data['Area'].strip()

        if not all(math.isfinite(value) for value in [voltage, current, power, energy]):
            flash('Numeric values must be finite.', 'danger')
            return redirect(url_for('predict'))
        if any(x < 0 for x in [voltage, current, power, energy]):
            flash('Numeric values must be non-negative.', 'danger')
            return redirect(url_for('predict'))
        if not 0 <= hour <= 23 or not 1 <= day <= 31:
            flash('Hour must be 0-23 and day must be 1-31.', 'danger')
            return redirect(url_for('predict'))
        if consumer_type not in {'Residential', 'Commercial', 'Industrial'}:
            flash('Choose a valid consumer type.', 'danger')
            return redirect(url_for('predict'))
        if not area:
            flash('Choose a service area.', 'danger')
            return redirect(url_for('predict'))

        if model is None:
            flash('Model not available. Please train the model first by running train_model.py', 'warning')
            return redirect(url_for('predict'))

        X = pd.DataFrame([
            {
                'Voltage': voltage,
                'Current': current,
                'Power': power,
                'Energy_Consumed': energy,
                'Hour': hour,
                'Day': day,
                'Consumer_Type': consumer_type
            }
        ])
        pred = model.predict(X)[0]
        prob = model.predict_proba(X)[0]
        # if binary, prob[1] is theft probability
        theft_prob = prob[1] if len(prob)>1 else prob[0]
        theft_probability = round(float(theft_prob) * 100, 2)

        label = 'Potential Energy Theft' if pred==1 else 'Normal'
        confidence = theft_probability if pred == 1 else round(100 - theft_probability, 2)
        explanation_reasons = explain_prediction(voltage, current, power, energy, hour, consumer_type)

        # store in database
        db_pred = 'Theft' if pred==1 else 'Normal'
        database.insert_prediction(voltage,current,power,energy,hour,day,consumer_type,db_pred,confidence,area)

        return render_template('result.html',
                               prediction=label,
                               confidence=confidence,
                       theft_probability=theft_probability,
                               explanation_reasons=explanation_reasons,
                               input=data,
                               is_theft=(pred==1))

    except ValueError:
        flash('Invalid numeric input.', 'danger')
        return redirect(url_for('predict'))
    except Exception as e:
        print('Prediction error:', e)
        flash('An error occurred while making prediction.', 'danger')
        return redirect(url_for('predict'))


@app.route('/dashboard')
@login_required
def dashboard():
    stats = database.get_statistics()
    preds = database.get_predictions(limit=1000)
    # compute model accuracy if model exists and dataset available
    model_acc = None
    if model is not None:
        model_acc = 'Loaded'
    return render_template('dashboard.html', stats=stats, preds=preds, analytics=build_analytics(preds), model_acc=model_acc, model_metrics=model_metrics)


@app.route('/history')
@login_required
def history():
    rows = database.get_predictions(limit=2000)
    return render_template('history.html', rows=rows)


@app.route('/delete/<int:row_id>', methods=['POST'])
@login_required
def delete(row_id):
    try:
        database.delete_prediction(row_id)
        flash('Deleted entry.', 'success')
    except Exception:
        flash('Delete failed.', 'danger')
    return redirect(url_for('history'))


@app.route('/investigation/<int:row_id>', methods=['POST'])
@login_required
@officer_required
def investigation(row_id):
    officer = request.form.get('assigned_officer', '').strip()[:80]
    notes = request.form.get('officer_notes', '').strip()[:1000]
    status = request.form.get('inspection_status', 'Pending')
    if status not in {'Pending', 'In Progress', 'Resolved'}:
        flash('Invalid inspection status.', 'danger')
    else:
        database.update_investigation(row_id, officer, notes, status)
        flash('Investigation case updated.', 'success')
    return redirect(url_for('history'))


@app.route('/export')
@login_required
def export():
    rows = database.get_predictions(limit=100000)
    si = io.StringIO()
    cw = csv.writer(si)
    cw.writerow(['id','voltage','current','power','energy_consumed','hour','day','consumer_type','prediction','confidence','timestamp'])
    cw.writerows(rows)
    output = si.getvalue()
    return Response(output, mimetype='text/csv', headers={"Content-Disposition":"attachment;filename=prediction_history.csv"})


startup()


if __name__ == '__main__':
    app.run(debug=os.environ.get('GRIDGUARD_DEBUG', '').lower() == 'true')
