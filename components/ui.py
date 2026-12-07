from html import escape
import streamlit as st
import plotly.express as px
from services.store import csv

NAVY = "#243B53"
BLUE = "#91B7DC"
COLORS = {
    "Khách hàng giá trị cao": "#6F97C2",
    "Khách hàng tiềm năng": "#D3AF6A",
    "Khách hàng ít hoạt động": "#C88C9C",
}
ICONS = [
    "M3 17l6-6 4 4 8-10 M15 5h6v6",
    "M5 3h14v18l-4-2-3 2-3-2-4 2z M9 8h6 M9 12h6",
    "M12 2l9 5v10l-9 5-9-5V7z M3 7l9 5 9-5 M12 12v10",
    "M21 12a9 9 0 1 1-9-9 M17 12a5 5 0 1 1-5-5 M12 12l9-9 M17 3v4h4",
]


def fmt(v, d=0):
    return f"{v:,.{d}f}".translate(str.maketrans(".,", ",."))


def money(v, d=0):
    return "£" + fmt(v, d)


def pct(v):
    return fmt(v, 2) + "%"


def title(t, s):
    st.html(f'<div class="title"><h1>{escape(t)}</h1><div>{escape(s)}</div></div>')


def note(text):
    st.html(f'<div class="note">{escape(text)}</div>')


def chip(name):
    st.html(
        f'<div class="chip" style="--segment:{COLORS.get(name, BLUE)}">{escape(name)}</div>'
    )


def cards(*items):
    for col, (label, value, hint), path in zip(st.columns(len(items)), items, ICONS):
        with col:
            st.markdown(
                f'<div class="kpi"><label>{escape(label)}</label><svg viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="{path}"/></svg><b>{escape(str(value))}</b><small>{escape(hint)}</small></div>',
                unsafe_allow_html=True,
            )


def panel(key):
    return st.container(border=True, key="panel_" + key)


def table(df, **kw):
    st.dataframe(df, hide_index=True, width="stretch", **kw)


def chart(fig, height=250, key=None):
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=8, b=40, t=10)
        if fig.data and fig.data[0].type == "pie"
        else dict(l=63, r=26, b=46, t=12),
        font=dict(color=NAVY, size=15),
        paper_bgcolor="white",
        plot_bgcolor="white",
        legend=dict(orientation="h", y=-0.23),
        hoverlabel=dict(bgcolor="white"),
    )
    fig.update_xaxes(title=None, showgrid=False, automargin=True, ticklabelstandoff=7)
    fig.update_yaxes(title=None, automargin=True, gridcolor="#E4EAF1", zeroline=False)
    st.plotly_chart(
        fig,
        width="stretch",
        theme=None,
        key=key,
        config={"displaylogo": False, "scrollZoom": False},
    )


def tabs(names, key, requested=None):
    if requested:
        st.session_state[key] = requested
    return st.tabs(names.split("|"), key=key, on_change="rerun")


def reset(*keys):
    def clear():
        for k in keys:
            st.session_state.pop(k, None)

    st.sidebar.button(
        "Đặt lại bộ lọc",
        icon=":material/restart_alt:",
        on_click=clear,
        args=(),
        width="stretch",
    )


def clusters():
    ev = csv("cluster_evaluation")
    for col, metric, label in zip(
        st.columns(2),
        ["Inertia", "Silhouette"],
        ["Elbow · Inertia", "Silhouette theo K"],
    ):
        with col, panel(metric):
            st.subheader(label)
            chart(
                px.line(
                    ev, x="K", y=metric, markers=True, color_discrete_sequence=[BLUE]
                )
            )
    best = ev.loc[ev.Silhouette.idxmax()]
    note(
        f"Silhouette cao nhất ở K = {int(best.K)} ({fmt(best.Silhouette, 4)}). K được chọn còn xét điểm khuỷu và khả năng diễn giải hành vi mua hàng."
    )
    table(ev)
    table(csv("segment_profiles"))
