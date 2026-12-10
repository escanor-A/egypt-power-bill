"""HTML report: the bill, the cliff, the what-if table, the solar case."""

from __future__ import annotations

import html
import os
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Sequence

from .bill import Audit, Bill, bill, cliff, marginal_cost
from .solar import SolarCase
from .tariff import Category

L = {
    "en": {
        "title": "Electricity bill check",
        "generated": "generated",
        "total": "Bill total",
        "energy": "Energy charge",
        "fee": "Customer service fee",
        "penalty": "Late-hours penalty (20%)",
        "vat": "VAT",
        "other": "Other charges on your bill",
        "effective": "Effective price",
        "segment": "Tariff segment",
        "kwh": "Consumption",
        "blocks_title": "How the energy charge is built",
        "blocks_hint": "Every block of units has its own price. The segment decides which block table applies to the whole month.",
        "block": "Block",
        "units": "Units",
        "rate": "Rate (piastres)",
        "cost": "Cost (EGP)",
        "cliff_title": "The next cliff",
        "cliff_hint": "Crossing a segment boundary reprices every unit you used, not just the extra ones.",
        "cliff_body": "At %s kWh your bill is %s EGP. One more unit takes it to %s EGP - %s EGP for a single kWh. You are %s kWh away from it.",
        "cliff_none": "No segment boundary above this consumption.",
        "whatif_title": "What if consumption changes",
        "whatif_hint": "The same bill recomputed at different monthly consumption, at today's tariff.",
        "whatif_col": "Monthly kWh",
        "whatif_total": "Bill (EGP)",
        "whatif_delta": "Difference",
        "marginal": "The next kWh costs",
        "solar_title": "Rooftop solar on this tariff",
        "solar_hint": "Saving is the difference between two bills, not units times a rate: dropping consumption can also drop you into a cheaper segment.",
        "solar_size": "System size",
        "solar_gen": "Monthly generation",
        "solar_offset": "Units offset",
        "solar_before": "Bill now",
        "solar_after": "Bill after solar",
        "solar_saving": "Monthly saving",
        "solar_annual": "Annual saving",
        "solar_capex": "Installed cost",
        "solar_payback": "Simple payback",
        "solar_years": "years",
        "audit_title": "Your bill against the tariff",
        "audit_hint": "The tariff page does not list every line on a real bill, so a small gap is normal. A large gap, or a negative one, is worth a phone call.",
        "audit_actual": "Bill you received",
        "audit_computed": "Tariff calculation",
        "audit_diff": "Difference",
        "audit_verdict": {
            "matches": "within tolerance",
            "charged_more_than_tariff": "charged more than the tariff",
            "charged_less_than_tariff": "charged less than the tariff",
        },
        "assumptions": "Assumptions and sources",
        "amounts": "All amounts in Egyptian pounds (EGP).",
        "unit_rate": "piastres / kWh",
    },
    "ar": {
        "title": "مراجعة فاتورة الكهرباء",
        "generated": "اتعمل في",
        "total": "إجمالي الفاتورة",
        "energy": "قيمة الاستهلاك",
        "fee": "مقابل خدمة العملاء",
        "penalty": "غرامة العمل بعد المواعيد (٢٠٪)",
        "vat": "ضريبة القيمة المضافة",
        "other": "رسوم تانية على فاتورتك",
        "effective": "سعر الكيلو الفعلي",
        "segment": "شريحة التعريفة",
        "kwh": "الاستهلاك",
        "blocks_title": "قيمة الاستهلاك اتحسبت إزاي",
        "blocks_hint": "كل مجموعة كيلووات ليها سعر. الشريحة هي اللي بتحدد جدول الأسعار اللي بيتطبق على الشهر كله.",
        "block": "الشريحة",
        "units": "ك.و.س",
        "rate": "السعر (قرش)",
        "cost": "التكلفة (جنيه)",
        "cliff_title": "أقرب نقطة قفزة",
        "cliff_hint": "لما تعدي حد الشريحة، كل الكيلووات اللي استهلكتها بتتحسب بالسعر الجديد، مش الزيادة بس.",
        "cliff_body": "عند %s ك.و.س فاتورتك %s جنيه. كيلو واحد زيادة يخليها %s جنيه - يعني %s جنيه لكيلو واحد بس. باقي لك %s ك.و.س على الحد.",
        "cliff_none": "مفيش حد شريحة فوق الاستهلاك ده.",
        "whatif_title": "لو الاستهلاك اتغير",
        "whatif_hint": "نفس الفاتورة محسوبة على استهلاك شهري مختلف، بتعريفة النهارده.",
        "whatif_col": "ك.و.س في الشهر",
        "whatif_total": "الفاتورة (جنيه)",
        "whatif_delta": "الفرق",
        "marginal": "الكيلو الجاي تكلفته",
        "solar_title": "لو حطيت سولار على السطح",
        "solar_hint": "التوفير هو الفرق بين فاتورتين، مش كيلووات × سعر: تقليل الاستهلاك ممكن ينزلك شريحة أرخص.",
        "solar_size": "حجم النظام",
        "solar_gen": "الإنتاج الشهري",
        "solar_offset": "الكيلووات المتغطية",
        "solar_before": "الفاتورة دلوقتي",
        "solar_after": "الفاتورة بعد السولار",
        "solar_saving": "التوفير الشهري",
        "solar_annual": "التوفير السنوي",
        "solar_capex": "تكلفة التركيب",
        "solar_payback": "فترة الاسترداد",
        "solar_years": "سنة",
        "audit_title": "فاتورتك مقابل التعريفة",
        "audit_hint": "صفحة التعريفة مش بتذكر كل بند في الفاتورة الحقيقية، ففرق صغير طبيعي. فرق كبير أو بالسالب يستاهل مكالمة.",
        "audit_actual": "الفاتورة اللي وصلتك",
        "audit_computed": "حساب التعريفة",
        "audit_diff": "الفرق",
        "audit_verdict": {
            "matches": "في حدود الطبيعي",
            "charged_more_than_tariff": "متاخد أكتر من التعريفة",
            "charged_less_than_tariff": "متاخد أقل من التعريفة",
        },
        "assumptions": "الافتراضات والمصادر",
        "amounts": "كل المبالغ بالجنيه المصري.",
        "unit_rate": "قرش/ك.و.س",
    },
}

CSS = """
:root{--ink:#16202b;--muted:#5c6b7a;--line:#e3e8ee;--bad:#b42318;--warn:#b54708;--good:#067647;--bg:#f6f8fa}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Noto Sans Arabic",Arial,sans-serif}
.wrap{max-width:1050px;margin:0 auto;padding:32px 20px 64px}
header h1{font-size:26px;margin:0 0 4px}
header p{margin:0;color:var(--muted)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin:24px 0}
.card{background:#fff;border:1px solid var(--line);border-radius:12px;padding:16px}
.card .k{font-size:12px;letter-spacing:.03em;text-transform:uppercase;color:var(--muted)}
.card .v{font-size:23px;font-weight:650;margin-top:6px}
.card .s{font-size:13px;color:var(--muted);margin-top:2px}
section{background:#fff;border:1px solid var(--line);border-radius:12px;padding:20px;margin:18px 0}
h2{font-size:17px;margin:0 0 4px}
.hint{color:var(--muted);font-size:13px;margin:0 0 14px}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{padding:8px 10px;text-align:end;border-bottom:1px solid var(--line);unicode-bidi:plaintext}
th:first-child,td:first-child{text-align:start}
th{font-size:12px;text-transform:uppercase;letter-spacing:.03em;color:var(--muted);background:#fbfcfd}
tr:last-child td{border-bottom:none}
.alert{border:1px solid #f5d0a9;background:#fdf6ec;border-radius:10px;padding:14px;color:#7a4a08;font-size:14px}
.neg{color:var(--bad);font-weight:600}
footer{color:var(--muted);font-size:12.5px;margin-top:24px}
footer ul{padding-inline-start:18px}
"""


def money(value: float) -> str:
    return "{:,.0f}".format(value) if abs(value) >= 100 else "{:,.2f}".format(value)


@dataclass
class ReportContext:
    title_name: str
    category: Category
    bill: Bill
    whatif: Sequence[tuple]  # (kwh, total_egp, delta)
    cliff: Optional[Dict[str, float]] = None
    solar: Optional[SolarCase] = None
    audit: Optional[Audit] = None
    lang: str = "en"
    notes: List[str] = field(default_factory=list)
    generated_at: str = ""


def render_html(ctx: ReportContext) -> str:
    t = L[ctx.lang]
    direction = "rtl" if ctx.lang == "ar" else "ltr"
    b = ctx.bill
    parts: List[str] = []
    add = parts.append
    add('<!doctype html><html lang="%s" dir="%s"><head><meta charset="utf-8">' % (ctx.lang, direction))
    add('<meta name="viewport" content="width=device-width,initial-scale=1">')
    add("<title>%s - %s</title>" % (html.escape(t["title"]), html.escape(ctx.title_name)))
    add("<style>%s</style></head><body><div class=\"wrap\">" % CSS)
    meta = [html.escape(ctx.title_name), html.escape(b.label_ar if ctx.lang == "ar" else b.label_en)]
    if ctx.generated_at:
        meta.append("%s %s" % (html.escape(t["generated"]), html.escape(ctx.generated_at)))
    add("<header><h1>%s</h1><p>%s</p></header>" % (html.escape(t["title"]), " &middot; ".join(meta)))

    add('<div class="cards">')
    add('<div class="card"><div class="k">%s</div><div class="v">%s EGP</div><div class="s">%s %s kWh &middot; %s %s</div></div>' % (
        html.escape(t["total"]), money(b.total_egp), html.escape(t["kwh"]), money(b.kwh),
        html.escape(t["segment"]), '<span dir="ltr">%s</span>' % html.escape(b.segment)))
    add('<div class="card"><div class="k">%s</div><div class="v">%s EGP</div><div class="s">%s</div></div>' % (
        html.escape(t["energy"]), money(b.energy_egp), html.escape(t["fee"]) + " " + money(b.service_fee_egp) + " EGP"))
    add('<div class="card"><div class="k">%s</div><div class="v">%.1f</div><div class="s">%s</div></div>' % (
        html.escape(t["effective"]), b.effective_piastres, html.escape(t["unit_rate"])))
    add("</div>")

    add("<section><h2>%s</h2><p class=\"hint\">%s</p>" % (html.escape(t["blocks_title"]), html.escape(t["blocks_hint"])))
    add("<table><thead><tr><th>%s</th><th>%s</th><th>%s</th><th>%s</th></tr></thead><tbody>" % (
        html.escape(t["block"]), html.escape(t["units"]), html.escape(t["rate"]), html.escape(t["cost"])))
    for index, block in enumerate(b.blocks, start=1):
        add("<tr><td>%d</td><td>%s</td><td>%.1f</td><td>%s</td></tr>" % (index, money(block.kwh), block.rate_piastres, money(block.egp)))
    if b.late_penalty_egp:
        add("<tr><td>%s</td><td></td><td></td><td>%s</td></tr>" % (html.escape(t["penalty"]), money(b.late_penalty_egp)))
    if b.service_fee_egp:
        add("<tr><td>%s</td><td></td><td></td><td>%s</td></tr>" % (html.escape(t["fee"]), money(b.service_fee_egp)))
    if b.vat_egp:
        add("<tr><td>%s</td><td></td><td></td><td>%s</td></tr>" % (html.escape(t["vat"]), money(b.vat_egp)))
    if b.other_egp:
        add("<tr><td>%s</td><td></td><td></td><td>%s</td></tr>" % (html.escape(t["other"]), money(b.other_egp)))
    add("</tbody></table></section>")

    add("<section><h2>%s</h2><p class=\"hint\">%s</p>" % (html.escape(t["cliff_title"]), html.escape(t["cliff_hint"])))
    if ctx.cliff:
        c = ctx.cliff
        add('<div class="alert">%s</div>' % html.escape(t["cliff_body"] % (
            money(c["at_kwh"]), money(c["before_egp"]), money(c["after_egp"]), money(c["jump_egp"]), money(c["kwh_to_boundary"]))))
    else:
        add('<p class="hint">%s</p>' % html.escape(t["cliff_none"]))
    add("</section>")

    add("<section><h2>%s</h2><p class=\"hint\">%s</p>" % (html.escape(t["whatif_title"]), html.escape(t["whatif_hint"])))
    add("<table><thead><tr><th>%s</th><th>%s</th><th>%s</th></tr></thead><tbody>" % (
        html.escape(t["whatif_col"]), html.escape(t["whatif_total"]), html.escape(t["whatif_delta"])))
    for kwh, total, delta in ctx.whatif:
        add("<tr><td>%s</td><td>%s</td><td class=\"%s\">%s</td></tr>" % (
            money(kwh), money(total), "neg" if delta > 0 else "", ("+" if delta > 0 else "") + money(delta)))
    add("</tbody></table></section>")

    if ctx.solar:
        s = ctx.solar
        add("<section><h2>%s</h2><p class=\"hint\">%s</p>" % (html.escape(t["solar_title"]), html.escape(t["solar_hint"])))
        add("<table><tbody>")
        rows = [
            (t["solar_size"], "%.1f kWp" % s.kwp),
            (t["solar_gen"], "%s kWh" % money(s.monthly_generation_kwh)),
            (t["solar_offset"], "%s kWh" % money(s.offset_kwh)),
            (t["solar_before"], "%s EGP" % money(s.bill_before.total_egp)),
            (t["solar_after"], "%s EGP" % money(s.bill_after.total_egp)),
            (t["solar_saving"], "%s EGP" % money(s.monthly_saving_egp)),
            (t["solar_annual"], "%s EGP" % money(s.annual_saving_egp)),
            (t["solar_capex"], "%s EGP" % money(s.capex_egp)),
            (t["solar_payback"], "%s %s" % ("%.1f" % s.payback_years if s.payback_years else "-", t["solar_years"])),
        ]
        for label, value in rows:
            add("<tr><td>%s</td><td>%s</td></tr>" % (html.escape(label), html.escape(value)))
        add("</tbody></table></section>")

    if ctx.audit:
        a = ctx.audit
        add("<section><h2>%s</h2><p class=\"hint\">%s</p>" % (html.escape(t["audit_title"]), html.escape(t["audit_hint"])))
        add("<table><tbody>")
        for label, value in [
            (t["audit_actual"], "%s EGP" % money(a.actual_total_egp)),
            (t["audit_computed"], "%s EGP" % money(a.computed_total_egp)),
            (t["audit_diff"], "%s EGP (%.1f%%)" % (money(a.difference_egp), a.difference_pct)),
            ("", t["audit_verdict"][a.verdict]),
        ]:
            add("<tr><td>%s</td><td>%s</td></tr>" % (html.escape(label), html.escape(value)))
        add("</tbody></table></section>")

    add("<footer><strong>%s</strong><ul>" % html.escape(t["assumptions"]))
    for note in ctx.notes:
        add("<li>%s</li>" % html.escape(note))
    add("</ul><p>%s</p></footer></div></body></html>" % html.escape(t["amounts"]))
    return "".join(parts)


def write_report(out_dir: str, ctx: ReportContext, filename: str = "report.html") -> str:
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, filename)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(render_html(ctx))
    return path
