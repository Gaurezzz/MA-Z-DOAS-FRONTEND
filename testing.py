from datetime import date

import streamlit as st
import pandas as pd


from entities.meditions_point import meditions_point
from logic.DOAS_results_parser import DOAS_results_parser
from logic.DOAS_concentration_plotter import DOAS_concentration_plotter

st.subheader("1 · Parser DataFrame")

parser = DOAS_results_parser("data/Results_RTFit_CHOCHO.txt")
df = parser.parse(measurement_date=date(2026, 3, 5))

st.dataframe(df)
st.write(f"Rows: {len(df)}  |  Columns: {len(df.columns)}")

st.subheader("2 · Concentration Map")

point = meditions_point(
    id=1,
    name="Tecapa",
    lat=13.5,
    lon=-88.5,
    azimuths=[0, 60, 120, 180, 240, 300],
    elevations=[0, 15, 30, 60, 75, 90],
)

plotter = DOAS_concentration_plotter(point=point, gas="CHOCHO")

elevation_index = st.selectbox(
    "Elevation",
    options=range(len(point.elevations)),
    format_func=lambda i: f"{point.elevations[i]}°",
)

elevation_deg = point.elevations[elevation_index]
time_column   = None
for azi in point.azimuths:
    candidate = f"Time[azi_{int(azi):03d}_ele_{int(elevation_deg):03d}]"
    if candidate in df.columns:
        time_column = candidate
        break

if time_column is None:
    st.error(f"No data available for elevation {elevation_deg}°")
    st.stop()

available_times = df[time_column].tolist()

selected_time = st.selectbox(
    "Time",
    options=available_times,
    format_func=lambda t: t.strftime("%H:%M:%S"),
)
set_index = available_times.index(selected_time)

concentration_grid = plotter.get_concentration_map(df, set_index, elevation_index)
fig = plotter.plot(concentration_grid, selected_time.strftime("%H:%M:%S"), elevation_index)

st.plotly_chart(fig, use_container_width=True)

st.subheader("3 · Complete and Incomplete Sets")

complete_rows   = []
incomplete_rows = []

for set_idx in range(len(df)):
    for ele in point.elevations:
        time_val = None
        for azi in point.azimuths:
            tc = f"Time[azi_{int(azi):03d}_ele_{int(ele):03d}]"
            if tc in df.columns:
                time_val = df.loc[set_idx, tc]
                break

        if time_val is None:
            continue  

        all_present = all(
            f"Con[azi_{int(azi):03d}_ele_{int(ele):03d}]" in df.columns
            for azi in point.azimuths
        )

        row = {"Elevation (°)": ele, "Time": time_val.strftime("%H:%M:%S")}
        if all_present:
            complete_rows.append(row)
        else:
            incomplete_rows.append(row)

df_complete   = pd.DataFrame(complete_rows)
df_incomplete = pd.DataFrame(incomplete_rows)

col1, col2 = st.columns(2)
with col1:
    st.write(f"**Complete** ({len(df_complete)}) — all azimuths present")
    st.dataframe(df_complete, use_container_width=True)
with col2:
    st.write(f"**Incomplete** ({len(df_incomplete)}) — some azimuth missing")
    st.dataframe(df_incomplete, use_container_width=True)
