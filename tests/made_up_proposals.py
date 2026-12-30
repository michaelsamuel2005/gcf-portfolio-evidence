"""Made-up funding proposals for the Part C tests, and a stand-in for the model endpoint.

The documents are written as small PDF files from the published values of the made-up test projects, in the layout
of the real proposal form (a cover line, ticked boxes, labelled figures). Nothing here is a GCF document.
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

from gcf_portfolio import fields  # noqa: E402

REFS = {"FP901": "development", "FP902": "development", "SAP903": "held back", "FP908": "held back"}
COUNTRIES = {"KEN": "Kenya", "FJI": "Fiji", "GHA": "Ghana", "MWI": "Malawi", "NPL": "Nepal", "PER": "Peru"}
BOX = {True: "\u2612", False: "\u2610"}


def pages_for(ref: str, published: dict) -> list:
    """Three pages of text for one made-up proposal, stating its published values."""
    countries = ", ".join(COUNTRIES[code] for code in sorted(published["countries"]))
    name, short = published["entity"]
    money = published["gcf_funding"]["by_currency"]
    code = "USD" if "USD" in money else sorted(money)[0]
    areas = published["result_areas"] or frozenset()
    summary = [f"A.2. Public or private sector {published['sector']}",
               f"A.9. Project size {published['size']}",
               f"A.14. ESS category {published['risk_category']}",
               f"A.8. Total GCF funding requested {code} {money[code]:,.0f}"]
    summary += [f"{BOX[area in areas]} {area}" for area in fields.AREAS]
    if published["direct_beneficiaries"]:
        summary.append(f"A.6. Expected adaptation outcome: beneficiaries Direct: {published['direct_beneficiaries']:,.0f}")
    figures = ["E.1. Impact potential", "This page was made up for a test and states one more figure."]
    if published["lifetime_co2_t"]:
        figures.append(f"Expected tonnes of carbon dioxide equivalent Lifetime {published['lifetime_co2_t']:,.0f} tCO2eq")
    return [[f"{ref}: {published['title']}", f"{countries} | {name} ({short}) | Decision B.99/01"], summary, figures]


def write_pdf(path, pages: list) -> None:
    with plt.rc_context({"pdf.fonttype": 42}):
        with PdfPages(path, metadata={"CreationDate": None, "ModDate": None}) as pdf:
            for lines in pages:
                fig = plt.figure(figsize=(8.27, 11.69))
                for row, line in enumerate(lines):
                    fig.text(0.08, 0.93 - 0.035 * row, line, fontsize=10)
                pdf.savefig(fig)
                plt.close(fig)


def perfect_answer(ref: str, published: dict, pages: list) -> dict:
    """What a model that reads the made-up proposal correctly would answer, with a quote for every value."""
    money = published["gcf_funding"]["by_currency"]
    code = "USD" if "USD" in money else sorted(money)[0]
    name, short = published["entity"]
    values = {"title": published["title"], "entity": f"{name} ({short})",
              "countries": [COUNTRIES[c] for c in sorted(published["countries"])], "sector": published["sector"],
              "theme": published["theme"], "size": published["size"], "risk_category": published["risk_category"],
              "result_areas": sorted(published["result_areas"] or []),
              "gcf_funding": {"amount": money[code], "currency": code},
              "direct_beneficiaries": published["direct_beneficiaries"],
              "lifetime_co2_t": published["lifetime_co2_t"]}
    where = {"title": (1, pages[0][0]), "entity": (1, pages[0][1]), "countries": (1, pages[0][1]),
             "sector": (2, pages[1][0]), "theme": (2, pages[1][4]), "size": (2, pages[1][1]),
             "risk_category": (2, pages[1][2]), "result_areas": (2, pages[1][4]), "gcf_funding": (2, pages[1][3]),
             "direct_beneficiaries": (2, pages[1][-1]), "lifetime_co2_t": (3, pages[2][-1])}
    return {"fields": {name: ({"value": value, "page": where[name][0], "quote": where[name][1]}
                              if value not in (None, [], "") else {"value": None, "page": None, "quote": None})
                       for name, value in values.items()}}


class StandInModel:
    """A local web server that answers like a chat-completions endpoint, from prepared answers."""

    def __init__(self, answers: dict, busy_first: int = 0):
        self.answers, self.busy, self.requests, self.bodies = answers, busy_first, 0, []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):          # keep the test output quiet
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.requests += 1
                outer.bodies.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
                if outer.busy > 0:
                    outer.busy -= 1
                    return self._send(429, {"error": {"message": "busy"}}, {"Retry-After": "0"})
                if self.headers.get("Authorization") != "Bearer test-key":
                    return self._send(401, {"error": {"message": "bad key"}})
                asked = body["messages"][-1]["content"]
                if "Return {\"ok\": true}" in asked:
                    text = "{\"ok\": true}"
                else:
                    ref = asked.split("[page 1]\n", 1)[1].split(":", 1)[0].strip()
                    text = json.dumps(outer.answers[ref])
                self._send(200, {"model": "stand-in-1", "choices": [{"message": {"content": text}}],
                                 "usage": {"prompt_tokens": 100, "completion_tokens": 50}})

            def _send(self, status, payload, headers=None):
                data = json.dumps(payload).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                for key, value in (headers or {}).items():
                    self.send_header(key, value)
                self.end_headers()
                self.wfile.write(data)

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.address = f"http://127.0.0.1:{self.server.server_port}/v1"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()
