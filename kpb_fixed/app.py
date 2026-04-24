"""
KPB Supports Solutions – Recruitment Vendor Agreement PDF Generator
app.py  |  Flask backend
"""

import io
import os
from datetime import datetime
from flask import Flask, render_template, request, send_file, jsonify
import base64

app = Flask(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# PDF engine: pdfkit (wkhtmltopdf) → WeasyPrint fallback
# ─────────────────────────────────────────────────────────────────────────────

PDFKIT_OPTIONS = {
    "page-size":                "A4",
    "margin-top":               "14mm",
    "margin-right":             "18mm",
    "margin-bottom":            "14mm",
    "margin-left":              "18mm",
    "encoding":                 "UTF-8",
    "no-outline":               None,
    "enable-local-file-access": None,
    "print-media-type":         None,
    "dpi":                      "300",
    "javascript-delay":         "100",
    "quiet":                    None,
}


def html_to_pdf(html: str) -> bytes:
    """Convert HTML string → PDF bytes.  Tries pdfkit first, then WeasyPrint."""
    # ── Try pdfkit / wkhtmltopdf ──────────────────────────────────────
    e1 = None
    try:
        import pdfkit
        # If wkhtmltopdf is not on PATH, set the path explicitly here:
        # config = pdfkit.configuration(wkhtmltopdf=r"C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe")
        # return pdfkit.from_string(html, False, options=PDFKIT_OPTIONS, configuration=config)
        return pdfkit.from_string(html, False, options=PDFKIT_OPTIONS)
    except Exception as exc:
        e1 = exc
        print(f"[pdfkit] {exc} -> trying WeasyPrint ...")

    # ── Fallback: WeasyPrint ──────────────────────────────────────────
    e2 = None
    try:
        from weasyprint import HTML
        return HTML(string=html, base_url=os.getcwd()).write_pdf()
    except Exception as exc:
        e2 = exc
        print(f"[weasyprint] {exc} -> trying xhtml2pdf ...")

    # ── Fallback: xhtml2pdf ───────────────────────────────────────────
    e3 = None
    try:
        from xhtml2pdf import pisa
        result = io.BytesIO()
        pisa_status = pisa.CreatePDF(html, dest=result)
        if pisa_status.err:
            raise RuntimeError(f"xhtml2pdf failed with {pisa_status.err} errors.")
        return result.getvalue()
    except Exception as exc:
        e3 = exc

    raise RuntimeError(
        "PDF generation failed with all available backends.\n"
        f"  pdfkit: {e1}\n"
        f"  WeasyPrint: {e2}\n"
        f"  xhtml2pdf: {e3}\n\n"
        "Install wkhtmltopdf OR the Gtk dependencies for WeasyPrint, or use xhtml2pdf as a fallback."
    )


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _form_data(form: dict) -> dict:
    """Extract and strip all six dynamic fields from the submitted form."""
    return {
        "vendor_name":            form.get("vendor_name", "").strip(),
        "vendor_address":         form.get("vendor_address", "").strip(),
        "agreement_date":         form.get("agreement_date", "").strip(),
        "vendor_sign_name":       form.get("vendor_sign_name", "").strip(),
        "vendor_designation":     form.get("vendor_designation", "").strip(),
        "vendor_signature_date":  form.get("vendor_signature_date", "").strip(),
    }


def _director_signature_src() -> str | None:
    """Return a base64 data URI for the director signature image, if available."""
    image_path = os.path.join(app.root_path, 'static', 'kpb-director-signature.png')
    if not os.path.exists(image_path):
        return None
    with open(image_path, 'rb') as file:
        data = base64.b64encode(file.read()).decode('ascii')
    return f"data:image/png;base64,{data}"


# ─────────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    today = datetime.today().strftime("%Y-%m-%d")   # ISO format for HTML date inputs
    return render_template("form.html", today=today)


@app.route("/preview", methods=["POST"])
def preview():
    """Render the agreement HTML in-browser for quick review."""
    data = _form_data(request.form)
    data["director_signature_src"] = _director_signature_src()
    return render_template("agreement.html", **data)


@app.route("/generate-pdf", methods=["POST"])
def generate_pdf():
    data = _form_data(request.form)
    data["director_signature_src"] = _director_signature_src()
    html = render_template("agreement.html", **data)

    try:
        pdf_bytes = html_to_pdf(html)
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 500

    safe_name = data["vendor_name"].replace(" ", "_")[:40]
    filename  = f"KPB_Vendor_Agreement_{safe_name}.pdf"

    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
