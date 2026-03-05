from logic.DOAS_results_parser import DOAS_results_parser
from datetime import date
import streamlit as st


def test_DOAS_results_parser():
    parser = DOAS_results_parser("data/Results_RTFit_CHOCHO.txt")
    df = parser.parse(measurement_date=date(2026, 3, 5))
    return df

st.dataframe(test_DOAS_results_parser())