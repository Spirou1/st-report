"""End-to-end test of the Streamlit example via Streamlit's AppTest.

This runs the example app headlessly and checks that the native download
button is produced (i.e. the PDF is rendered and handed to st.download_button).
"""

from __future__ import annotations

import pathlib

import pytest

pytest.importorskip("streamlit")

from streamlit.testing.v1 import AppTest  # noqa: E402

APP = pathlib.Path(__file__).resolve().parents[1] / "examples" / "streamlit_app.py"


def test_streamlit_app_runs_and_shows_download_button():
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    assert not at.exception, [e.value for e in at.exception]
    buttons = at.get("download_button")
    assert len(buttons) == 1


def test_streamlit_app_reruns_on_widget_change():
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    at.slider[0].set_value(500_000).run()
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.get("download_button")) == 1
