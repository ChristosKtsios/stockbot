"""
Διάγραμμα με αποθηκευόμενα σχέδια.
Τα σχέδια του χρήστη (γραμμές, ορθογώνια, κύκλοι, ελεύθερο σχέδιο, σημειώσεις) έχουν name="u":
κάθε προσθήκη/μετακίνηση/διαγραφή στέλνεται στον server και σώζεται (βλ. db.save_drawings).
"""
import json
import shutil
from pathlib import Path

import plotly
import streamlit.components.v1 as components

_DIR = Path(__file__).parent / "frontend"
_JS = _DIR / "plotly.min.js"
if not _JS.exists():                                   # το plotly.js έρχεται από το πακέτο plotly (δεν μπαίνει στο repo)
    try:
        shutil.copy(Path(plotly.__file__).parent / "package_data" / "plotly.min.js", _JS)
    except OSError:
        pass
_component = components.declare_component("drawchart", path=str(_DIR))

USER = "u"
STYLE = dict(line=dict(color="#ff7f0e", width=2))


def apply(fig, drawings: dict):
    """Προσθέτει τα αποθηκευμένα σχέδια στο διάγραμμα (επεξεργάσιμα)."""
    for s in (drawings or {}).get("shapes", []):
        s = dict(s, name=USER, editable=True)
        fig.add_shape(s)
    for a in (drawings or {}).get("notes", []):
        fig.add_annotation(dict(a, name=USER))
    return fig


def chart(fig, key: str, config: dict | None = None, uirevision: str | None = None, title: str = ""):
    """Εμφανίζει το διάγραμμα. Επιστρέφει {'shapes': [...], 'notes': [...], 'seq': n} όταν αλλάξουν τα σχέδια."""
    fig.update_layout(newshape=dict(name=USER, line=dict(color="#ff7f0e", width=2), fillcolor="rgba(255,127,14,0.12)"),
                      uirevision=uirevision or key)
    return _component(fig=fig.to_json(), config=config or {}, title=title, key=key, default=None)


def same(a: dict | None, b: dict | None) -> bool:
    norm = lambda d: json.dumps({"shapes": (d or {}).get("shapes", []), "notes": (d or {}).get("notes", [])},
                                sort_keys=True, default=str)
    return norm(a) == norm(b)
