"""Read-only adapters for the original project artifacts."""

import json
import pandas as pd
import streamlit as st
from src.config import PROCESSED_DIR, MODELS_DIR
from src.analytics import load_retail_data


@st.cache_data(show_spinner=False, max_entries=35)
def _read(path, stamp):
    if path.suffix == ".json":
        return json.loads(path.read_text(encoding="utf-8-sig"))
    if path.suffix == ".parquet":
        return pd.read_parquet(path)
    return pd.read_csv(
        path, dtype={k: str for k in ("CustomerID", "StockCode", "InvoiceNo")}
    )


def read(name, folder=PROCESSED_DIR):
    path = folder / name
    return _read(path, path.stat().st_mtime_ns)


def csv(name):
    return read(name + ".csv")


def metadata():
    return read("association_rules_meta.json", MODELS_DIR)


def reference():
    return read("rfm_metadata.json")["reference_date"]


@st.cache_resource(show_spinner=False, max_entries=1)
def retail(stamp):
    return load_retail_data()


def transactions():
    return retail((PROCESSED_DIR / "cleaned_retail.parquet").stat().st_mtime_ns)


@st.cache_resource(show_spinner=False, max_entries=1)
def _joined(stamps):
    return read("cleaned_customer_retail.parquet").merge(
        csv("customer_segments")[["CustomerID", "ClusterID"]],
        on="CustomerID",
        validate="many_to_one",
    )


def customers():
    return _joined(
        tuple(
            (PROCESSED_DIR / f).stat().st_mtime_ns
            for f in ["customer_segments.csv", "cleaned_customer_retail.parquet"]
        )
    )
