# AFLEX Optimization Simulator

Python 3.12 recommended. Run locally: `python -m pip install -r requirements.txt` then `python -m streamlit run app.py`.

Deploy: create a GitHub repo, upload the contents of this folder (including `.streamlit/config.toml` if desired), sign in at https://share.streamlit.io, create an app, select the repo, branch main, main file app.py, Python 3.12 in Advanced settings, and deploy. Make the app public only if casebook rules and data sharing permissions allow. Check the public link in incognito.

The app executes the existing model in a separate Python process for each run; it does not replay cached scenario results. Results are kept in session state. The solver has a 15-second time limit per subproblem, and the worker has a 110-second timeout. Check status and all iterations before asserting optimality. Default scenario uses the 1% minimum margin, as in the recommended AFLEX configuration. Clear that constraint when testing KPI-only stress scenarios. No credentials are needed. The model is the previously supplied AFLEX model; it has not been independently validated against operational data. This is a prototype; no deployment has been performed here.
