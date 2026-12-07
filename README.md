# Rod-Pump Performance Predictor

PNGE5112 Production Engineering, Group 1.
A small web platform: you type the inputs, Python runs the models from the report, and the results and charts appear in your browser.

## What is in this folder

| File | What it does |
|---|---|
| `app.py` | The web page (Streamlit). Inputs, results, charts, downloads. |
| `rodpump_model.py` | The calculation engine: well model, fillage screening, rate from settings. |
| `requirements.txt` | The Python packages the platform needs. |
| `run_app_windows.bat` | Double-click on Windows to install and start. |
| `run_app_mac.command` | Double-click on Mac to install and start. |

## Start it (first time, about 5 minutes)

1. Install Python 3.10 or newer from python.org. On Windows, tick **"Add Python to PATH"** during setup.
2. Unzip this folder anywhere, for example on the Desktop.
3. Windows: double-click `run_app_windows.bat`. Mac: double-click `run_app_mac.command`.
   Or open a terminal in the folder and type:
   ```
   pip install -r requirements.txt
   streamlit run app.py
   ```
4. Your browser opens at `http://localhost:8501`. That page is the platform.
5. To stop it, close the terminal window (or press Ctrl + C in it).

After the first time, step 3 starts it in a few seconds.

## Use it

Pick a tool in the left menu.

**1. Well model (predict production)**
- The inputs start at well SWO. Change pumping speed, stroke, plunger, pump efficiency, reservoir pressure, productivity index, water cut or depths.
- Read the liquid and oil rate, pump fillage, whether the pump or the reservoir is the limit, flowing pressure, unit loads and energy per barrel.
- The green box gives the best speed: the highest rate with fillage of at least 85%.
- Tabs: rate and fillage against speed, inflow line with pump points, tornado sensitivity, and every result as a table you can download.

**2. Fillage screening**
- *One well*: enter speed and fillage. You get filled strokes per minute, wasted strokes, the speed for 85% fillage and an action.
- *NK field wells*: the seven NK wells from the report, ranked by wasted strokes.
- *Upload hourly CSV*: a file with columns `well_id, SPM, pump_fillage_pct` (one row per hour). You get a summary per well. Download the example CSV to see the format.

**3. Rate from pump settings**
- Enter plunger size, stroke and speed of any well. You get the theoretical displacement and two rate estimates from the 15 published wells. Add a measured rate to get the volumetric efficiency and a warning if it is below 70%.

## Put it online (free)

**Website version (easiest, no coding):**

1. Go to app.netlify.com/drop and sign up (free).
2. Drag the `website` folder (it holds `index.html`) onto the page.
3. Netlify gives a public link such as `https://rod-pump-predictor.netlify.app`. Rename it in Site configuration > Change site name.

**Python version (Streamlit Community Cloud):**

1. Create a GitHub account and a new public repository. Upload `app.py`, `rodpump_model.py` and `requirements.txt`.
2. Go to share.streamlit.io, sign in with GitHub, click **Create app**, choose the repository and `app.py`, then **Deploy**.
3. You get a link such as `https://your-app.streamlit.app` that opens on any phone or laptop.

## Check that it works

With the default inputs (well SWO) the platform must show about **176 bbl/d**, flowing BHP **332 psi**, fillage **100%**, reservoir limit **254 bbl/d** and best speed **15.8 SPM**. These are the values in the report.

You can also test the engine alone: `python rodpump_model.py`.

## Limits

- Steady-state model (no wave equation); best for shallow wells like SWO.
- One calibration factor (pump efficiency) lumps leakage, gas and wear.
- The rate-from-settings models have about 29% error on a well they have not seen; use them for screening, not design.
