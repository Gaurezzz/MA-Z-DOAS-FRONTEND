import pandas as pd
from datetime import date

class DOAS_results_parser:
    """
    Parses DOAS result files (e.g. Results_RTFit_CHOCHO.txt) into a
    structured pandas DataFrame.

    File format:
        - Row 0  : column headers  (Set, Time[azi_XXX_ele_YYY], ...)
        - Row 1  : units           (---, HH:MM:SS, ug/m3, ...)
        - Row 2+ : numeric data

    Column structure:
        The file contains one group of 10 columns per azimuth/elevation
        direction (e.g. azi_030_ele_015).  Each group holds:

        - Set                        : Sequential measurement set number (integer).
        - Time[azi_XXX_ele_YYY]      : Timestamp of the measurement (HH:MM:SS).
        - Error[azi_XXX_ele_YYY]     : Uncertainty in the timestamp (HH:MM:SS).
        - Con[azi_XXX_ele_YYY]       : Retrieved gas concentration (ug/m³).
        - Error[azi_XXX_ele_YYY]     : Uncertainty in the concentration (ug/m³).
        - SCD[azi_XXX_ele_YYY]       : Slant Column Density — total amount of gas
                                       along the optical path (molecules/m²).
        - Error[azi_XXX_ele_YYY]     : Uncertainty in the SCD (molecules/m²).
        - Shift[azi_XXX_ele_YYY]     : Spectral pixel shift applied during the
                                       DOAS fit to align reference and measured
                                       spectra (nm).
        - Error[azi_XXX_ele_YYY]     : Uncertainty in the spectral shift (nm).
        - Squeeze[azi_XXX_ele_YYY]   : Spectral squeeze factor — a multiplicative
                                       correction to the wavelength grid
                                       (dimensionless).
        - Error[azi_XXX_ele_YYY]     : Uncertainty in the squeeze factor
                                       (dimensionless).

        Where:
            azi_XXX  → viewing azimuth angle in degrees (e.g. azi_030 = 30°).
            ele_YYY  → viewing elevation angle in degrees (e.g. ele_015 = 15°).
    """

    SEPARATOR = ","

    def __init__(self, filepath: str) -> None:
        """
        Parameters
        ----------
        filepath : str
            Absolute or relative path to the RTFit .txt results file.
        """
        self.filepath = filepath
        self._df: pd.DataFrame | None = None


    def parse(self, measurement_date: date | None = None) -> pd.DataFrame:
        """
        Read the file, skip the units row, and return a clean DataFrame.

        Parameters
        ----------
        measurement_date : date | None
            The calendar date on which the measurements were taken
            (e.g. date(2026, 3, 5)).  When provided, Time[...] columns are
            converted to full datetime (date + HH:MM:SS).  When None, Time
            columns are kept as timedelta.

        Returns
        -------
        pd.DataFrame
            One row per measurement set.  Column names are stripped of
            leading/trailing whitespace.  The 'Set' column is kept as
            integer index.
        """
        with open(self.filepath, "r") as f:
            lines = f.readlines()

        # Extract and clean column names (first line)
        headers = [col.strip() for col in lines[0].split(self.SEPARATOR)]
        # Remove any trailing empty string caused by a trailing comma
        headers = [h for h in headers if h]

        # Deduplicate column names: the RTFit format reuses "Error[azi_XXX_ele_YYY]"
        # five times per direction group (for Time, Con, SCD, Shift and Squeeze errors).
        # We name them like "Error_Time[azi_XXX_ele_YYY]", "Error_Con[azi_XXX_ele_YYY]", etc. to avoid collisions.For example, for the direction group azi_000_ele_000, we rename:
        #   Error[azi_000_ele_000] after Time  → Error_Time[azi_000_ele_000]
        #   Error[azi_000_ele_000] after Con   → Error_Con[azi_000_ele_000]
        #   Error[azi_000_ele_000] after SCD   → Error_SCD[azi_000_ele_000]
        #   Error[azi_000_ele_000] after Shift  → Error_Shift[azi_000_ele_000]
        #   Error[azi_000_ele_000] after Squeeze→ Error_Squeeze[azi_000_ele_000]

        unique_headers: list[str] = []
        prev_field: str = ""
        for h in headers:
            if h.startswith("Error["):
                bracket = h[len("Error"):]
                unique_headers.append(f"Error_{prev_field}{bracket}")
            else:
                # Extract the field name (the part before the bracket)
                prev_field = h.split("[")[0]
                unique_headers.append(h)
        headers = unique_headers

        # lines[1] contains units like HH:MM:SS, ug/m3, etc.
        # We store them to use them later in the UI, but we skip them for the DataFrame.
        self.units = [u.strip() for u in lines[1].split(self.SEPARATOR)]

        # Parse data rows (everything from line 2 onwards)
        data_lines = lines[2:]

        rows = []
        for line in data_lines:
            line = line.strip()
            if not line:         
                continue

            values = [v.strip() for v in line.split(self.SEPARATOR)]
            # Drop trailing empty strings from trailing commas
            values = [v for v in values if v]

            rows.append(values)

        df = pd.DataFrame(rows, columns=headers)

        df["Set"] = pd.to_numeric(df["Set"], errors="coerce").astype("Int64")

        for col in df.columns:
            if col == "Set":
                continue

            # Error_Time columns contain the duration uncertainty (HH:MM:SS).
            if col.startswith("Error_Time["):
                df[col] = pd.to_timedelta(df[col], errors="coerce")
                continue

            # Time columns (e.g. Time[azi_030_ele_015]) contain "HH:MM:SS" strings.
            # If a measurement_date was provided, combine it with the time to produce
            # a full datetime.  Otherwise fall back to timedelta.
            if col.startswith("Time["):
                if measurement_date is not None:
                    df[col] = pd.to_datetime(
                        df[col].apply(
                            lambda t: f"{measurement_date.isoformat()} {t}"
                            if isinstance(t, str) and t
                            else pd.NaT
                        ),
                        errors="coerce",
                    )
                else:
                    df[col] = pd.to_timedelta(df[col], errors="coerce")
                continue

            # All other columns are numeric (Con, SCD, Shift, Squeeze and their errors).
            df[col] = pd.to_numeric(df[col], errors="coerce")

        self._df = df
        return df

    def get_units(self) -> dict[str, str]:
        """
        Return a mapping of {column_name: unit_string}.

        parse() must be called before this method.
        """
        if self._df is None:
            raise RuntimeError("Call parse() before get_units().")

        headers = list(self._df.columns)
        length = min(len(headers), len(self.units))
        return dict(zip(headers[:length], self.units[:length]))

