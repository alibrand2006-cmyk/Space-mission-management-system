"""OrbitOps Mission Control Dashboard (Phase 3.1)."""
from __future__ import annotations

from pathlib import Path
import html
import sys
import importlib.util
from datetime import datetime, timezone

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from services.file_manager import FileManager
from services.mission_control import MissionControl


PALETTE = {
    "navy": "#E2EBF5",
    "blue": "#4DBED5",
    "slate": "#91A9BF",
    "background": "#08111D",
    "surface": "#101E2E",
    "transparent": "rgba(0,0,0,0)",
    "teal": "#42C9A1",
    "amber": "#E4B876",
    "red": "#E17C83",
    "border": "#22384C",
    "grid": "#23384C",
}

OPERATIONAL_STATUS_ORDER = ("Planned", "Active", "Completed", "Cancelled")
OPERATIONAL_STATUS_COLORS = {
    "Planned": PALETTE["blue"],
    "Active": PALETTE["teal"],
    "Completed": "#7A96D0",
    "Cancelled": PALETTE["red"],
}

HISTORICAL_OUTCOME_COLORS = {
    "Success": PALETTE["teal"],
    "Failure": PALETTE["red"],
    "Partial Failure": PALETTE["amber"],
    "Prelaunch Failure": PALETTE["slate"],
}

REQUIRED_HISTORICAL_COLUMNS = (
    "Company",
    "Location",
    "Date",
    "Time",
    "Rocket",
    "Mission",
    "RocketStatus",
    "Price",
    "MissionStatus",
)

DEFAULT_STATE_FILE = PROJECT_ROOT / "data" / "orbitops.json"
DEFAULT_HISTORICAL_CSV = PROJECT_ROOT / "data" / "reference" / "space_missions.csv"
STYLE_PATH = PROJECT_ROOT / "assets" / "style.css"
KAGGLE_DATASET_URL = "https://www.kaggle.com/datasets/mysarahmadbhat/space-missions"
CHART_FONT = {"family": "Segoe UI, Inter, sans-serif", "color": PALETTE["navy"], "size": 12}


def _inject_styles() -> None:
    """Load and inject OrbitOps stylesheet without Markdown parser interference."""
    if not STYLE_PATH.is_file():
        return
    css = STYLE_PATH.read_text(encoding="utf-8")
    st.html(f"<style>\n{css}\n</style>")


def load_preview_control(state_file: Path = DEFAULT_STATE_FILE) -> tuple[MissionControl, str | None]:
    """Load saved operational state read-only if present; never initialize or overwrite files."""
    if not state_file.is_file():
        return MissionControl(), None

    try:
        file_manager = FileManager(data_dir=state_file.parent)
        return file_manager.load_state(state_file.name), None
    except (FileNotFoundError, ValueError) as exc:
        return (
            MissionControl(),
            f"Saved operational state in {state_file.name} could not be loaded ({exc}). "
            "Displaying an empty in-memory MissionControl instance.",
        )


def _normalize_text_series(series: pd.Series) -> pd.Series:
    """Trim surrounding whitespace and collapse internal spacing while preserving missing values."""
    cleaned = series.astype("string").str.strip()
    cleaned = cleaned.str.replace(r"\s+", " ", regex=True)
    return cleaned.replace("", pd.NA)


def clean_historical_dataframe(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Validate, clean, and deduplicate historical mission records without fabricating values."""
    missing_cols = [col for col in REQUIRED_HISTORICAL_COLUMNS if col not in raw_df.columns]
    if missing_cols:
        raise ValueError(f"Missing required column(s): {', '.join(missing_cols)}")

    raw_rows = len(raw_df)
    if raw_rows == 0:
        raise ValueError("Historical dataset CSV contains zero rows.")

    df = raw_df.loc[:, list(REQUIRED_HISTORICAL_COLUMNS)].copy()

    for col in ("Company", "Location", "Rocket", "Mission", "RocketStatus", "MissionStatus"):
        df[col] = _normalize_text_series(df[col])

    df["Time"] = _normalize_text_series(df["Time"])
    df["DateParsed"] = pd.to_datetime(df["Date"], errors="coerce")

    price_text = df["Price"].astype("string").str.replace(",", "", regex=False).str.strip()
    df["PriceNumeric"] = pd.to_numeric(price_text, errors="coerce")

    valid_mask = (
        df["DateParsed"].notna()
        & df["Company"].notna()
        & df["Mission"].notna()
        & df["MissionStatus"].notna()
    )
    invalid_rows_dropped = int((~valid_mask).sum())
    df = df.loc[valid_mask].copy()

    if df.empty:
        raise ValueError("No valid historical records remain after date and field validation.")

    dedup_subset = [
        "Company",
        "Location",
        "DateParsed",
        "Time",
        "Rocket",
        "Mission",
        "RocketStatus",
        "PriceNumeric",
        "MissionStatus",
    ]
    before_dedup = len(df)
    df = df.drop_duplicates(subset=dedup_subset, keep="first").copy()
    duplicates_removed = int(before_dedup - len(df))

    df["Year"] = df["DateParsed"].dt.year.astype(int)
    df["DateISO"] = df["DateParsed"].dt.strftime("%Y-%m-%d")

    stats = {
        "raw_rows": int(raw_rows),
        "valid_rows": int(len(df)),
        "invalid_rows_dropped": invalid_rows_dropped,
        "duplicates_removed": duplicates_removed,
    }
    return df, stats


def _read_csv_with_encoding_fallback(csv_path: Path) -> pd.DataFrame:
    """Read CSV safely with UTF-8 first and Latin-1 fallback for legacy European characters."""
    last_error = None
    for encoding in ("utf-8", "latin-1"):
        try:
            return pd.read_csv(csv_path, encoding=encoding)
        except UnicodeDecodeError as exc:
            last_error = exc
    raise ValueError(f"Unable to decode CSV file: {last_error}")


@st.cache_data(show_spinner=False)
def _load_cached_historical_data(csv_path_str: str, mtime_ns: int) -> tuple[pd.DataFrame, dict]:
    """Cached read-only loader keyed by path and file modification timestamp."""
    del mtime_ns  # Used strictly to invalidate cache if CSV file changes on disk.
    raw_df = _read_csv_with_encoding_fallback(Path(csv_path_str))
    return clean_historical_dataframe(raw_df)


def load_historical_data(
    csv_path: Path = DEFAULT_HISTORICAL_CSV,
) -> tuple[pd.DataFrame | None, dict | None, str | None]:
    """Load historical space missions CSV safely; return (df, stats, issue_message)."""
    if not csv_path.is_file():
        return None, None, "missing"

    try:
        mtime_ns = csv_path.stat().st_mtime_ns
        df, stats = _load_cached_historical_data(str(csv_path), mtime_ns)
        return df, stats, None
    except Exception as exc:
        return None, None, str(exc)


def _determine_operational_status(summary: dict) -> tuple[str, str]:
    """Determine header status label and CSS modifier strictly from MissionControl.get_summary()."""
    if summary["active_missions"] > 0:
        return "Active missions", "active"

    if any(
        summary[key] > 0
        for key in ("total_vehicles", "total_astronauts", "total_missions")
    ):
        return "Registry populated", "ready"

    return "No operational records", "standby"


def _render_header(summary: dict) -> None:
    """Render compact deep-navy identity bar using st.html to avoid Markdown issues."""
    status_label, status_modifier = _determine_operational_status(summary)
    st.html(
        f"""
        <div class="oo-topbar">
            <div>
                <p class="oo-topbar-eyebrow">ORBITOPS</p>
                <h1 class="oo-topbar-title">Mission Control Dashboard</h1>
                <p class="oo-topbar-subtitle">
                    Fleet, crew and mission operations
                </p>
            </div>
            <div class="oo-topbar-right">
                <div class="oo-status-badge oo-status-badge--{html.escape(status_modifier)}">
                    <span class="oo-status-dot"></span>
                    <span>{html.escape(status_label)}</span>
                </div>
            </div>
        </div>
        """
    )


def _render_section_bar(title: str, tag: str) -> None:
    """Render a compact section header bar."""
    st.html(
        f"""
        <div class="oo-section-bar">
            <h2 class="oo-section-title">{html.escape(title)}</h2>
            <p class="oo-section-tag">{html.escape(tag)}</p>
        </div>
        """
    )


def _render_card_heading(title: str, subtitle: str) -> None:
    """Render a compact card title and subtitle inside a native container."""
    st.html(
        f"""
        <p class="oo-card-heading">{html.escape(title)}</p>
        <p class="oo-card-subheading">{html.escape(subtitle)}</p>
        """
    )


def _render_operational_empty_breakdown(summary: dict) -> None:
    """Render a compact zero-count breakdown instead of a blank chart when no missions exist."""
    counts = (
        ("Planned", summary["planned_missions"], PALETTE["blue"]),
        ("Active", summary["active_missions"], PALETTE["teal"]),
        ("Completed", summary["completed_missions"], PALETTE["navy"]),
        ("Cancelled", summary["cancelled_missions"], PALETTE["red"]),
    )
    cells = "".join(
        f"""
        <div class="oo-status-cell">
            <span class="oo-status-cell-label">
                <span class="oo-status-swatch" style="background-color: {color};"></span>
                <span>{html.escape(label)}</span>
            </span>
            <span class="oo-status-cell-val">{count}</span>
        </div>
        """
        for label, count, color in counts
    )
    st.html(f'<div class="oo-status-strip">{cells}</div>')
    st.caption("Mission status counts will update when missions are registered.")


def _apply_chart_style(fig: go.Figure, height: int, left: int = 64,
                       right: int = 38, bottom: int = 48) -> go.Figure:
    """Consistent chart styling; reserve real space for categorical tick labels."""
    fig.update_layout(
        height=height,
        autosize=True,
        margin={"l": left, "r": right, "t": 20, "b": bottom, "pad": 4},
        paper_bgcolor=PALETTE["surface"],
        plot_bgcolor=PALETTE["surface"],
        font=CHART_FONT,
        showlegend=False,
    )
    fig.update_xaxes(automargin=True, gridcolor=PALETTE["grid"],
                     zerolinecolor=PALETTE["border"], tickfont={"size": 11})
    fig.update_yaxes(automargin=True, gridcolor=PALETTE["grid"],
                     zerolinecolor=PALETTE["border"], tickfont={"size": 11})
    return fig


def _horizontal_counts(labels, values, colors, height, x_title, left=135):
    """Build one trace with clear category labels and visible count annotations."""
    import plotly.graph_objects as go
    maximum = max(values, default=0)
    fig = go.Figure(go.Bar(
        y=labels, x=values, orientation="h", marker_color=colors,
        width=0.59, text=[f"{v:,}" for v in values],
        textposition="outside", cliponaxis=False,
        hovertemplate="%{y}: %{x:,}<extra></extra>",
    ))
    _apply_chart_style(fig, height, left=left, right=55)
    fig.update_xaxes(title_text=x_title, range=[0, max(maximum * 1.27, 2)],
                     dtick=1 if maximum <= 9 else None)
    fig.update_yaxes(title_text=None, categoryorder="array",
                     categoryarray=list(reversed(labels)), showgrid=False)
    return fig


def _build_operational_status_chart(summary: dict) -> go.Figure:
    labels = list(OPERATIONAL_STATUS_ORDER)
    values = [summary[f"{label.lower()}_missions"] for label in labels]
    return _horizontal_counts(labels, values,
                              [OPERATIONAL_STATUS_COLORS[x] for x in labels],
                              240, "Missions", left=120)


def _build_historical_trend_chart(hist_df: pd.DataFrame, year_range=None) -> go.Figure:
    """Annual launch totals including zero-launch years within the active selection."""
    import plotly.graph_objects as go
    start, end = year_range or (int(hist_df["Year"].min()), int(hist_df["Year"].max()))
    yearly = hist_df.groupby("Year").size().reindex(range(start, end + 1), fill_value=0)
    rolling = yearly.rolling(window=5, min_periods=1).mean()
    fig = go.Figure([
        go.Scatter(name="Annual launches", x=yearly.index.tolist(),
                   y=yearly.tolist(), mode="lines+markers" if len(yearly) == 1 else "lines",
                   line={"color": PALETTE["blue"], "width": 2.2},
                   fill="tozeroy", fillcolor="rgba(82,127,168,0.14)",
                   hovertemplate="%{x}: %{y:,} launches<extra></extra>"),
        go.Scatter(name="5-year trailing mean", x=yearly.index.tolist(),
                   y=rolling.tolist(), mode="lines+markers" if len(yearly) == 1 else "lines",
                   line={"color": PALETTE["navy"], "width": 1.6, "dash": "dash"},
                   hovertemplate="%{x}: %{y:.1f} average<extra></extra>"),
    ])
    _apply_chart_style(fig, 300, left=62, bottom=52)
    fig.update_layout(showlegend=True, margin_t=48,
                      legend={"orientation": "h", "y": 1.03, "yanchor": "bottom",
                              "x": 0, "font": {"size": 10}})
    fig.update_xaxes(title_text="Year", tickformat="d", showgrid=False)
    fig.update_yaxes(title_text="Launches", rangemode="nonnegative")
    return fig


def _build_historical_outcome_chart(hist_df: pd.DataFrame) -> go.Figure:
    counts = hist_df["MissionStatus"].value_counts()
    labels = [x for x in HISTORICAL_OUTCOME_COLORS if x in counts.index]
    labels += sorted(x for x in counts.index if x not in labels)
    return _horizontal_counts(labels, [int(counts[x]) for x in labels],
                              [HISTORICAL_OUTCOME_COLORS.get(x, PALETTE["slate"]) for x in labels],
                              max(300, 44 * len(labels) + 80), "Launches", left=148)


def _build_top_organizations_chart(hist_df: pd.DataFrame) -> go.Figure:
    counts = hist_df["Company"].value_counts().head(10)
    labels = counts.index.tolist()
    left = min(245, max(145, 7 * max(map(len, labels), default=0) + 24))
    return _horizontal_counts(labels, counts.astype(int).tolist(), PALETTE["navy"],
                              max(280, 26 * len(labels) + 80), "Launches", left=left)


def _render_missing_historical_notice() -> None:
    """Show clear dataset installation instructions when space_missions.csv is absent."""
    st.info(
        "Historical reference dataset not found at `data/reference/space_missions.csv`. "
        f"Download *Space Missions from 1957 to 2022* from {KAGGLE_DATASET_URL} "
        "and save the CSV file to `data/reference/space_missions.csv` to enable historical analytics."
    )


def _prepare_operational_missions_df(missions: list[dict]) -> pd.DataFrame:
    """Convert MissionControl mission records into a clean display DataFrame."""
    rows = []
    for mission in missions:
        crew_members = mission["crew_members"]
        if crew_members:
            crew_display = ", ".join(crew_members)
        elif mission["mission_type"] == "Crewed":
            crew_display = "Unassigned"
        else:
            crew_display = "N/A"

        rows.append(
            {
                "Mission ID": mission["mission_id"],
                "Mission Name": mission["name"],
                "Type": mission["mission_type"],
                "Destination": mission["destination"],
                "Launch Date": mission["launch_date"],
                "Vehicle": mission["vehicle_id"] or "Unassigned",
                "Crew": crew_display,
                "Status": mission["status"],
                "Objective": mission["objective"],
            }
        )
    return pd.DataFrame(rows)


def _render_operational_records_section(missions: list[dict]) -> None:
    """Render interactive operational mission records table with search, filter, and sort."""
    _render_section_bar(
        "Operational Mission Records",
        f"Registry · {len(missions)} records",
    )

    if not missions:
        st.info(
            "No operational missions are currently registered in MissionControl. "
            "Records saved in `data/orbitops.json` or created in the system will appear here."
        )
        return

    search_col, status_col, sort_col = st.columns([2, 1, 1], gap="small")
    with search_col:
        search_query = st.text_input(
            "Search Missions",
            value="",
            placeholder="Filter by ID, name, destination, vehicle, or objective",
            key="op_mission_search",
        ).strip().lower()
    with status_col:
        status_filter = st.selectbox(
            "Status Filter",
            options=["All", *OPERATIONAL_STATUS_ORDER],
            index=0,
            key="op_mission_status_filter",
        )
    with sort_col:
        sort_option = st.selectbox(
            "Sort By",
            options=[
                "Launch Date (Newest)",
                "Launch Date (Oldest)",
                "Mission ID (A–Z)",
                "Mission Name (A–Z)",
                "Status",
            ],
            index=0,
            key="op_mission_sort",
        )

    df = _prepare_operational_missions_df(missions)

    if status_filter != "All":
        df = df.loc[df["Status"] == status_filter]

    if search_query:
        searchable_cols = ["Mission ID", "Mission Name", "Destination", "Vehicle", "Objective", "Type"]
        match_mask = df[searchable_cols].apply(
            lambda col: col.astype(str).str.lower().str.contains(search_query, regex=False)
        ).any(axis=1)
        df = df.loc[match_mask]

    if df.empty:
        st.info("No operational missions match the active search or status filter.")
        return

    sort_map = {
        "Launch Date (Newest)": ("Launch Date", False),
        "Launch Date (Oldest)": ("Launch Date", True),
        "Mission ID (A–Z)": ("Mission ID", True),
        "Mission Name (A–Z)": ("Mission Name", True),
        "Status": ("Status", True),
    }
    sort_col_name, ascending = sort_map[sort_option]
    if sort_col_name == "Mission ID":
        df = df.sort_values(by="Mission ID", ascending=ascending)
    else:
        df = df.sort_values(by=[sort_col_name, "Mission ID"], ascending=[ascending, True])

    st.dataframe(
        df,
        width="stretch",
        hide_index=True,
        row_height=34,
        column_config={
            "Mission ID": st.column_config.TextColumn("Mission ID", width="small"),
            "Mission Name": st.column_config.TextColumn("Mission Name", width="medium"),
            "Type": st.column_config.TextColumn("Type", width="small"),
            "Destination": st.column_config.TextColumn("Destination", width="small"),
            "Launch Date": st.column_config.TextColumn("Launch Date", width="small"),
            "Vehicle": st.column_config.TextColumn("Vehicle", width="small"),
            "Crew": st.column_config.TextColumn("Crew", width="medium"),
            "Status": st.column_config.TextColumn("Status", width="small"),
            "Objective": st.column_config.TextColumn("Objective", width="large"),
        },
    )


def _render_historical_section(
    hist_df: pd.DataFrame | None,
    hist_stats: dict | None,
    hist_error: str | None,
) -> None:
    """Render the separate historical spaceflight analytics section with interactive filters."""
    _render_section_bar(
        "Archive filters",
        "Kaggle reference archive · Not live telemetry",
    )

    if hist_error == "missing":
        _render_missing_historical_notice()
        return

    if hist_error is not None or hist_df is None or hist_stats is None:
        st.warning(f"Historical dataset could not be loaded: {hist_error}")
        return

    min_year = int(hist_df["Year"].min())
    max_year = int(hist_df["Year"].max())
    all_orgs = sorted(hist_df["Company"].dropna().unique().tolist())
    all_outcomes = sorted(hist_df["MissionStatus"].dropna().unique().tolist())

    filter_col1, filter_col2, filter_col3 = st.columns([1.15, 1.45, 1.4], gap="small")
    with filter_col1:
        if min_year < max_year:
            selected_years = st.slider(
                "Launch Year Range",
                min_value=min_year,
                max_value=max_year,
                value=(min_year, max_year),
                key="hist_year_range",
            )
        else:
            selected_years = (min_year, max_year)
            st.text_input(
                "Launch Year",
                value=str(min_year),
                disabled=True,
                key="hist_single_year",
            )

    with filter_col2:
        selected_orgs = st.multiselect(
            "Organization",
            options=all_orgs,
            default=[],
            placeholder="All organizations",
            key="hist_org_filter",
        )

    with filter_col3:
        selected_outcomes = st.multiselect(
            "Mission Outcome",
            options=all_outcomes,
            default=[],
            placeholder="All outcomes",
            key="hist_outcome_filter",
        )

    filtered = hist_df.loc[
        (hist_df["Year"] >= selected_years[0]) & (hist_df["Year"] <= selected_years[1])
    ]
    if selected_orgs:
        filtered = filtered.loc[filtered["Company"].isin(selected_orgs)]
    if selected_outcomes:
        filtered = filtered.loc[filtered["MissionStatus"].isin(selected_outcomes)]

    launch_count = len(filtered)
    org_count = int(filtered["Company"].nunique()) if launch_count > 0 else 0
    if launch_count > 0:
        success_count = int((filtered["MissionStatus"] == "Success").sum())
        success_rate_display = f"{(success_count / launch_count) * 100:.1f}%"
        coverage_display = f"{int(filtered['Year'].min())}–{int(filtered['Year'].max())}"
    else:
        success_rate_display = "N/A"
        coverage_display = "N/A"

    kpi_cols = st.columns(4, gap="small")
    with kpi_cols[0]:
        st.metric("Historical Launches", f"{launch_count:,}", border=True)
    with kpi_cols[1]:
        st.metric(
            "Mission Success Rate",
            success_rate_display,
            border=True,
            help="Calculated as MissionStatus == 'Success' divided by total validated launches in the active filter.",
        )
    with kpi_cols[2]:
        st.metric("Organizations", f"{org_count:,}", border=True)
    with kpi_cols[3]:
        st.metric("Coverage Period", coverage_display, border=True)

    def reset_archive():
        if min_year < max_year:
            st.session_state.hist_year_range = (min_year,max_year)
        st.session_state.hist_org_filter = []
        st.session_state.hist_outcome_filter = []
        st.session_state.hist_mode = "Overview"
    reset,download,rest=st.columns([1,1.6,3])
    reset.button("Reset filters",on_click=reset_archive,width="stretch")
    download.download_button("Download CSV",filtered[list(REQUIRED_HISTORICAL_COLUMNS)].to_csv(index=False).encode("utf-8-sig"),
        "OrbitOps_launches.csv","text/csv",on_click="ignore",disabled=filtered.empty,width="stretch")
    if filtered.empty:
        st.info("No historical launch records match the selected year, organization, or outcome filters.")
        return

    import plotly.graph_objects as go
    import calendar
    gold,blue,green="#E0B17E","#80BCE4","#64CCAE"
    def chart(fig,key,height=310,select=None):
        fig.update_layout(height=height,margin=dict(t=18,r=24,b=32,l=22),
            paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",
            font=dict(family="Inter, Segoe UI, sans-serif",size=12,color="#CDD1D8"),
            hoverlabel=dict(bgcolor="#272B32",font_color="#FFFFFF",bordercolor="#626872"),
            legend=dict(orientation="h",y=1.03,yanchor="bottom",x=0),
            xaxis=dict(showgrid=False,automargin=True,zeroline=False),
            yaxis=dict(gridcolor="#31353B",automargin=True,zeroline=False))
        args={}
        if select:
            def choose():
                pts=st.session_state[key]["selection"]["points"]
                if pts:
                    val=pts[-1][select]
                    if select=="y": st.session_state.hist_org_filter=[val]
                    else: st.session_state.hist_year_range=(int(val),int(val))
            args=dict(on_select=choose,selection_mode="points")
        st.plotly_chart(fig,key=key,width="stretch",theme=None,
            config={"displaylogo":False,"scrollZoom":False,"modeBarButtonsToRemove":["lasso2d","select2d"]},**args)
    view=st.segmented_control("Analysis",["Overview","Compare","Calendar"],default="Overview",
        label_visibility="collapsed",key="hist_mode") or "Overview"
    years=list(range(selected_years[0],selected_years[1]+1))
    def series(data):
        return data.groupby("Year").size().reindex(years,fill_value=0)
    if view=="Overview":
        a,b=st.columns([1.65,1],gap="medium")
        with a:
            _render_card_heading("Launch activity","Select a point to isolate a year" if min_year<max_year else "Annual total")
            y=series(filtered)
            fig=go.Figure()
            fig.add_scatter(x=years,y=y.tolist(),mode="lines+markers",name="Launches",
                marker_size=7,line=dict(color=blue,width=2),fill="tozeroy",fillcolor="rgba(108,178,217,.12)",
                hovertemplate="%{y:,} launches<extra></extra>")
            if len(years)>=5:
                fig.add_scatter(x=years,y=y.rolling(5).mean().tolist(),name="5-year mean",mode="lines",
                    line=dict(color=gold,width=2,dash="dot"),hovertemplate="%{y:.1f} mean<extra></extra>")
            fig.update_layout(hovermode="closest",dragmode="zoom",clickmode="event+select")
            fig.update_xaxes(tickformat="d",showspikes=True,spikemode="across",spikecolor=gold,
                             dtick=1 if len(years)<8 else None)
            fig.update_yaxes(rangemode="tozero")
            chart(fig,"annual",select="x" if min_year<max_year else None)
        with b:
            _render_card_heading("Mission outcomes","Share of the filtered archive")
            counts=filtered.MissionStatus.value_counts()
            colors={"Success":green,"Failure":"#E38981","Partial Failure":gold,"Prelaunch Failure":"#A0A9BC"}
            fig=go.Figure(go.Pie(labels=counts.index.tolist(),values=counts.tolist(),hole=.77,
                marker=dict(colors=[colors.get(x,blue) for x in counts.index]),sort=False,textinfo="none",
                hovertemplate="%{label}<br>%{value:,} launches · %{percent}<extra></extra>"))
            fig.add_annotation(x=.5,y=.5,text=success_rate_display+"<br><span style='font-size:12px'>Success</span>",font_size=23,showarrow=False)
            fig.update_layout(legend=dict(y=-.06,yanchor="top",font_size=10))
            chart(fig,"outcomes")
        _render_card_heading("Launch organizations","Select a bar to filter the archive by organization")
        rank=filtered.Company.value_counts().head(10).sort_values()
        fig=go.Figure(go.Bar(y=rank.index.tolist(),x=rank.tolist(),orientation="h",
             marker_color=[gold if x==rank.max() else blue for x in rank],text=rank.tolist(),
             texttemplate="%{text:,}",textposition="outside",cliponaxis=False,
             hovertemplate="%{y}<br>%{x:,} launches<extra></extra>"))
        fig.update_xaxes(range=[0,rank.max()*1.15])
        fig.update_yaxes(type="category",showgrid=False)
        chart(fig,"org_rank",max(155,40*len(rank)+50),"y")
    elif view=="Compare":
        names=filtered.Company.value_counts().index.tolist()
        if len(names)<2:
            st.info("Include at least two organizations in the filters above to compare them.")
        else:
            a,b=st.columns(2)
            first=a.selectbox("First organization",names)
            second=b.selectbox("Second organization",[n for n in names if n!=first])
            fig=go.Figure()
            rows=[]
            for org,color in [(first,blue),(second,gold)]:
                part=filtered[filtered.Company==org]
                fig.add_scatter(name=str(org),x=years,y=series(part).tolist(),mode="lines+markers",
                    line_color=color,hovertemplate="%{y:,} launches<extra>%{fullData.name}</extra>")
                rows.append({"Organization":org,"Launches":len(part),"Successes":int(part.MissionStatus.eq("Success").sum()),
                    "Success rate":f'{part.MissionStatus.eq("Success").mean():.1%}'})
            fig.update_layout(hovermode="x unified")
            fig.update_xaxes(tickformat="d")
            chart(fig,"compare",360)
            st.dataframe(pd.DataFrame(rows),hide_index=True,width="stretch")
    else:
        _render_card_heading("Monthly launches","Each cell shows the number of launches in the current selection")
        matrix=pd.crosstab(filtered.DateParsed.dt.month,filtered.Year).reindex(index=range(1,13),columns=years,fill_value=0)
        fig=go.Figure(go.Heatmap(z=matrix.values.tolist(),x=list(map(str,years)),y=list(calendar.month_abbr)[1:],
            colorscale=["#252931","#35526A","#67A4C7","#F1CC91"],xgap=1,ygap=2,zmin=0,zmax=max(1,int(matrix.values.max())),
            hovertemplate="%{y} %{x}<br>%{z} launches<extra></extra>"))
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(type="category")
        chart(fig,"monthly",390)
        _render_card_heading("Success by decade","Filtered years only")
        decades=filtered.MissionStatus.eq("Success").groupby(filtered.Year//10*10).agg(["sum","size"])
        fig=go.Figure(go.Bar(x=[str(d)+"s" for d in decades.index],y=(100*decades["sum"]/decades["size"]).tolist(),
            marker_color=green,customdata=decades.values.tolist(),hovertemplate="%{x} · %{y:.1f}%<br>%{customdata[0]} of %{customdata[1]}<extra></extra>"))
        fig.update_yaxes(range=[0,105],ticksuffix="%")
        chart(fig,"decades",255)
    with st.expander("Matching launch records"):
        st.dataframe(filtered[list(REQUIRED_HISTORICAL_COLUMNS)],hide_index=True,width="stretch")
    st.caption(
        f"Source: [Kaggle Space Missions]({KAGGLE_DATASET_URL}) · "
        f"{hist_stats['valid_rows']:,} validated unique rows "
        f"({hist_stats['duplicates_removed']} duplicate removed, "
        f"{hist_stats['invalid_rows_dropped']} invalid rows excluded) · "
        "Success rate uses MissionStatus == 'Success' / total launches and excludes RocketStatus."
    )


def _space_module():
    path=PROJECT_ROOT/"pages"/"07_space_view.py"
    spec=importlib.util.spec_from_file_location("orbitops_dashboard_space",path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _console_kpis(summary):
    items=[
       ("Active missions", summary["active_missions"], f'{summary["total_missions"]} total missions'),
       ("Spacecraft", summary["total_spacecraft"], "Fleet total"),
       ("Satellites", summary["total_satellites"], "Registered"),
       ("Available crew", summary["available_astronauts"], f'{summary["total_astronauts"]} registered')
    ]
    cards="".join(f'<div class="oo-kpi"><div class="oo-kpi-label">{html.escape(label)}</div>'
        f'<div class="oo-kpi-value{" is-active" if i==0 and value else ""}">{value}</div>'
        f'<div class="oo-kpi-note">{html.escape(note)}</div></div>' for i,(label,value,note) in enumerate(items))
    st.html(f'<div class="oo-kpis">{cards}</div>')


def _mission_state_panel(summary):
    total=summary["total_missions"]
    cells=[]
    for status in OPERATIONAL_STATUS_ORDER:
        count=summary[f"{status.lower()}_missions"]
        color=OPERATIONAL_STATUS_COLORS[status]
        width=count/total*100 if total else 0
        cells.append(f'<div class="oo-state"><span>{status}</span><b>{count}</b><div class="oo-state-bar"><div style="width:{width:.1f}%;background:{color}"></div></div></div>')
    st.html('<div class="oo-panel"><div class="oo-panel-header"><b>Mission lifecycle</b>'
            '<span>Registry</span></div><div class="oo-panel-body"><div class="oo-state-grid">'+
            "".join(cells)+'</div></div></div>')


def render_dashboard(control: MissionControl, historical_csv_path: Path=DEFAULT_HISTORICAL_CSV,
                     include_history: bool=True, space_module=None) -> None:
    if not isinstance(control,MissionControl):
        raise ValueError("Invalid MissionControl object.")
    _inject_styles()
    sm=space_module or _space_module()
    summary=control.get_summary()
    missions=control.get_all_missions()
    status,modifier=_determine_operational_status(summary)
    now=datetime.now(timezone.utc).strftime("%d %b %Y · %H:%M UTC")
    st.html(f'<div class="oo-console-header scene-1"><div><h1>Mission control</h1>'
            '<p>Fleet and crew overview</p></div><div class="oo-topbar-right">'
            f'<span class="oo-status-badge oo-status-badge--{modifier}"><i class="oo-status-dot"></i>{html.escape(status)}</span>'
            f'<span class="oo-clock">{now}</span></div></div>')
    _console_kpis(summary)
    from orbitops_tracker import map_view,playback
    active=sm.get_active_objects(control)
    lookup={o["id"]:o for o in active}
    archive={m.mission_id:m for m in control.missions.values() if m.status=="Completed"}
    view=st.segmented_control("Tracking mode",["Active fleet","Completed missions"],
        default="Active fleet" if active or not archive else "Completed missions",
        label_visibility="collapsed",key="overview_mode") or "Active fleet"
    replay=view=="Completed missions"
    left,right=st.columns([2.05,1],gap="medium")
    with left:
        obj=None
        if replay:
            if archive:
                mid=st.selectbox("Completed flight",sorted(archive,reverse=True),
                    format_func=lambda k:f"{k} · {archive[k].name} · {archive[k].destination}")
                past=archive[mid]
                st.caption("Illustrative replay · Flight history and fuel stay unchanged.")
                playback(sm,past)
            else:
                st.info("Completed missions will appear here after your first flight.")
        elif active:
            options=sorted(lookup,key=lambda k:lookup[k]["body"]!="Earth")
            if st.session_state.get("dashboard_focus") not in options:
                st.session_state.dashboard_focus=options[0]
            pick,action=st.columns([3,1.5],vertical_alignment="bottom")
            with pick:
                selected=st.selectbox("Focus vehicle",options,format_func=lambda k:
                    f'{lookup[k]["name"]} · {k} · {lookup[k]["body"]}',key="dashboard_focus")
            obj=lookup[selected]
            body=obj["body"]
            with action:
                show=st.toggle("Open 3D view",key="orbit_preview") if body=="Earth" else True
            candidates=[o for o in active if o["body"]==body]
            if body=="Other":
                st.info("This destination has no orbital map. Saved mission details are shown alongside.")
            elif show:
                mode=body+" transfer" if body!="Earth" else "Earth orbit"
                sm.render_viewer(candidates,selected,mode,compact=True)
            else:
                map_view(sm,candidates,selected)
        else:
            st.info("No active flights. Launch a mission or select Completed missions to replay a journey.")
        _mission_state_panel(summary)
    with right:
        if replay and archive:
            _render_card_heading("Flight record","Completed · archived assignments")
            for label,value in [("Mission",past.name),("Planned date",past.launch_date),("Destination",past.destination),
                                ("Vehicle",past.vehicle_id),("Crew",", ".join(past.crew_members) or "Uncrewed"),("Objective",past.objective)]:
                st.html(f'<div class="oo-data-row"><span>{label}</span><b>{html.escape(str(value))}</b></div>')
        elif obj:
            from orbitops_resources import panel
            try:
                panel(control.get_mission(obj["mission_id"]),control.get_vehicle(obj["id"]))
            except (ValueError,OSError,KeyError,TypeError) as exc:
                st.warning(f"Resource simulation unavailable · {exc}")
            sm.render_telemetry(obj,body)
        with st.container(border=True):
            _render_card_heading("Fleet readiness","Registry resources")
            ready=summary["available_astronauts"]
            total=summary["total_astronauts"]
            st.progress(ready/total if total else 0,text=f"Available crew · {ready} / {total}")
            count=sum(v.status=="Available" for v in control.vehicles.values())
            fleet=summary["total_vehicles"]
            st.progress(count/fleet if fleet else 0,text=f"Available vehicles · {count} / {fleet}")
    with st.container(border=True):
        _render_operational_records_section(missions)
    if include_history:
        _render_historical_section(*load_historical_data(historical_csv_path))

def render_analytics(control=None):
    _inject_styles()
    st.html('<div class="oo-console-header scene-8"><div><h1>Launch archive</h1><p>Historical launches from the Kaggle archive</p></div></div>')
    _render_historical_section(*load_historical_data())



if __name__ == "__main__":
    st.set_page_config(
        page_title="OrbitOps — Mission Control Dashboard",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    preview_control, preview_warning = load_preview_control()
    if preview_warning:
        st.warning(preview_warning)
    render_dashboard(preview_control)
