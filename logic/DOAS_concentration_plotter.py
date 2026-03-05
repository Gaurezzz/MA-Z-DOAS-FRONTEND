import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy.interpolate import griddata

from entities.meditions_point import meditions_point


class DOAS_concentration_plotter:
    """
    Builds a 2D concentration map from DOAS RTFit results.

    Workflow:
        1. __init__         → create the 2D grid and assign each grid point to
                              an azimuth sector (done once per monitoring point).
        2. get_concentration_map(df, set_index, elevation_index)
                            → extract concentrations from the DataFrame, assign
                              them to grid points, interpolate → returns a 2D array.
        3. plot(concentration_grid, set_index, elevation_index)
                            → receives the interpolated array and returns a
                              Plotly figure ready for st.plotly_chart().
    """

    def __init__(
        self,
        point: meditions_point,
        gas: str,
        sector_half_width: float = 15.0,
        max_radius_km: float = 12.0,
        x_resolution: int = 100,
        y_resolution: int = 100,
        x_limits_km: tuple[float, float] = (-12.0, 12.0),
        y_limits_km: tuple[float, float] = (-12.0, 12.0),
    ) -> None:
        """
        Parameters
        ----------
        point             : meditions_point with the instrument's azimuth/elevation lists.
        gas               : Trace gas name (e.g. "CHOCHO") used to build column names.
        sector_half_width : Half-width of each azimuth sector in degrees (default 15°).
        max_radius_km     : Maximum measurement radius in km (default 12 km).
        x_resolution      : Number of grid points along the X axis (default 100).
        y_resolution      : Number of grid points along the Y axis (default 100).
        x_limits_km       : (min, max) extent of the grid in km along X (default −12, 12).
        y_limits_km       : (min, max) extent of the grid in km along Y (default −12, 12).
        """
        self._point             = point
        self._gas               = gas.upper()
        self._sector_half_width = sector_half_width
        self._max_radius_km     = max_radius_km
        self._x_resolution      = x_resolution
        self._y_resolution      = y_resolution

        # Build the 2D Cartesian grid over the measurement area
        x_axis = np.linspace(x_limits_km[0], x_limits_km[1], x_resolution)
        y_axis = np.linspace(y_limits_km[0], y_limits_km[1], y_resolution)
        self._grid_x, self._grid_y = np.meshgrid(x_axis, y_axis, indexing="ij")

        # Assign every grid point to one azimuth sector (or to none)
        # Structure: [azimuth_idx] → [[x_indices], [y_indices]]
        self._sector_grid_indices: list[list[list[int]]] = [
            [[], []] for _ in point.azimuths
        ]
        self._sector_point_counts = np.zeros(len(point.azimuths), dtype=int)
        self._assign_sectors()

    @staticmethod
    def _is_angle_in_sector(
        sector_half_width: float, sector_center: float, angle: float
    ) -> bool:
        """
        Check whether `angle` falls inside the sector [sector_center ± sector_half_width].

        Handles the wrap-around at 0°/360° (e.g. a sector centred at 0° spans
        both 345° and 15°).
        """
        is_valid   = False
        sector_lower = sector_center - sector_half_width
        sector_upper = sector_center + sector_half_width

        if sector_lower < 0 or sector_upper > 360:
            if sector_lower < 0 and sector_upper <= 360:
                # Sector crosses North from below (e.g. −15° → wraps to 345°)
                sector_lower = 360 + sector_lower
                if 0 <= angle <= sector_upper:
                    is_valid = True
                elif sector_lower <= angle <= 360:
                    is_valid = True
            elif sector_lower >= 0 and sector_upper > 360:
                # Sector crosses North from above (e.g. 375° → wraps to 15°)
                sector_upper = sector_upper - 360
                if 0 <= angle <= sector_upper:
                    is_valid = True
                elif sector_lower <= angle <= 360:
                    is_valid = True
        else:
            if sector_lower <= angle <= sector_upper:
                is_valid = True

        return is_valid

    def _assign_sectors(self) -> None:
        """
        Iterate over every grid point and assign it to the azimuth sector it
        belongs to (first match wins; points outside the radius or between
        sectors are left unassigned).
        """
        rad_to_deg = 180.0 / np.pi

        for x in range(self._x_resolution):
            for y in range(self._y_resolution):
                x_km = self._grid_x[x][y]
                y_km = self._grid_y[x][y]
                distance_km = np.sqrt(x_km**2 + y_km**2)

                # Calculate the azimuth angle of this grid point (0° = North, CW)
                point_azimuth = 0.0
                if x_km != 0:
                    if   x_km > 0 and y_km >= 0:
                        point_azimuth = rad_to_deg * np.arctan2(abs(y_km), abs(x_km))
                    elif x_km < 0 and y_km >= 0:
                        point_azimuth = 180 - rad_to_deg * np.arctan2(abs(y_km), abs(x_km))
                    elif x_km < 0 and y_km < 0:
                        point_azimuth = 180 + rad_to_deg * np.arctan2(abs(y_km), abs(x_km))
                    elif x_km > 0 and y_km < 0:
                        point_azimuth = 360 - rad_to_deg * np.arctan2(abs(y_km), abs(x_km))

                # Assign to the first matching azimuth sector within the radius
                for azimuth_idx, azimuth_center in enumerate(self._point.azimuths):
                    within_radius = distance_km <= self._max_radius_km
                    within_sector = self._is_angle_in_sector(
                        self._sector_half_width, azimuth_center, point_azimuth
                    )
                    if within_radius and within_sector:
                        self._sector_grid_indices[azimuth_idx][0].append(x)
                        self._sector_grid_indices[azimuth_idx][1].append(y)
                        self._sector_point_counts[azimuth_idx] += 1
                        break

    def get_concentration_map(
        self, df: pd.DataFrame, set_index: int, elevation_index: int
    ) -> np.ndarray:
        """
        Build an interpolated 2D concentration map for a given measurement set
        and elevation angle.

        Parameters
        ----------
        df              : DataFrame returned by DOAS_results_parser.parse().
        set_index       : Row index in the DataFrame (0-based measurement set).
        elevation_index : Index into meditions_point.elevations list.

        Returns
        -------
        np.ndarray of shape (x_resolution, y_resolution) with interpolated
        concentrations. NaN where no data could be interpolated.
        """
        elevation_deg = self._point.elevations[elevation_index]

        # Collect (x_km, y_km, concentration) for every assigned grid point
        total_assigned_points  = int(self._sector_point_counts.sum())
        point_coords           = np.zeros((total_assigned_points, 2), dtype=float)
        point_concentrations   = np.zeros(total_assigned_points, dtype=float)
        current_idx            = 0

        for azimuth_idx, azimuth_deg in enumerate(self._point.azimuths):
            # Build the column name as produced by DOAS_results_parser
            column_name = f"Con[azi_{int(azimuth_deg):03d}_ele_{int(elevation_deg):03d}]"

            # Skip if this azimuth/elevation combination is absent
            if column_name not in df.columns:
                current_idx += self._sector_point_counts[azimuth_idx]
                continue

            concentration_value = float(df.loc[set_index, column_name])

            for point_idx in range(self._sector_point_counts[azimuth_idx]):
                x_index = self._sector_grid_indices[azimuth_idx][0][point_idx]
                y_index = self._sector_grid_indices[azimuth_idx][1][point_idx]
                point_coords[current_idx][0]         = self._grid_x[x_index][y_index]
                point_coords[current_idx][1]         = self._grid_y[x_index][y_index]
                point_concentrations[current_idx]    = concentration_value
                current_idx += 1

        # Interpolate scattered sector values onto the full grid using cubic splines
        concentration_grid = griddata(
            point_coords,
            point_concentrations,
            (self._grid_x, self._grid_y),
            method="cubic",
        )
        return concentration_grid

    def plot(
        self, concentration_grid: np.ndarray, time: str, elevation_index: int
    ) -> go.Figure:
        """
        Build a Plotly contour figure from an interpolated concentration map.

        Parameters
        ----------
        concentration_grid : 2D array returned by get_concentration_map().
        time               : Time string (HH:MM:SS) shown in the plot title.
        elevation_index    : Used only for the plot title.

        Returns
        -------
        plotly.graph_objects.Figure ready for st.plotly_chart().
        """
        elevation_deg = self._point.elevations[elevation_index]

        fig = go.Figure(
            go.Contour(
                z=concentration_grid.T,    # Plotly expects (y, x) orientation
                x=self._grid_x[:, 0],     # 1-D x axis (km)
                y=self._grid_y[0, :],     # 1-D y axis (km)
                colorscale="RdYlGn_r",
                zmin=0,                    
                zmax=3705,                 
                colorbar=dict(title="Concentration (ug/m³)"),
                contours=dict(
                    coloring="heatmap",    
                ),
                line=dict(width=0),        
                ncontours=200,
                hovertemplate="x: %{x:.2f} km<br>y: %{y:.2f} km<br>Concentration: %{z:.2f} ug/m³<extra></extra>",
            )
        )

        fig.update_layout(
            title=(
                f"{self._gas} concentration at "
                f"elevation ({elevation_deg}°) at time {time}"
            ),
            xaxis_title="Distance East (km)",
            yaxis_title="Distance North (km)",
            yaxis=dict(scaleanchor="x"),  # keep aspect ratio square
        )

        return fig