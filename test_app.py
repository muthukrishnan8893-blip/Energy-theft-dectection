import os
import tempfile

TEST_DB = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
TEST_DB.close()
os.environ['GRIDGUARD_DB_PATH'] = TEST_DB.name

import app as app_module
import database

app_module.app.config.update(TESTING=True, SECRET_KEY='test-secret')
client = app_module.app.test_client()


def login():
    return client.post('/login', data={'username': 'admin', 'password': 'change-me'}, follow_redirects=True)


def test_login_and_dashboard():
    response = login()
    assert response.status_code == 200
    dashboard = client.get('/dashboard')
    assert dashboard.status_code == 200
    assert b'Energy intelligence dashboard' in dashboard.data


def test_home_feature_cards_are_actionable():
    login()
    response = client.get('/')
    assert response.status_code == 200
    assert response.data.count(b'class="feature-card feature-link"') == 4
    assert b'href="/predict"' in response.data
    assert b'href="/dashboard"' in response.data
    assert b'href="/history"' in response.data


def test_invalid_prediction_is_rejected():
    login()
    response = client.post('/predict', data={
        'Voltage': '230', 'Current': '5', 'Power': '1150',
        'Energy_Consumed': '1.15', 'Hour': '24', 'Day': '15',
        'Consumer_Type': 'Residential', 'Area': 'North Zone'
    }, follow_redirects=True)
    assert b'Hour must be 0-23' in response.data
    assert database.get_statistics()['total'] == 0


def test_prediction_is_saved_with_label_confidence():
    login()
    response = client.post('/predict', data={
        'Voltage': '230', 'Current': '5', 'Power': '1150',
        'Energy_Consumed': '1.15', 'Hour': '14', 'Day': '15',
        'Consumer_Type': 'Residential', 'Area': 'North Zone'
    })
    assert response.status_code == 200
    assert b'Prediction Result' in response.data
    assert b'Why this was flagged' in response.data
    assert b'Telemetry signals that influenced this screening' in response.data
    rows = database.get_predictions()
    assert len(rows) == 1
    assert rows[0][8] in {'Normal', 'Theft'}
    assert 0 <= rows[0][9] <= 100


def test_dashboard_shows_theft_alert():
    login()
    database.insert_prediction(230, 5, 1150, 1.15, 14, 15, 'Residential', 'Theft', 80)
    response = client.get('/dashboard')
    assert b'ELECTRICITY THEFT ALERT' in response.data
    assert b'Review cases' in response.data


def test_dashboard_includes_area_map():
    login()
    database.insert_prediction(230, 5, 1150, 1.15, 14, 15, 'Residential', 'Theft', 90, 'South Zone')
    response = client.get('/dashboard')
    assert b'Zone &amp; feeder risk map' in response.data
    assert b'id="riskMap"' in response.data
    assert b'South Zone' in response.data


def test_delete_requires_post_and_export_works():
    login()
    row_id = database.insert_prediction(230, 5, 1150, 1.15, 14, 15, 'Residential', 'Normal', 90)
    assert client.get(f'/delete/{row_id}').status_code == 405
    assert client.post(f'/delete/{row_id}').status_code == 302
    assert client.get('/export').status_code == 200


def test_investigation_case_can_be_updated():
    login()
    row_id = database.insert_prediction(230, 5, 1150, 1.15, 14, 15, 'Residential', 'Theft', 90, 'North Zone')
    response = client.post(f'/investigation/{row_id}', data={
        'assigned_officer': 'Officer Kumar',
        'officer_notes': 'Schedule field inspection.',
        'inspection_status': 'In Progress'
    })
    assert response.status_code == 302
    row = database.get_predictions()[0]
    assert row[12] == 'Officer Kumar'
    assert row[13] == 'Schedule field inspection.'
    assert row[14] == 'In Progress'


if __name__ == '__main__':
    import pytest
    raise SystemExit(pytest.main([__file__, '-q']))
