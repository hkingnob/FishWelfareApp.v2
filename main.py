from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from nicegui import ui, app as ng_app
from fastapi.staticfiles import StaticFiles
from core.rules import CARules

from app.schemas import AdviceRequest, AdviceResponse
try:
    print("[FishWelfareApp] AdviceRequest fields:", list(AdviceRequest.model_fields.keys()))
except Exception as _e:
    print("[FishWelfareApp] Could not introspect AdviceRequest:", _e)

VERSION = "mvp-2025-09-22-6"
print(f"[FishWelfareApp] Starting main.py VERSION={VERSION}")

# ---------- Load rules ----------
RULES_PATH = os.environ.get("CA_RULES_PATH", str(Path(__file__).parent / "data" / "ca_rules.yaml"))
rules = CARules.from_file(RULES_PATH)

# ---------- FastAPI app ----------
app = FastAPI(title="Fish Welfare Corrective Actions (MVP: pH, DO & Ammonia)")

@app.post("/api/wq/advice", response_model=AdviceResponse)
def get_advice(payload: AdviceRequest):
    try:
        result = rules.advise(
            ph=payload.ph,
            do=payload.do,
            time_of_day=payload.time_of_day,
            ammonia=getattr(payload, 'ammonia', None),
        )
        return AdviceResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ---------- NiceGUI UI ----------

# Prevent stale cached HTML from re-requesting removed assets (like old logo paths)
ui.add_head_html('<meta http-equiv="Cache-Control" content="no-store, no-cache, must-revalidate, max-age=0">')
ui.add_head_html('<meta http-equiv="Pragma" content="no-cache">')
ui.add_head_html('<meta http-equiv="Expires" content="0">')

# FWI brand-ish palette (adjust later if you share exact hex codes)
ui.colors(
    primary="#0A8F7A",   # teal
    secondary="#1E3A8A", # deep blue
    accent="#F59E0B",    # amber
    info="#31CCEC",
    warning="#F2C037",
    positive="#21BA45",
    negative="#C10015",
)

@ui.page("/")
def index_page():
    with ui.row().classes('items-center justify-between w-full py-3 px-4 bg-primary text-white'):
        with ui.row().classes('items-center gap-3'):
            # ui.image('/static/logo.png').classes('h-10 w-auto')
            # ui.image('/static/logo.png').classes('w-28 h-auto rounded-md')
            ui.label('Fish Welfare Initiative').classes('text-lg font-semibold')
        ui.label('Water Quality Corrective Actions (MVP)').classes('text-sm opacity-80')

    ui.space()
    ui.markdown("## Fish Welfare Actions — pH, DO & Ammonia\n_Grow-out IMCs_").classes('w-full max-w-xl mx-auto px-2')

    with ui.card().classes('w-full max-w-xl mx-auto'):
        ph_in = ui.number(label='Enter pH', value=None, format='%.2f', step=0.1).classes('w-full')
        do_in = ui.number(label='Enter DO (mg/L)', value=None, step=0.1).classes('w-full')
        ammonia_in = ui.number(label='Enter Ammonia (mg/L)', value=None, step=0.01).classes('w-full')
        time_select = ui.select(['Morning', 'Evening'], label='Time of day (optional)').classes('w-full')
        result_area = ui.markdown("")
        footer = ui.markdown("").classes('text-xs opacity-70')

        async def on_click():
            # Call the backend route
            try:
                ph_val = ph_in.value
                do_val = do_in.value
                nh3_val = ammonia_in.value
                tod_val = (time_select.value or None)
                if isinstance(tod_val, str):
                    tod_val = tod_val.strip().lower()

                # If all inputs are empty, short-circuit with a friendly message
                if ph_val is None and do_val is None and nh3_val is None:
                    result_area.set_content("**Please enter at least one input: pH, DO, or Ammonia.**")
                    footer.set_content("")
                    return

                from httpx import AsyncClient
                from httpx import ASGITransport
                async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
                    r = await client.post("/api/wq/advice", json={"ph": ph_val, "do": do_val, "time_of_day": tod_val, "ammonia": nh3_val})
                    if r.status_code != 200:
                        # Try to extract server error message
                        try:
                            detail = r.json().get('detail', 'Unknown error')
                        except Exception:
                            detail = r.text or 'Unknown error'
                        raise RuntimeError(detail)
                    data = r.json()
            except Exception as ex:
                result_area.set_content(f"**Error:** {ex}")
                footer.set_content("")
                return

            # Render action and source (supports combined pH & DO)
            band = data.get('band', '')
            action_text = (data.get('action') or '').strip()

            # Convert any '•' bullets to Markdown list with newline for proper rendering
            import re
            action_text_md = re.sub(r'•\s*', r'\n- ', action_text)

            # Show input values if present
            inputs = data.get('input_values', {}) or {}
            inputs_lines = []
            if 'ph' in inputs and inputs['ph'] is not None:
                inputs_lines.append(f"**pH:** {inputs['ph']}")
            if 'do' in inputs and inputs['do'] is not None:
                inputs_lines.append(f"**DO:** {inputs['do']} mg/L")
            if 'ammonia' in inputs and inputs['ammonia'] is not None:
                inputs_lines.append(f"**Ammonia:** {inputs['ammonia']} mg/L")
            if 'time_of_day' in inputs and inputs['time_of_day']:
                inputs_lines.append(f"**Time:** {inputs['time_of_day'].capitalize()}")
            inputs_md = '  \n'.join(inputs_lines)

            details_block = (f"{inputs_md}\n\n" if inputs_md else "")

            result_area.set_content(
                f"### Recommended Action\n"
                f"**Band:** {band}  \n"
                f"{details_block}"
                f"{action_text_md}"
            )
            src = data.get('source', {})
            source_url = "https://docs.google.com/document/d/15x7BpoIXi2xt01zfkmeF4sYJaaaIX5JX-4NNRQJwFHE/edit?tab=t.0"
            source_title = src.get('title','')
            source_version = src.get('version','')
            footer.set_content(
                f"**Source:** [{source_title}]({source_url}) (version {source_version})  \n"
                f"_Scope: {src.get('species_scope','')}; {src.get('parameter_scope','')}_  \n"
                f"**Disclaimer:** MVP for testing purposes only."
            )

        ui.button('Get Action', on_click=on_click).props('unelevated color=primary').classes('mt-2 self-start')

    with ui.column().classes('items-center w-full'):
        ui.html(
            "<br/><small>Note: Values outside realistic range are blocked (pH 0–14; DO 0–20 mg/L; Ammonia 0–5 mg/L).</small>"
        )


# Health check route
@app.get("/healthz")
def healthz():
    return {"status": "ok"}

@app.get("/__version")
def version():
    return {"version": VERSION}

@app.get("/__schema/advice_request")
def _advice_request_schema():
    try:
        return AdviceRequest.model_json_schema()
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

# Run NiceGUI with FastAPI app
ui.run_with(app)

if __name__ == "__main__":
    # NiceGUI will start uvicorn for us
    ui.run(reload=False, port=8080)
