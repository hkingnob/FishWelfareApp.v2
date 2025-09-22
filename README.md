# Fish Welfare Corrective Actions MVP (pH only)

MVP web app for fish farmers that takes **pH** as input and returns *strict* corrective actions sourced from your **Water Quality Corrective Actions v1.2** doc. 
This build is structured so you can later add more WQ parameters without changing the core logic.

- Tech: Python, FastAPI, NiceGUI, YAML rules file
- Scope: Grow-out Indian Major Carps (IMCs), pH-only, English, online-only, stateless
- Source footer and MVP disclaimer included on the UI

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```
Then open http://127.0.0.1:8080

> If 8080 is busy, NiceGUI will choose another free port and print it in the console.

## Files
- `data/ca_rules.yaml`: **The only place** you need to edit to reflect the CA doc. Fill in the exact text for each pH band.
- `core/rules.py`: Loads YAML and maps inputs → actions deterministically.
- `app/schemas.py`: Pydantic request/response models.
- `main.py`: Single entrypoint creating FastAPI + NiceGUI in one process.
- `tests/test_rules.py`: Basic tests; will auto-skip until you paste real actions.

## Updating the actions
Open `data/ca_rules.yaml` and replace each `FILL FROM DOC:` block with the exact text from your CA v1.2 for grow-out IMCs (pH). 
You may lightly adjust *formatting* (bullets/headings) but not substance.

## Statelessness
No data is stored. Every request is processed in-memory only.

## Notes
- Values outside realistic bounds (`<0` or `>14`) are blocked.
- Severity labeling is deferred (we’ll add it later as requested).
