"""Accelerated classroom model. The registry remains the source of launch fuel."""
import time
from math import floor
import streamlit as st
from services.file_manager import FileManager

FILE = "flight_controls.json"
KEY = "__orbitops_resource_runs_v1__"
COLORS = {"Fuel":"#E2AF72","Battery":"#83BDF1","Oxygen":"#6DD4B2","Link":"#BAAFEF"}


class ResourceRun:
    def __init__(self, mission, vehicle, now=None):
        self.now = time.time() if now is None else now
        self.manager = FileManager()
        self.rows = self.manager.load_json(FILE) if self.manager.file_exists(FILE) else {}
        self.mid = mission.mission_id
        self.mode = self.rows.get(self.mid, "Running")
        self.base = float(vehicle.fuel_level)
        self.crew = len(mission.crew_members)
        self.signal = getattr(vehicle, "signal_strength", 100)
        self.run = self.rows.get(KEY, {}).get(self.mid) or self.initial()
        self.advance()
        # Older saves may already be at zero with the clock still running.
        if self.depleted and self.mode == "Running":
            self.run.update(start=None, remaining=0)
            self.change_mode("Hold")

    @property
    def depleted(self):
        return self.run["values"]["Battery"] <= 0

    def initial(self):
        values = {"Fuel":self.base, "Battery":100.}
        if self.crew:
            values["Oxygen"] = 100.
        return dict(values=values, minute=0, start=None, remaining=0, eco=False,
                    history=[[0, values.copy()]])

    def advance(self):
        r = self.run
        if self.depleted or self.mode != "Running" or r["start"] is None:
            return
        n = min(r["remaining"], max(0, floor(self.now-r["start"])))
        v = r["values"]
        for _ in range(n):
            r["minute"] += 1
            v["Fuel"] = max(0, v["Fuel"] - (.06 if self.crew else .035))
            v["Battery"] = max(0, round(v["Battery"] - (.09 if r["eco"] else .32), 8))
            if self.crew:
                v["Oxygen"] = max(0, v["Oxygen"] - .075*self.crew)
            r["history"].append([r["minute"], v.copy()])
            if self.depleted:
                break
        r["remaining"] -= n
        r["start"] = r["start"]+n if r["remaining"] else None
        r["history"] = r["history"][-121:]

    def save(self):
        self.rows.setdefault(KEY, {})[self.mid] = self.run
        self.manager.save_json(FILE, self.rows)

    def change_mode(self, mode):
        if mode == "Running" and self.depleted:
            raise ValueError("Reset the battery model before resuming.")
        self.mode = mode
        self.rows[self.mid] = mode
        self.run["start"] = self.now if mode=="Running" and self.run["remaining"] else None
        self.save()

    def action(self, label):
        r = self.run
        if label == "Reset model":
            self.run = self.initial()
        elif label == "Run 60 min" and self.mode=="Running" and not r["remaining"]:
            r.update(start=self.now, remaining=60)
        elif label in ("Save power","Normal power"):
            r["eco"] = label=="Save power"
        elif label in ("Battery fault","Oxygen leak") and self.mode=="Running":
            k = "Battery" if label=="Battery fault" else "Oxygen"
            r["values"][k] = min(15., r["values"][k])
            r["history"].append([r["minute"],r["values"].copy()])
            r["history"] = r["history"][-121:]
        else:
            raise ValueError("Flight state changed. Refresh the console.")
        self.save()


def panel(m, v, record=None):
    run = ResourceRun(m,v)
    compact = record is None
    running = run.mode=="Running" and run.run["remaining"]>0

    @st.fragment(run_every=3 if running else None)
    def readings():
        state = ResourceRun(m,v)
        r = state.run
        if run.mode != state.mode or (running and not r["remaining"]):
            st.rerun()
        levels = dict(r["values"], Link=0 if state.mode=="Link lost" else state.signal)
        mode = state.mode if state.mode!="Running" else ("Sampling" if r["remaining"] else "Ready")
        power = "Power saving" if r["eco"] else "Normal power"
        title = f'{mode} &nbsp; / &nbsp; T + {r["minute"]} min &nbsp; / &nbsp; {power}'
        bars = ""
        for k,x in levels.items():
            color = "#F18D85" if x<=20 else COLORS[k]
            bars += f'<div><div style="display:flex;justify-content:space-between">{k}<b style="color:{color};font-family:monospace">{x:.1f}%</b></div><div style="height:5px;background:#343941;margin-top:8px"><div style="width:{x}%;background:{color};height:5px"></div></div></div>'
        st.html(f'<div style="padding:14px 0;border-top:1px solid #42464d"><div style="font-size:13px;color:#c7d2df;margin-bottom:14px">Simulation &nbsp; / &nbsp; {title}</div><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(128px,1fr));gap:18px;color:#e5eaf1;font-size:14px">{bars}</div></div>')
        low = [k for k,x in levels.items() if x<=20 and k!="Link"]
        if state.depleted:
            st.error("Battery empty · Flight on hold. Use Reset model in Launch control, then Resume mission.")
        elif low:
            st.error("Low reserve · " + " / ".join(low) + " at or below 20%. Reset the model to restore simulated reserves.")
        if compact:
            if state.mode=="Link lost" or levels["Link"]<=30:
                st.warning("Check communications in Launch control.")
            return
        if len(r["history"])>1:
            import plotly.graph_objects as go
            fig = go.Figure()
            for name in r["values"]:
                fig.add_scatter(x=[p[0] for p in r["history"]],y=[p[1][name] for p in r["history"]],
                    mode="lines",name=name,line=dict(color=COLORS[name],width=2),
                    hovertemplate="%{y:.2f}%<extra>"+name+"</extra>")
            fig.update_layout(height=222, margin=dict(l=56,r=24,t=36,b=44), hovermode="x unified",
                legend=dict(orientation="h",y=1.04,yanchor="bottom"),uirevision=m.mission_id,
                xaxis=dict(title="Simulated minutes",gridcolor="#303740",tickfont=dict(color="#ccd7e5")),yaxis=dict(tickfont=dict(color="#ccd7e5"),ticksuffix="%",range=[0,105],gridcolor="#303740"),
                paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font_color="#ccd7e5")
            st.plotly_chart(fig,theme=None,key="trend_"+m.mission_id,config={"displaylogo":False,"displayModeBar":"hover"})
    readings()
    if compact:
        return
    st.html(f'<div style="font-size:13px;color:#c2cbd6">Saved fuel {run.base:g}% · 60 simulated minutes in 60 seconds. Hold pauses the clock. Drills and reset affect the model only.</div>')
    def button(col,label,disabled=False):
        if col.button(label,key="resources_"+m.mission_id+label,disabled=disabled,width="stretch"):
            fresh = run.manager.load_state("orbitops.json")
            current = fresh.get_mission(m.mission_id)
            if current.status!="Active" or current.vehicle_id!=m.vehicle_id:
                raise ValueError("Mission changed. Refresh the console.")
            ResourceRun(current,fresh.get_vehicle(current.vehicle_id)).action(label)
            record(m.mission_id,"Simulation · "+label,current)
            st.rerun()
    a,b,c = st.columns(3)
    button(a,"Run 60 min",run.mode!="Running" or bool(run.run["remaining"]))
    button(b,"Normal power" if run.run["eco"] else "Save power")
    button(c,"Reset model")
    with st.expander("Emergency drills"):
        st.write("Lower a simulated reserve to 15% to test the alert.")
        a,b = st.columns(2)
        button(a,"Battery fault",run.mode!="Running")
        if run.crew:
            button(b,"Oxygen leak",run.mode!="Running")
