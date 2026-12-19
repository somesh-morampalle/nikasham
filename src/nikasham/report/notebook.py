"""Show the dashboard in Databricks, Microsoft Fabric, Snowflake notebooks or Jupyter."""
from __future__ import annotations

import html as _html


def _ipython_ns():
    try:
        from IPython import get_ipython
        ip = get_ipython(); return ip.user_ns if ip else {}
    except Exception:
        return {}


def environment() -> str:
    ns = _ipython_ns()
    if "displayHTML" in ns:
        import os
        return "databricks" if "DATABRICKS_RUNTIME_VERSION" in os.environ else "fabric"
    try:
        import snowflake.snowpark.context as c  # noqa: F401
        import streamlit  # noqa: F401
        return "snowflake"
    except Exception:
        pass
    return "jupyter" if ns else "plain"


def show(report, height: int = 900):
    page = report.to_html()
    env = environment()
    if env in ("databricks", "fabric"):
        return _ipython_ns()["displayHTML"](page)          # runs the dashboard inside the notebook output
    if env == "snowflake":
        import streamlit.components.v1 as components       # Snowflake notebooks run on Streamlit
        return components.html(page, height=height, scrolling=True)
    if env == "jupyter":
        from IPython.display import HTML, display
        frame = f'<iframe srcdoc="{_html.escape(page, quote=True)}" width="100%" height="{height}" style="border:1px solid #ddd;border-radius:8px"></iframe>'
        return display(HTML(frame))
    print(report); print("(no notebook found: use report.export('folder') and open the HTML file)")
