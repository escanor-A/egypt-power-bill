"""Command line: python -m powerbill <command>."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from typing import List, Optional, Sequence

from .bill import audit, bill, cliff, marginal_cost
from .report import ReportContext, money, write_report
from .solar import DEFAULT_COST_PER_KWP_EGP, DEFAULT_YIELD_KWH_PER_KWP_YEAR, solar_case
from .tariff import TARIFF_2026_04, Tariff, load_tariff


def _tariff(path: Optional[str]) -> Tariff:
    return load_tariff(path) if path else TARIFF_2026_04


def notes_for(tariff: Tariff, lang: str = "en") -> List[str]:
    if lang == "ar":
        return [
            "التعريفة: %s الصادرة عن جهاز تنظيم مرفق الكهرباء وحماية المستهلك (%s)." % (tariff.version, tariff.source),
            "الأسعار هي القرش لكل كيلووات ساعة كما هي منشورة. الشريحة بتعيد تسعير الشهر كله، وعشان كده كيلو واحد زيادة ممكن يكلف أكتر من سعره بكتير.",
            "مقابل خدمة العملاء هو الرقم الشهري اللي نفس الصفحة بتذكره لكل شريحة استهلاك.",
            "ضريبة القيمة المضافة والدمغات وباقي بنود الفاتورة مش موجودة على صفحة التعريفة. محسوبة صفر افتراضيًا: استخدم --vat أو --other لو عارفهم، أو --actual عشان تشوف الفرق مع فاتورة حقيقية.",
            "غرامة العمل بعد المواعيد ٢٠٪ بتنطبق على المحلات والمطاعم والكافيهات اللي بتشتغل بعد مواعيد الغلق الرسمية في التوقيت الصيفي (قرار مجلس الوزراء، يوليو ٢٠٢٦)، ومش متفعلة غير لما تكتب --late.",
        ]
    return [
        "Tariff: %s, published by the Electricity Utility and Consumer Protection Regulatory Agency (%s)."
        % (tariff.version, tariff.source),
        "Rates are the published piastres per kWh. Segments reprice the whole month, which is why a single extra kWh can cost far more than its rate.",
        "The customer service fee is the monthly figure the same page lists per consumption band.",
        "VAT, stamp duty and other bill lines are not on the tariff page. They are off by default; pass --vat or --other if you know them, or use --actual to see the gap against a real bill.",
        "The late-hours penalty of 20% applies to shops, restaurants and cafes that stay open past the official closing hours during daylight saving (cabinet decision, July 2026); it is off unless you pass --late.",
    ]


def cmd_bill(args: argparse.Namespace) -> int:
    tariff = _tariff(args.tariff)
    category = tariff.category(args.category)
    result = bill(category, args.kwh, late_hours=args.late, vat_pct=args.vat, other_egp=args.other)
    print("%s - %s kWh - segment %s" % (category.label_en, money(args.kwh), result.segment))
    for index, block in enumerate(result.blocks, start=1):
        print("  block %d: %s kWh x %.1f piastres = %s EGP" % (index, money(block.kwh), block.rate_piastres, money(block.egp)))
    print("  energy charge        %10s EGP" % money(result.energy_egp))
    if result.late_penalty_egp:
        print("  late-hours penalty   %10s EGP" % money(result.late_penalty_egp))
    print("  customer service fee %10s EGP" % money(result.service_fee_egp))
    if result.vat_egp:
        print("  VAT                  %10s EGP" % money(result.vat_egp))
    if result.other_egp:
        print("  other charges        %10s EGP" % money(result.other_egp))
    print("  total                %10s EGP   (%.1f piastres/kWh)" % (money(result.total_egp), result.effective_piastres))
    print("  next kWh costs       %10s EGP" % money(marginal_cost(category, args.kwh, late_hours=args.late, vat_pct=args.vat)))
    near = cliff(category, args.kwh, late_hours=args.late, vat_pct=args.vat)
    if near:
        print("  next cliff at %s kWh: crossing it costs %s EGP more (%s kWh away)"
              % (money(near["at_kwh"]), money(near["jump_egp"]), money(near["kwh_to_boundary"])))
    if args.actual:
        a = audit(result, args.actual)
        print("  bill received        %10s EGP -> %s (%+.1f%%)" % (money(a.actual_total_egp), a.verdict, a.difference_pct))
    if args.json:
        print(json.dumps(result.as_dict(), indent=2, ensure_ascii=False))
    return 0


def cmd_whatif(args: argparse.Namespace) -> int:
    tariff = _tariff(args.tariff)
    category = tariff.category(args.category)
    steps = [float(x) for x in args.steps.split(",")] if args.steps else [-20, -10, 0, 10, 20]
    base = bill(category, args.kwh, late_hours=args.late, vat_pct=args.vat).total_egp
    print("%-12s %12s %12s" % ("kWh/month", "bill EGP", "vs now"))
    for step in steps:
        kwh = max(0.0, args.kwh * (1 + step / 100.0))
        total = bill(category, kwh, late_hours=args.late, vat_pct=args.vat).total_egp
        print("%-12s %12s %+12s" % (money(kwh), money(total), money(total - base)))
    return 0


def cmd_solar(args: argparse.Namespace) -> int:
    tariff = _tariff(args.tariff)
    category = tariff.category(args.category)
    case = solar_case(category, args.kwh, args.kwp, yield_kwh_per_kwp_year=args.yield_per_kwp,
                      self_consumption_pct=args.self_consumption, cost_per_kwp_egp=args.cost_per_kwp,
                      late_hours=args.late, vat_pct=args.vat)
    print("%.1f kWp on %s kWh/month (%s)" % (case.kwp, money(case.monthly_kwh), category.label_en))
    print("  generation       %s kWh/month" % money(case.monthly_generation_kwh))
    print("  offset           %s kWh/month" % money(case.offset_kwh))
    print("  bill now         %s EGP" % money(case.bill_before.total_egp))
    print("  bill after       %s EGP" % money(case.bill_after.total_egp))
    print("  saving           %s EGP/month, %s EGP/year" % (money(case.monthly_saving_egp), money(case.annual_saving_egp)))
    print("  installed cost   %s EGP" % money(case.capex_egp))
    print("  payback          %s years" % ("%.1f" % case.payback_years if case.payback_years else "never"))
    return 0


def build_context(args: argparse.Namespace, tariff: Tariff, category_key: str, kwh: float) -> ReportContext:
    category = tariff.category(category_key)
    base = bill(category, kwh, late_hours=args.late, vat_pct=args.vat, other_egp=args.other)
    rows = []
    for step in (-20, -10, 0, 10, 20):
        k = max(0.0, kwh * (1 + step / 100.0))
        total = bill(category, k, late_hours=args.late, vat_pct=args.vat, other_egp=args.other).total_egp
        rows.append((k, total, total - base.total_egp))
    case = None
    if args.kwp:
        case = solar_case(category, kwh, args.kwp, yield_kwh_per_kwp_year=args.yield_per_kwp,
                          self_consumption_pct=args.self_consumption, cost_per_kwp_egp=args.cost_per_kwp,
                          late_hours=args.late, vat_pct=args.vat)
    audit_result = audit(base, args.actual) if args.actual else None
    return ReportContext(
        title_name=args.name,
        category=category,
        bill=base,
        whatif=rows,
        cliff=cliff(category, kwh, late_hours=args.late, vat_pct=args.vat),
        solar=case,
        audit=audit_result,
        lang=args.lang,
        notes=notes_for(tariff, args.lang),
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
    )


def cmd_report(args: argparse.Namespace) -> int:
    tariff = _tariff(args.tariff)
    ctx = build_context(args, tariff, args.category, args.kwh)
    path = write_report(args.out, ctx)
    print("%s - %s EGP for %s kWh (%s)" % (ctx.title_name, money(ctx.bill.total_egp), money(args.kwh), ctx.bill.segment))
    if ctx.cliff:
        print("next cliff at %s kWh: +%s EGP" % (money(ctx.cliff["at_kwh"]), money(ctx.cliff["jump_egp"])))
    print("report: %s" % os.path.abspath(path))
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    tariff = _tariff(args.tariff)
    shop_name = "كافيه، 420 ك.و.س في الشهر" if args.lang == "ar" else "Cafe, 420 kWh a month"
    factory_name = "ورشة، 60,000 ك.و.س في الشهر" if args.lang == "ar" else "Workshop, 60,000 kWh a month"
    shop = build_context(_demo_args(args, "commercial", 420.0, name=shop_name,
                                    kwp=0, actual=None), tariff, "commercial", 420.0)
    shop_path = write_report(args.out, shop, "report-shop.html")
    factory = build_context(_demo_args(args, "industrial_mv", 60000.0, name=factory_name,
                                       kwp=40, actual=None), tariff, "industrial_mv", 60000.0)
    factory_path = write_report(args.out, factory, "report-factory.html")
    print("shop:    %s EGP -> %s" % (money(shop.bill.total_egp), os.path.abspath(shop_path)))
    print("factory: %s EGP -> %s" % (money(factory.bill.total_egp), os.path.abspath(factory_path)))
    return 0


def _demo_args(args: argparse.Namespace, category: str, kwh: float, name: str, kwp: float, actual) -> argparse.Namespace:
    return argparse.Namespace(
        name=name, category=category, kwh=kwh, late=False, vat=0.0, other=0.0, actual=actual,
        kwp=kwp, yield_per_kwp=args.yield_per_kwp, self_consumption=args.self_consumption,
        cost_per_kwp=args.cost_per_kwp, lang=args.lang, out=args.out, tariff=args.tariff,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="powerbill", description="Recompute an Egyptian electricity bill from the published tariff.")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p):
        p.add_argument("--tariff", help="tariff JSON (default: the built-in April 2026 table)")
        p.add_argument("--late", action="store_true", help="apply the 20%% late-hours penalty (shops, restaurants, cafes)")
        p.add_argument("--vat", type=float, default=0.0, help="VAT percent to add, if you know it applies")
        p.add_argument("--other", type=float, default=0.0, help="other fixed charges in EGP")

    b = sub.add_parser("bill", help="print the bill for one month")
    common(b)
    b.add_argument("--category", default="commercial")
    b.add_argument("--kwh", type=float, required=True)
    b.add_argument("--actual", type=float, help="the total on the bill you received, to compare")
    b.add_argument("--json", action="store_true")
    b.set_defaults(func=cmd_bill)

    w = sub.add_parser("whatif", help="the same bill at other consumption levels")
    common(w)
    w.add_argument("--category", default="commercial")
    w.add_argument("--kwh", type=float, required=True)
    w.add_argument("--steps", help="comma separated percent changes, e.g. -30,-10,10,30")
    w.set_defaults(func=cmd_whatif)

    s = sub.add_parser("solar", help="rooftop solar saving and payback on this tariff")
    common(s)
    s.add_argument("--category", default="industrial_mv")
    s.add_argument("--kwh", type=float, required=True)
    s.add_argument("--kwp", type=float, required=True)
    s.add_argument("--yield-per-kwp", type=float, default=DEFAULT_YIELD_KWH_PER_KWP_YEAR)
    s.add_argument("--self-consumption", type=float, default=85.0)
    s.add_argument("--cost-per-kwp", type=float, default=DEFAULT_COST_PER_KWP_EGP)
    s.set_defaults(func=cmd_solar)

    r = sub.add_parser("report", help="write the HTML report")
    common(r)
    r.add_argument("--category", default="commercial")
    r.add_argument("--kwh", type=float, required=True)
    r.add_argument("--name", default="This meter")
    r.add_argument("--actual", type=float)
    r.add_argument("--kwp", type=float)
    r.add_argument("--yield-per-kwp", type=float, default=DEFAULT_YIELD_KWH_PER_KWP_YEAR)
    r.add_argument("--self-consumption", type=float, default=85.0)
    r.add_argument("--cost-per-kwp", type=float, default=DEFAULT_COST_PER_KWP_EGP)
    r.add_argument("--out", default="out")
    r.add_argument("--lang", choices=("en", "ar"), default="en")
    r.set_defaults(func=cmd_report)

    d = sub.add_parser("demo", help="two example reports: a cafe and a workshop")
    d.add_argument("--out", default="out/demo")
    d.add_argument("--lang", choices=("en", "ar"), default="en")
    d.add_argument("--tariff")
    d.add_argument("--yield-per-kwp", type=float, default=DEFAULT_YIELD_KWH_PER_KWP_YEAR)
    d.add_argument("--self-consumption", type=float, default=85.0)
    d.add_argument("--cost-per-kwp", type=float, default=DEFAULT_COST_PER_KWP_EGP)
    d.set_defaults(func=cmd_demo)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
