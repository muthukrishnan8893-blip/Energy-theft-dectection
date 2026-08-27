import os
import sys
import json
from preprocessing import load_dataset, validate_and_clean, build_preprocessing_pipeline, split_features
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix
import joblib
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_FILE = os.path.join(BASE_DIR, 'model.pkl')
PREPROCESSOR_FILE = os.path.join(BASE_DIR, 'preprocessor.pkl')
DATA_FILE = os.path.join(BASE_DIR, 'dataset.csv')
METRICS_FILE = os.path.join(BASE_DIR, 'model_metrics.json')


def ensure_dataset():
    if not os.path.exists(DATA_FILE):
        print('dataset.csv not found, generating sample dataset...')
        import subprocess
        subprocess.run([sys.executable, os.path.join(BASE_DIR, 'generate_dataset.py')], check=True, cwd=BASE_DIR)


if __name__ == '__main__':
    print('Loading dataset...')
    ensure_dataset()

    df = load_dataset(DATA_FILE)
    print('Validating and cleaning data...')
    df = validate_and_clean(df)
    print(f'Dataset size after cleaning: {len(df)}')

    print('Splitting features...')
    X_train, X_test, y_train, y_test = split_features(df)

    print('Building preprocessing pipeline...')
    preprocessor = build_preprocessing_pipeline()

    print('Training Random Forest...')
    clf = RandomForestClassifier(n_estimators=200, random_state=42, n_jobs=-1)

    model = Pipeline(steps=[('preprocessor', preprocessor), ('classifier', clf)])

    model.fit(X_train, y_train)

    print('Evaluating model...')
    y_pred = model.predict(X_test)
    y_prob = model.predict_proba(X_test)[:,1]

    acc = accuracy_score(y_test, y_pred)
    prec = precision_score(y_test, y_pred, zero_division=0)
    rec = recall_score(y_test, y_pred, zero_division=0)
    f1 = f1_score(y_test, y_pred, zero_division=0)
    cm = confusion_matrix(y_test, y_pred)

    print(f"Accuracy: {acc*100:.2f}%")
    print(f"Precision: {prec*100:.2f}%")
    print(f"Recall: {rec*100:.2f}%")
    print(f"F1 Score: {f1*100:.2f}%")
    print('Confusion Matrix:')
    print(cm)

    print('Saving model and preprocessor...')
    joblib.dump(model, MODEL_FILE)
    metrics = {
        'accuracy': round(acc * 100, 2),
        'precision': round(prec * 100, 2),
        'recall': round(rec * 100, 2),
        'f1': round(f1 * 100, 2),
        'test_samples': len(y_test)
    }
    with open(METRICS_FILE, 'w') as metrics_file:
        json.dump(metrics, metrics_file, indent=2)

    print('Model saved successfully as', MODEL_FILE)
    print('Metrics saved successfully as', METRICS_FILE)
