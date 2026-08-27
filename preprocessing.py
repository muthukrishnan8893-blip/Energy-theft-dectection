import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline

NUMERIC_FEATURES = ['Voltage','Current','Power','Energy_Consumed','Hour','Day']
CATEGORICAL_FEATURES = ['Consumer_Type']
TARGET = 'Status'


def load_dataset(path='dataset.csv'):
    df = pd.read_csv(path)
    return df


def validate_and_clean(df: pd.DataFrame):
    # Basic checks
    df = df.copy()
    # Drop duplicates
    df.drop_duplicates(inplace=True)
    # Drop rows with missing target
    df = df[df[TARGET].notna()]
    # Fill or drop missing numeric values
    for col in NUMERIC_FEATURES:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
            df[col] = df[col].fillna(df[col].median())

    # Categorical cleaning
    if 'Consumer_Type' in df.columns:
        df['Consumer_Type'] = df['Consumer_Type'].fillna('Residential').astype(str).str.title()

    # Remove invalid rows (negative values for numeric)
    for col in NUMERIC_FEATURES:
        df = df[df[col] >= 0]

    return df


def build_preprocessing_pipeline():
    numeric_transformer = Pipeline(steps=[
        ('scaler', StandardScaler())
    ])

    categorical_transformer = Pipeline(steps=[
        ('onehot', OneHotEncoder(handle_unknown='ignore'))
    ])

    preprocessor = ColumnTransformer(transformers=[
        ('num', numeric_transformer, NUMERIC_FEATURES),
        ('cat', categorical_transformer, CATEGORICAL_FEATURES)
    ])

    return preprocessor


def split_features(df: pd.DataFrame, test_size=0.2, random_state=42):
    X = df[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
    y = df[TARGET]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, stratify=y, random_state=random_state)
    return X_train, X_test, y_train, y_test
