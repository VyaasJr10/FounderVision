# ============================================================
# FOUNDERVISION — WEEKLY DETAILED REPORT v4
# Clean. Native tables. No matplotlib where tables say it better.
# Handles: ecommerce + retail/supermarket
# ============================================================

import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import warnings
warnings.filterwarnings('ignore')

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph,
    Spacer, Image, PageBreak, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT

# ── Design tokens ─────────────────────────────────────────────────────────────
C = {
    'brand':        '#1A1A2E',
    'green':        '#2E7D32',
    'green_light':  '#E8F5E9',
    'green_mid':    '#C8E6C9',
    'yellow':       '#E65100',
    'yellow_light': '#FFF3E0',
    'yellow_mid':   '#FFE0B2',
    'red':          '#B71C1C',
    'red_light':    '#FFEBEE',
    'red_mid':      '#FFCDD2',
    'blue':         '#1565C0',
    'blue_light':   '#E3F2FD',
    'blue_mid':     '#BBDEFB',
    'text':         '#212121',
    'text_mid':     '#424242',
    'text_soft':    '#757575',
    'border':       '#E0E0E0',
    'border_dark':  '#BDBDBD',
    'bg':           '#FAFAFA',
    'bg_dark':      '#F5F5F5',
    'white':        '#FFFFFF',
    'header_bg':    '#ECEFF1',
}

PAGE_W, PAGE_H = A4
MARGIN    = 15 * mm
CONTENT_W = PAGE_W - 2 * MARGIN

BENCHMARKS = {
    'margin':        {'excellent': 25, 'good': 15, 'warning': 8,  'critical': 0},
    'cogs':          {'efficient': 40, 'moderate': 55, 'high': 65},
    'advertising':   {'efficient': 15, 'moderate': 25, 'high': 35},
    'logistics':     {'efficient': 8,  'moderate': 14, 'high': 20},
    'platform_fees': {'efficient': 10, 'moderate': 18, 'high': 25},
    'tools':         {'efficient': 5,  'moderate': 10, 'high': 15},
    'operations':    {'efficient': 10, 'moderate': 18, 'high': 25},
    'staff':         {'efficient': 20, 'moderate': 30, 'high': 40},
    'wastage':       {'efficient': 2,  'moderate': 5,  'high': 8},
    'shrinkage':     {'efficient': 2,  'moderate': 4,  'high': 6},
}

CURRENCY = 'Rs'


# ── Fonts ──────────────────────────────────────────────────────────────────────
def setup_fonts() -> Tuple[str, str]:
    try:
        fd = Path("fonts")
        if (fd / "Inter-Regular.ttf").exists():
            pdfmetrics.registerFont(TTFont('Inter',      str(fd / "Inter-Regular.ttf")))
            pdfmetrics.registerFont(TTFont('Inter-Bold', str(fd / "Inter-Bold.ttf")))
            return 'Inter', 'Inter-Bold'
    except Exception:
        pass
    return 'Helvetica', 'Helvetica-Bold'


# ── Styles ─────────────────────────────────────────────────────────────────────
def make_styles(fr: str, fb: str) -> dict:
    base = getSampleStyleSheet()

    def add(name, **kw):
        base.add(ParagraphStyle(name, **kw))

    add('HeroTitle',    fontName=fb, fontSize=26, textColor=colors.HexColor(C['brand']),    leading=30, spaceAfter=3)
    add('HeroSub',      fontName=fr, fontSize=10, textColor=colors.HexColor(C['text_soft']),leading=14, spaceAfter=8)
    add('SectionLabel', fontName=fb, fontSize=8,  textColor=colors.HexColor(C['text_soft']),leading=10, spaceAfter=3, spaceBefore=8, letterSpacing=0.5)
    add('Story',        fontName=fr, fontSize=10.5,textColor=colors.HexColor(C['text']),    leading=17, spaceAfter=8)
    add('StoryBold',    fontName=fb, fontSize=10.5,textColor=colors.HexColor(C['text']),    leading=17, spaceAfter=8)
    add('Small',        fontName=fr, fontSize=8,  textColor=colors.HexColor(C['text_soft']),leading=11)
    add('SmallBold',    fontName=fb, fontSize=8,  textColor=colors.HexColor(C['text_soft']),leading=11)

    # KPI styles
    add('KPINum',       fontName=fb, fontSize=20, textColor=colors.HexColor(C['text']),     leading=24, spaceAfter=1)
    add('KPILabel',     fontName=fr, fontSize=8,  textColor=colors.HexColor(C['text_soft']),leading=10, spaceAfter=0)
    add('KPIChange',    fontName=fb, fontSize=8.5,textColor=colors.HexColor(C['text_soft']),leading=11, spaceAfter=0)
    add('KPISubtext',   fontName=fr, fontSize=7.5,textColor=colors.HexColor(C['text_soft']),leading=10, spaceAfter=0)

    # Table cell styles
    add('TH',           fontName=fb, fontSize=8,  textColor=colors.white,                  leading=11, alignment=TA_LEFT)
    add('THR',          fontName=fb, fontSize=8,  textColor=colors.white,                  leading=11, alignment=TA_RIGHT)
    add('TD',           fontName=fr, fontSize=9,  textColor=colors.HexColor(C['text']),     leading=13, alignment=TA_LEFT)
    add('TDR',          fontName=fr, fontSize=9,  textColor=colors.HexColor(C['text']),     leading=13, alignment=TA_RIGHT)
    add('TDB',          fontName=fb, fontSize=9,  textColor=colors.HexColor(C['text']),     leading=13, alignment=TA_LEFT)
    add('TDBR',         fontName=fb, fontSize=9,  textColor=colors.HexColor(C['text']),     leading=13, alignment=TA_RIGHT)

    # Callout styles
    add('CalloutWhite',     fontName=fr, fontSize=10,  textColor=colors.HexColor(C['white']),    leading=16)
    add('CalloutWhiteBold', fontName=fb, fontSize=11,  textColor=colors.HexColor(C['white']),    leading=16, spaceAfter=4)
    add('CalloutDark',      fontName=fr, fontSize=10,  textColor=colors.HexColor(C['text']),     leading=16)
    add('CalloutDarkBold',  fontName=fb, fontSize=11,  textColor=colors.HexColor(C['text']),     leading=16, spaceAfter=4)
    add('Footer',           fontName=fr, fontSize=7.5, textColor=colors.HexColor(C['text_soft']),leading=10, alignment=TA_CENTER)
    add('Question',         fontName=fb, fontSize=13,  textColor=colors.HexColor(C['brand']),    leading=19, spaceAfter=6)

    return base


# ── Number formatting ──────────────────────────────────────────────────────────
def fmt(v: float, compact: bool = True) -> str:
    if compact:
        if abs(v) >= 100000: return f"{CURRENCY} {v/100000:.1f}L"
        if abs(v) >= 1000:   return f"{CURRENCY} {v/1000:.1f}K"
    return f"{CURRENCY} {v:,.0f}"

def pct(v: float) -> str:
    return f"{v:+.1f}%"

def pct_plain(v: float) -> str:
    return f"{v:.1f}%"


# ── Status dot / pill ──────────────────────────────────────────────────────────
def status_color(margin: float) -> str:
    if margin >= BENCHMARKS['margin']['excellent']: return C['green']
    if margin >= BENCHMARKS['margin']['good']:      return C['blue']
    if margin >= BENCHMARKS['margin']['warning']:   return C['yellow']
    return C['red']

def trend_color(change_pct: float) -> str:
    if change_pct > 5:   return C['green']
    if change_pct < -5:  return C['red']
    return C['yellow']

def expense_flag(cat: str, val: float, revenue: float) -> Tuple[str, str]:
    """Returns (flag_text, color)"""
    if revenue <= 0: return '—', C['text_soft']
    pct_val = val / revenue * 100
    bm = BENCHMARKS.get(cat, BENCHMARKS['operations'])
    if pct_val <= bm['efficient']: return '✓ OK',    C['green']
    if pct_val <= bm['moderate']:  return '⚠ Watch', C['yellow']
    return '✗ High', C['red']


# ── Header / Footer on every page ─────────────────────────────────────────────
class PageDressing:
    def __init__(self, client: str, week: str, business_type: str = 'ecommerce'):
        self.client        = client.replace('_', ' ').title()
        self.week          = week
        self.business_type = business_type.capitalize()
        self._n            = 0

    def draw(self, canvas, doc):
        self._n += 1
        canvas.saveState()

        # Top strip
        canvas.setFillColor(colors.HexColor(C['brand']))
        canvas.rect(0, PAGE_H - 10*mm, PAGE_W, 10*mm, fill=1, stroke=0)
        canvas.setFont('Helvetica-Bold', 8)
        canvas.setFillColor(colors.white)
        canvas.drawString(MARGIN, PAGE_H - 6.5*mm, 'FounderVision')
        canvas.setFont('Helvetica', 7.5)
        canvas.drawCentredString(PAGE_W/2, PAGE_H - 6.5*mm,
                                 f"{self.client}  ·  {self.business_type} Report  ·  Week ending {self.week}")
        canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 6.5*mm, f"Page {self._n} of 5")

        # Bottom line
        canvas.setStrokeColor(colors.HexColor(C['border']))
        canvas.setLineWidth(0.5)
        canvas.line(MARGIN, 10*mm, PAGE_W - MARGIN, 10*mm)
        canvas.setFont('Helvetica', 7)
        canvas.setFillColor(colors.HexColor(C['text_soft']))
        canvas.drawCentredString(PAGE_W/2, 6.5*mm,
                                 f"Confidential  ·  Generated {datetime.now().strftime('%b %d, %Y')}")
        canvas.restoreState()


# ── Minimal chart engine — only used where charts > tables ────────────────────
class Charts:
    """Only trend and WoW comparison remain as charts. Everything else is tables."""

    def __init__(self, out: Path):
        self.out = out
        self.out.mkdir(parents=True, exist_ok=True)
        self._paths: List[Path] = []
        plt.rcParams.update({
            'font.family': 'sans-serif',
            'font.sans-serif': ['Arial', 'DejaVu Sans'],
            'axes.unicode_minus': False,
        })

    def _save(self, fig, name: str) -> Path:
        p = self.out / f"{name}_{np.random.randint(99999)}.png"
        fig.savefig(p, dpi=180, bbox_inches='tight', facecolor='white', edgecolor='none')
        plt.close(fig)
        self._paths.append(p)
        return p

    def cleanup(self):
        for p in self._paths:
            try:
                if p.exists(): p.unlink()
            except Exception:
                pass

    def wow_bars(self, curr: Dict, prev: Dict, business_type: str = 'ecommerce') -> Path:
        """Clean minimal WoW bar chart — 3 panels."""
        fig, axes = plt.subplots(1, 3, figsize=(7.5, 3.2))
        fig.patch.set_facecolor('white')

        # Adapt labels for business type
        orders_label = 'Transactions' if business_type == 'retail' else 'Orders'
        orders_key   = 'transactions' if business_type == 'retail' else 'orders'

        cfg = [
            ('Revenue', 'revenue',    True),
            ('Profit',  'profit',     True),
            (orders_label, orders_key, False),
        ]

        pl = prev.get('week_ending', '')[-5:]
        cl = curr.get('week_ending', '')[-5:]

        for ax, (title, key, is_money) in zip(axes, cfg):
            pv  = prev.get(key, 0)
            cv  = curr.get(key, 0)
            chg = ((cv - pv) / abs(pv) * 100) if pv else 0
            col = ('#2E7D32' if chg > 5 else '#B71C1C' if chg < -5 else '#E65100')

            ax.bar([0], [abs(pv)], color='#CFD8DC', width=0.4, zorder=2, edgecolor='none')
            ax.bar([1], [abs(cv)], color=col,        width=0.4, zorder=2, edgecolor='none')

            f   = fmt if is_money else (lambda x: str(int(x)))
            mx  = max(abs(pv), abs(cv)) or 1

            for xi, val, c2 in [(0, pv, '#90A4AE'), (1, cv, col)]:
                ax.text(xi, abs(val) + mx * 0.06, f(val),
                        ha='center', va='bottom', fontsize=9,
                        color=c2, fontweight='bold' if xi == 1 else 'normal')

            if abs(chg) >= 1:
                ax.text(0.5, mx * 0.5, f"{chg:+.0f}%",
                        ha='center', va='center', fontsize=12, color=col,
                        fontweight='bold',
                        bbox=dict(boxstyle='round,pad=0.25', facecolor='white',
                                  edgecolor=col, linewidth=1.5))

            ax.set_xticks([0, 1])
            ax.set_xticklabels([pl, cl], fontsize=8.5, color='#757575')
            ax.set_title(title, fontsize=11, fontweight='bold', color='#424242', pad=10)
            ax.set_ylim(0, mx * 1.4)
            for s in ax.spines.values(): s.set_visible(False)
            ax.tick_params(left=False, labelleft=False, bottom=False)
            ax.set_facecolor('white')

        plt.tight_layout(pad=2)
        return self._save(fig, 'wow')

    def profit_trend(self, trends: Dict) -> Path:
        """Clean profit trend bars."""
        fig, ax = plt.subplots(figsize=(7, 3.0))

        if not trends.get('has_history') or trends.get('weeks_available', 0) < 2:
            ax.text(0.5, 0.5, 'Need 2+ weeks for trend',
                    ha='center', va='center', color='#757575', fontsize=10)
            ax.axis('off')
            return self._save(fig, 'trend')

        pd_ = trends['profit_trend']
        wk  = trends['weeks']
        bar_colors = ['#2E7D32' if p >= 0 else '#B71C1C' for p in pd_]
        x   = list(range(len(pd_)))

        ax.bar(x, pd_, color=bar_colors, width=0.45, alpha=0.9, zorder=2, edgecolor='none')

        mx = max(abs(v) for v in pd_) or 1
        for xi, val in zip(x, pd_):
            offset = mx * 0.05
            y  = val + offset if val >= 0 else val - offset
            va = 'bottom' if val >= 0 else 'top'
            ax.text(xi, y, fmt(val), ha='center', va=va, fontsize=8.5,
                    fontweight='bold', color='#2E7D32' if val >= 0 else '#B71C1C')

        avg = np.mean(pd_)
        ax.axhline(avg, color='#1565C0', linewidth=1.5, linestyle='--', alpha=0.7, zorder=3)
        ax.text(len(pd_) - 0.45, avg + mx * 0.08, f"Avg {fmt(avg)}",
                ha='right', fontsize=8, color='#1565C0', fontweight='bold')
        ax.axhline(0, color='#757575', linewidth=0.8)

        ax.set_xticks(x)
        lbs = ax.set_xticklabels(wk, fontsize=9, color='#757575')
        lbs[-1].set_color(C['brand'])
        lbs[-1].set_fontweight('bold')

        for s in ['top', 'right']:  ax.spines[s].set_visible(False)
        ax.spines['bottom'].set_color('#E0E0E0')
        ax.spines['left'].set_color('#E0E0E0')
        ax.set_facecolor('white')
        ax.grid(axis='y', color='#E0E0E0', linewidth=0.5, zorder=0)
        plt.tight_layout()
        return self._save(fig, 'trend')


# ── Native table builders ──────────────────────────────────────────────────────
class Tables:
    """All the professional native-ReportLab tables."""

    def __init__(self, ST: dict, fr: str, fb: str):
        self.ST = ST
        self.fr = fr
        self.fb = fb

    def _base_style(self, header_rows: int = 1) -> List:
        s = [
            ('FONTNAME',      (0, 0), (-1, header_rows - 1), self.fb),
            ('FONTSIZE',      (0, 0), (-1, -1), 9),
            ('FONTNAME',      (0, header_rows), (-1, -1), self.fr),
            ('BACKGROUND',    (0, 0), (-1, header_rows - 1), colors.HexColor(C['brand'])),
            ('TEXTCOLOR',     (0, 0), (-1, header_rows - 1), colors.white),
            ('ROWBACKGROUNDS',(0, header_rows), (-1, -1),
             [colors.HexColor(C['bg']), colors.white]),
            ('GRID',          (0, 0), (-1, -1), 0.3, colors.HexColor(C['border'])),
            ('LEFTPADDING',   (0, 0), (-1, -1), 3*mm),
            ('RIGHTPADDING',  (0, 0), (-1, -1), 3*mm),
            ('TOPPADDING',    (0, 0), (-1, -1), 2.2*mm),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2.2*mm),
            ('VALIGN',        (0, 0), (-1, -1), 'MIDDLE'),
        ]
        return s

    def kpi_scorecard(self, kpis: List[Dict]) -> Table:
        """
        kpis = [{label, value, subtext, change, status_color}, ...]
        Renders as a single-row card strip — clean, no chart needed.
        """
        cells = []
        for k in kpis:
            val_color = k.get('color', C['text'])
            change    = k.get('change', '')
            subtext   = k.get('subtext', '')
            cell = [
                Paragraph(k['label'],                                           self.ST['KPILabel']),
                Paragraph(f"<font color='{val_color}'>{k['value']}</font>",    self.ST['KPINum']),
                Paragraph(change,                                               self.ST['KPIChange']),
                Paragraph(subtext,                                              self.ST['KPISubtext']),
            ]
            cells.append(cell)

        cw = CONTENT_W / len(kpis)
        t  = Table([cells], colWidths=[cw] * len(kpis))
        t.setStyle(TableStyle([
            ('VALIGN',        (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING',   (0, 0), (-1, -1), 3*mm),
            ('RIGHTPADDING',  (0, 0), (-1, -1), 2*mm),
            ('TOPPADDING',    (0, 0), (-1, -1), 3*mm),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3*mm),
            ('BACKGROUND',    (0, 0), (-1, -1), colors.HexColor(C['bg_dark'])),
            ('BOX',           (0, 0), (-1, -1), 0.5, colors.HexColor(C['border_dark'])),
            ('LINEAFTER',     (0, 0), (-2, -1), 0.5, colors.HexColor(C['border_dark'])),
        ]))
        return t

    def pl_table(self, revenue: float, categories: Dict, profit: float) -> Table:
        """
        Clean P&L breakdown table replacing the waterfall chart.
        Revenue → each expense category → Net Profit
        """
        rows = []

        # Header
        rows.append([
            Paragraph('Line Item',              self.ST['TH']),
            Paragraph('Amount',                 self.ST['THR']),
            Paragraph('% of Revenue',           self.ST['THR']),
            Paragraph('Benchmark',              self.ST['THR']),
            Paragraph('Status',                 self.ST['THR']),
        ])

        # Revenue row
        rows.append([
            Paragraph('Revenue (Net)',           self.ST['TDB']),
            Paragraph(fmt(revenue),             self.ST['TDBR']),
            Paragraph('100%',                   self.ST['TDBR']),
            Paragraph('—',                      self.ST['TDR']),
            Paragraph('',                       self.ST['TD']),
        ])

        # Expense rows — sorted by size
        total_exp = sum(categories.values())
        for cat, val in sorted(categories.items(), key=lambda x: x[1], reverse=True):
            pct_val = (val / revenue * 100) if revenue > 0 else 0
            flag, fcol = expense_flag(cat, val, revenue)
            bm   = BENCHMARKS.get(cat, BENCHMARKS['operations'])
            name = cat.replace('_', ' ').title()
            rows.append([
                Paragraph(f"  {name}",                              self.ST['TD']),
                Paragraph(f"({fmt(val)})",                          self.ST['TDR']),
                Paragraph(f"{pct_val:.1f}%",                        self.ST['TDR']),
                Paragraph(f"< {bm['efficient']}%",                  self.ST['TDR']),
                Paragraph(f"<font color='{fcol}'>{flag}</font>",    self.ST['TD']),
            ])

        # Divider + profit row
        margin = (profit / revenue * 100) if revenue > 0 else 0
        p_col  = C['green'] if profit >= 0 else C['red']
        rows.append([
            Paragraph('Net Profit',             self.ST['TDB']),
            Paragraph(f"<font color='{p_col}'>{fmt(profit)}</font>", self.ST['TDBR']),
            Paragraph(f"<font color='{p_col}'>{pct(margin)}</font>", self.ST['TDBR']),
            Paragraph('> 15%',                  self.ST['TDR']),
            Paragraph(
                f"<font color='{p_col}'>{'✓ Healthy' if profit >= 0 else '✗ Loss'}</font>",
                self.ST['TD']),
        ])

        cws = [68*mm, 34*mm, 30*mm, 26*mm, 22*mm]
        t   = Table(rows, colWidths=cws)
        style = self._base_style(1)
        # Highlight profit row
        profit_row = len(rows) - 1
        style += [
            ('BACKGROUND',  (0, profit_row), (-1, profit_row),
             colors.HexColor(C['green_light'] if profit >= 0 else C['red_light'])),
            ('FONTNAME',    (0, profit_row), (-1, profit_row), self.fb),
            ('LINEABOVE',   (0, profit_row), (-1, profit_row), 1.0,
             colors.HexColor(C['border_dark'])),
            # Revenue row style
            ('BACKGROUND',  (0, 1), (-1, 1), colors.HexColor(C['blue_mid'])),
            ('FONTNAME',    (0, 1), (-1, 1), self.fb),
        ]
        t.setStyle(TableStyle(style))
        return t

    def product_table_ecom(self, product_metrics: Dict) -> Optional[Table]:
        """Top products table for ecommerce."""
        heroes = product_metrics.get('hero_products', [])
        if not heroes:
            return None

        rows = [[
            Paragraph('Product',    self.ST['TH']),
            Paragraph('Revenue',    self.ST['THR']),
            Paragraph('Orders',     self.ST['THR']),
            Paragraph('Share',      self.ST['THR']),
        ]]
        for p in heroes:
            rows.append([
                Paragraph(p['name'][:35],           self.ST['TD']),
                Paragraph(fmt(p['revenue']),         self.ST['TDR']),
                Paragraph(str(p['orders']),          self.ST['TDR']),
                Paragraph(f"{p['revenue_share']:.1f}%", self.ST['TDR']),
            ])

        cws = [95*mm, 35*mm, 25*mm, 25*mm]
        t   = Table(rows, colWidths=cws)
        t.setStyle(TableStyle(self._base_style(1)))
        return t

    def product_table_retail(self, retail: Dict) -> Optional[Table]:
        """
        Combined top products table for retail:
        shows top 5 by revenue with quantity column.
        """
        top_rev = retail.get('top_by_revenue', [])
        top_qty = retail.get('top_by_quantity', [])
        if not top_rev:
            return None

        # Build a qty lookup from the quantity ranking
        qty_map = {p['name']: p['units'] for p in top_qty}

        rows = [[
            Paragraph('Product',        self.ST['TH']),
            Paragraph('Revenue',        self.ST['THR']),
            Paragraph('Rev Share',      self.ST['THR']),
            Paragraph('Units Sold',     self.ST['THR']),
        ]]
        for p in top_rev[:6]:
            units = qty_map.get(p['name'], '—')
            units_str = str(units) if isinstance(units, int) else '—'
            rows.append([
                Paragraph(p['name'][:35],               self.ST['TD']),
                Paragraph(fmt(p['revenue']),             self.ST['TDR']),
                Paragraph(f"{p['revenue_share']:.1f}%", self.ST['TDR']),
                Paragraph(units_str,                     self.ST['TDR']),
            ])

        cws = [88*mm, 34*mm, 30*mm, 28*mm]
        t   = Table(rows, colWidths=cws)
        t.setStyle(TableStyle(self._base_style(1)))
        return t

    def category_table(self, revenue_by_category: Dict, total_revenue: float) -> Optional[Table]:
        """Revenue breakdown by category — retail specific."""
        if not revenue_by_category:
            return None

        rows = [[
            Paragraph('Category',       self.ST['TH']),
            Paragraph('Revenue',        self.ST['THR']),
            Paragraph('Share',          self.ST['THR']),
        ]]
        for cat, rev in sorted(revenue_by_category.items(), key=lambda x: x[1], reverse=True):
            share = (rev / total_revenue * 100) if total_revenue > 0 else 0
            rows.append([
                Paragraph(str(cat)[:30],            self.ST['TD']),
                Paragraph(fmt(rev),                 self.ST['TDR']),
                Paragraph(f"{share:.1f}%",          self.ST['TDR']),
            ])

        cws = [100*mm, 42*mm, 38*mm]
        t   = Table(rows, colWidths=cws)
        t.setStyle(TableStyle(self._base_style(1)))
        return t

    def inventory_table(self, slow: List, dead: List, stockout: List) -> Optional[Table]:
        """
        Combined inventory health table — slow movers, dead stock, stockout risk.
        Only shows populated sections.
        """
        rows = []
        has_data = False

        if stockout:
            rows.append([
                Paragraph('Product',    self.ST['TH']),
                Paragraph('Status',     self.ST['TH']),
                Paragraph('Detail',     self.ST['TH']),
            ])
            for item in stockout[:4]:
                rows.append([
                    Paragraph(item['name'][:35],                                                self.ST['TD']),
                    Paragraph(f"<font color='{C['red']}'>⚠ Stockout Risk</font>",              self.ST['TD']),
                    Paragraph(f"{item['days_remaining']}d stock left · {item['daily_velocity']} units/day", self.ST['Small']),
                ])
            has_data = True

        if dead:
            if not rows:
                rows.append([
                    Paragraph('Product',    self.ST['TH']),
                    Paragraph('Status',     self.ST['TH']),
                    Paragraph('Detail',     self.ST['TH']),
                ])
            for item in dead[:4]:
                rows.append([
                    Paragraph(item['name'][:35],                                                self.ST['TD']),
                    Paragraph(f"<font color='{C['text_soft']}'>● Dead Inventory</font>",       self.ST['TD']),
                    Paragraph('Zero sales in 14+ days',                                        self.ST['Small']),
                ])
            has_data = True

        if slow and not stockout and not dead:
            if not rows:
                rows.append([
                    Paragraph('Product',    self.ST['TH']),
                    Paragraph('Status',     self.ST['TH']),
                    Paragraph('Detail',     self.ST['TH']),
                ])
            for item in slow[:4]:
                rows.append([
                    Paragraph(item['name'][:35],                                                self.ST['TD']),
                    Paragraph(f"<font color='{C['yellow']}'>↓ Slow Mover</font>",             self.ST['TD']),
                    Paragraph(f"Rev: {fmt(item['revenue'])} this week",                        self.ST['Small']),
                ])
            has_data = True

        if not has_data:
            return None

        cws = [90*mm, 44*mm, 46*mm]
        t   = Table(rows, colWidths=cws)
        t.setStyle(TableStyle(self._base_style(1)))
        return t

    def wow_comparison_table(self, curr: Dict, prev: Dict, business_type: str = 'ecommerce') -> Table:
        """
        Clean side-by-side comparison table for WoW — shown alongside or instead of chart.
        """
        curr_w = curr.get('week_ending', 'This week')[-5:]
        prev_w = prev.get('week_ending', 'Last week')[-5:]

        orders_key   = 'transactions' if business_type == 'retail' else 'orders'
        orders_label = 'Transactions' if business_type == 'retail' else 'Orders'
        basket_label = 'Avg Basket'   if business_type == 'retail' else 'Avg Order Value'
        basket_key   = 'avg_basket_value' if business_type == 'retail' else 'avg_order_value'

        rows = [[
            Paragraph('Metric',         self.ST['TH']),
            Paragraph(prev_w,           self.ST['THR']),
            Paragraph(curr_w,           self.ST['THR']),
            Paragraph('Change',         self.ST['THR']),
            Paragraph('Direction',      self.ST['THR']),
        ]]

        metrics_cfg = [
            ('Revenue',     'revenue',     True,  True),
            ('Gross Sales', 'gross_sales', True,  True),
            ('Returns',     'returns',     True,  False),
            ('Expenses',    'expenses',    True,  False),
            ('Profit',      'profit',      True,  True),
            ('Margin',      'profit_margin', False, True),
            (orders_label,  orders_key,    False, True),
            (basket_label,  basket_key,    True,  True),
        ]

        for label, key, is_money, higher_better in metrics_cfg:
            pv  = prev.get(key, 0) or 0
            cv  = curr.get(key, 0) or 0
            chg = ((cv - pv) / abs(pv) * 100) if pv else 0

            if is_money:
                pv_str = fmt(pv)
                cv_str = fmt(cv)
                chg_str = pct(chg) if pv else '—'
            else:
                if key == 'profit_margin':
                    pv_str  = f"{pv:.1f}%"
                    cv_str  = f"{cv:.1f}%"
                    chg_str = f"{cv - pv:+.1f}pp"
                else:
                    pv_str  = str(int(pv))
                    cv_str  = str(int(cv))
                    chg_str = pct(chg) if pv else '—'

            if pv == 0:
                arrow_col = C['text_soft']
                arrow     = '→ New'
            elif abs(chg) < 2:
                arrow_col = C['text_soft']
                arrow     = '→ Flat'
            elif (chg > 0) == higher_better:
                arrow_col = C['green']
                arrow     = f"↑ Better"
            else:
                arrow_col = C['red']
                arrow     = f"↓ Worse"

            rows.append([
                Paragraph(label,        self.ST['TD']),
                Paragraph(pv_str,       self.ST['TDR']),
                Paragraph(cv_str,       self.ST['TDR']),
                Paragraph(chg_str,      self.ST['TDR']),
                Paragraph(f"<font color='{arrow_col}'>{arrow}</font>", self.ST['TD']),
            ])

        cws = [54*mm, 32*mm, 32*mm, 28*mm, 34*mm]
        t   = Table(rows, colWidths=cws)
        style = self._base_style(1)
        # Highlight profit row
        for i, (label, key, _, _) in enumerate(metrics_cfg, start=1):
            if key == 'profit':
                cv = curr.get(key, 0) or 0
                bg = C['green_light'] if cv >= 0 else C['red_light']
                style.append(('BACKGROUND', (0, i), (-1, i), colors.HexColor(bg)))
                style.append(('FONTNAME',   (0, i), (-1, i), self.fb))
        t.setStyle(TableStyle(style))
        return t

    def insights_table(self, insights: List[Dict]) -> Optional[Table]:
        """Pipeline insights as a clean table."""
        if not insights:
            return None

        rows = [[
            Paragraph('Priority',   self.ST['TH']),
            Paragraph('Signal',     self.ST['TH']),
            Paragraph('What to do', self.ST['TH']),
        ]]

        type_map = {
            'critical': (C['red'],    '🔴 Critical'),
            'warning':  (C['yellow'], '🟡 Watch'),
            'positive': (C['green'],  '🟢 Good'),
        }

        for ins in insights[:5]:
            col, label = type_map.get(ins['type'], (C['text_soft'], '—'))
            rows.append([
                Paragraph(f"<font color='{col}'>{label}</font>",    self.ST['TD']),
                Paragraph(f"<b>{ins.get('title','')}</b><br/>"
                           f"<font color='{C['text_soft']}'>{ins.get('description','')[:80]}</font>",
                           self.ST['TD']),
                Paragraph(ins.get('action', '')[:120],              self.ST['Small']),
            ])

        cws = [26*mm, 82*mm, 72*mm]
        t   = Table(rows, colWidths=cws)
        t.setStyle(TableStyle(self._base_style(1)))
        return t


# ── Data loaders ───────────────────────────────────────────────────────────────
class TrendLoader:
    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)

    def load(self, client_id: str, weeks: int = 4) -> List[Dict]:
        f = self.data_dir / "clients" / client_id / "history" / "metrics_history.jsonl"
        if not f.exists(): return []
        entries = []
        try:
            with open(f) as fh:
                for line in fh:
                    if line.strip():
                        entries.append(json.loads(line))
        except Exception:
            return []
        entries.sort(key=lambda x: x.get('week_ending', ''))
        return entries[-weeks:]

    def get_trends(self, client_id: str) -> Dict:
        entries = self.load(client_id, 4)
        if not entries:
            return {'has_history': False, 'weeks_available': 0}

        orders_key = 'transactions' if entries[-1].get('business_type') == 'retail' else 'orders'
        return {
            'has_history':     True,
            'weeks_available': len(entries),
            'revenue_trend':   [e.get('revenue', 0)       for e in entries],
            'profit_trend':    [e.get('profit', 0)        for e in entries],
            'margin_trend':    [e.get('profit_margin', 0) for e in entries],
            'orders_trend':    [e.get(orders_key, 0)      for e in entries],
            'weeks':           [e.get('week_ending', '')[-5:] for e in entries],
            'raw':             entries,
        }


# ── Narrative engine ───────────────────────────────────────────────────────────
class Narrator:
    def __init__(self, m: Dict, prev: Optional[Dict], tr: Dict):
        self.m             = m
        self.prev          = prev
        self.tr            = tr
        self.business_type = m.get('business_type', 'ecommerce')
        self.is_retail     = self.business_type == 'retail'

    def health_score(self) -> Tuple[int, str]:
        score  = 50
        m      = self.m
        margin = m.get('profit_margin', 0)
        rev    = m.get('revenue', 0)
        exp    = m.get('expenses', 0)

        if margin > BENCHMARKS['margin']['excellent']:  score += 25
        elif margin > BENCHMARKS['margin']['good']:     score += 15
        elif margin > BENCHMARKS['margin']['warning']:  score += 5
        elif margin < 0:                                score -= 25
        else:                                           score -= 10

        rt = self.tr.get('revenue_trend', [])
        if len(rt) >= 2:
            if rt[-1] > rt[0] * 1.1:    score += 15
            elif rt[-1] < rt[0] * 0.97: score -= 15

        if rev > 0:
            ratio = exp / rev
            if ratio < 0.6:    score += 10
            elif ratio > 0.85: score -= 10

        # Retail bonus signals
        if self.is_retail:
            retail = m.get('retail_metrics', {})
            if retail.get('stockout_risks'):  score -= 10
            if retail.get('dead_inventory'):  score -= 5
            gm = retail.get('gross_margin_pct')
            if gm and gm > 25: score += 5

        score = max(5, min(97, score))
        zone  = ('Strong' if score >= 70 else 'Moderate' if score >= 40 else 'Fragile')
        return score, zone

    def headline(self) -> Tuple[str, str, str]:
        m      = self.m
        margin = m.get('profit_margin', 0)
        profit = m.get('profit', 0)
        rev    = m.get('revenue', 0)
        cats   = m.get('expense_breakdown', {}).get('categories', {})

        txn_label = 'transactions' if self.is_retail else 'orders'
        txn_count = m.get('transactions' if self.is_retail else 'orders', 0)

        if margin < 0:
            top     = max(cats, key=cats.get) if cats else 'expenses'
            top_pct = (cats.get(top, 0) / rev * 100) if rev > 0 else 0
            return (
                f"You spent {fmt(abs(profit))} more than you earned.",
                f"{top.replace('_',' ').title()} at {top_pct:.0f}% of revenue is the biggest driver. "
                f"At this rate that is {fmt(abs(profit)*52, compact=False)} a year.",
                C['red']
            )

        if self.is_retail:
            retail = m.get('retail_metrics', {})
            stockout = retail.get('stockout_risks', [])
            dead     = retail.get('dead_inventory', [])

            if stockout:
                return (
                    f"Profitable week — but {len(stockout)} product(s) at stockout risk.",
                    f"{fmt(rev)} revenue, {margin:.0f}% margin. "
                    f"Immediate action needed: restock before losing sales on fast movers.",
                    C['yellow']
                )
            if len(dead) >= 3:
                return (
                    f"Profitable week — but capital stuck in dead inventory.",
                    f"{fmt(rev)} revenue, {margin:.0f}% margin across {txn_count} {txn_label}. "
                    f"{len(dead)} products sitting unsold. Clear the shelf space.",
                    C['yellow']
                )
            if margin > BENCHMARKS['margin']['excellent']:
                return (
                    f"Strong week — {margin:.0f}% margin on {fmt(rev)}.",
                    f"Store kept {fmt(profit)} after all costs across {txn_count} {txn_label}. "
                    f"Stock levels and costs are well-managed.",
                    C['green']
                )
            return (
                f"Solid week — {margin:.0f}% margin on {fmt(rev)}.",
                f"{fmt(profit)} profit across {txn_count} {txn_label}. "
                f"Business is stable. Keep monitoring inventory and basket size.",
                C['green']
            )

        # Ecommerce headlines
        ad_pct  = (cats.get('advertising', 0) / rev * 100) if rev > 0 else 0
        cogs_pct= (cats.get('cogs', 0) / rev * 100)         if rev > 0 else 0
        orders  = m.get('orders', 0)

        if cogs_pct > BENCHMARKS['cogs']['high']:
            return (
                f"Profitable — but product costs are eating into it.",
                f"COGS at {cogs_pct:.0f}% of revenue ({fmt(cats.get('cogs',0))}) is above the {BENCHMARKS['cogs']['high']}% threshold.",
                C['yellow']
            )
        if ad_pct > BENCHMARKS['advertising']['high']:
            return (
                f"Profitable — but ads are costing too much.",
                f"Advertising at {ad_pct:.0f}% of revenue is well above the {BENCHMARKS['advertising']['efficient']}% benchmark.",
                C['yellow']
            )
        if margin > BENCHMARKS['margin']['excellent']:
            return (
                f"Strong week — {margin:.0f}% margin on {fmt(rev)}.",
                f"You kept {fmt(profit)} after all costs across {orders} orders. Business in a good position to grow.",
                C['green']
            )
        return (
            f"Solid week — {margin:.0f}% margin on {fmt(rev)}.",
            f"{fmt(profit)} profit across {orders} orders. Stable. Focus: keep the momentum.",
            C['green']
        )

    def wow_story(self) -> str:
        if not self.prev:
            return ("This is your first report — there is nothing to compare against yet. "
                    "These numbers are your baseline. Next week you will see exactly how much has changed.")

        cv  = self.m.get('revenue', 0)
        pv  = self.prev.get('revenue', 0)
        cp  = self.m.get('profit', 0)
        pp  = self.prev.get('profit', 0)
        chg = ((cv - pv) / abs(pv) * 100) if pv else 0

        rev_line = (
            f"Revenue {'jumped' if chg > 50 else 'grew' if chg > 15 else 'fell sharply' if chg < -30 else 'fell' if chg < -10 else 'was stable'} "
            f"{'(' + pct(chg) + ')' if abs(chg) >= 2 else ''} — from {fmt(pv)} to {fmt(cv)}."
        )

        if cp < 0 and pp > 0:
            profit_line = (f"More importantly: moved from {fmt(pp)} profit to a {fmt(abs(cp))} loss — "
                          f"a {fmt(abs(cp-pp))} swing. Worth understanding why.")
        elif cp > 0 and pp < 0:
            profit_line = f"Good news: flipped back to profit. From a {fmt(abs(pp))} loss to {fmt(cp)} profit."
        elif cp > pp * 1.15:
            profit_line = f"Profit improved {((cp-pp)/abs(pp)*100):.0f}% to {fmt(cp)}."
        elif cp < pp * 0.85 and pp > 0:
            profit_line = f"Profit compressed to {fmt(cp)} from {fmt(pp)} — check which cost category moved."
        else:
            profit_line = f"Profit held steady at {fmt(cp)}."

        return f"{rev_line} {profit_line}"

    def expense_story(self) -> str:
        cats = self.m.get('expense_breakdown', {}).get('categories', {})
        rev  = self.m.get('revenue', 0)
        if not cats:
            return "No expense categories found. Add a 'category' column to your expenses file for a full breakdown."

        lines = []
        for cat, val in sorted(cats.items(), key=lambda x: x[1], reverse=True)[:3]:
            pct_val = (val / rev * 100) if rev > 0 else 0
            bm      = BENCHMARKS.get(cat, BENCHMARKS['operations'])
            name    = cat.replace('_', ' ').title()
            if pct_val > bm['high']:
                lines.append(f"{name} is running hot at {pct_val:.0f}% of revenue — target is under {bm['efficient']}%.")
            elif pct_val > bm['moderate']:
                lines.append(f"{name} at {pct_val:.0f}% is worth watching — ideally under {bm['moderate']}%.")
            else:
                lines.append(f"{name} at {pct_val:.0f}% is within range.")
        return "  ".join(lines)

    def trend_story(self) -> str:
        if not self.tr.get('has_history') or self.tr.get('weeks_available', 0) < 2:
            return "You need at least two weeks of data before a trend becomes visible."

        pd_ = self.tr['profit_trend']
        avg = np.mean(pd_)
        last, prev_ = pd_[-1], pd_[-2]
        prof = sum(1 for p in pd_ if p > 0)
        loss = len(pd_) - prof
        direction = ("improving" if last > prev_ * 1.1 else "declining" if last < prev_ * 0.9 else "holding steady")
        pattern   = (f"{prof} of {len(pd_)} weeks profitable" if prof >= loss
                     else f"{loss} of {len(pd_)} weeks loss-making")

        return (f"{pattern.capitalize()}. "
                f"This week ({fmt(last)}) is {direction} vs last week ({fmt(prev_)}). "
                f"{len(pd_)}-week average: {fmt(avg)}.")

    def founder_note(self) -> Tuple[str, str, str, str]:
        m      = self.m
        margin = m.get('profit_margin', 0)
        profit = m.get('profit', 0)
        rev    = m.get('revenue', 0)
        cats   = m.get('expense_breakdown', {}).get('categories', {})

        if self.is_retail:
            txn     = m.get('transactions', 0)
            basket  = m.get('avg_basket_value', 0)
            retail  = m.get('retail_metrics', {})
            stockout = retail.get('stockout_risks', [])
            dead    = retail.get('dead_inventory', [])

            if margin < 0:
                top     = max(cats, key=cats.get) if cats else 'expenses'
                top_val = cats.get(top, 0)
                top_pct = (top_val / rev * 100) if rev > 0 else 0
                note = (f"This week the store spent {fmt(abs(profit))} more than it earned. "
                        f"Revenue was {fmt(rev)} across {txn} transactions — average basket {fmt(basket)}. "
                        f"Total costs were {fmt(m.get('expenses',0))}. "
                        f"{top.replace('_',' ').title()} alone was {fmt(top_val)} ({top_pct:.0f}% of revenue). "
                        f"That is the first number to address.")
                question = f"Are inventory orders aligned with actual weekly sales velocity — or is the store over-ordering?"
                return "This week was a loss.", note, question, C['red_light']

            if stockout:
                names = ', '.join(r['name'][:20] for r in stockout[:2])
                note = (f"Store made {fmt(profit)} profit this week — a {margin:.1f}% margin on {fmt(rev)} revenue. "
                        f"The immediate operational risk: {len(stockout)} product(s) ({names}...) "
                        f"are running low and could stock out within days. "
                        f"Lost sales on fast movers cost more than the reorder.")
                question = "Can a reorder be placed on the at-risk products today?"
                return "Profitable — restock urgently.", note, question, C['yellow_light']

            if margin > BENCHMARKS['margin']['excellent']:
                note = (f"Good week. {fmt(rev)} revenue across {txn} transactions — "
                        f"average basket {fmt(basket)}. "
                        f"After all costs, {fmt(profit)} remained — a {margin:.1f}% margin. "
                        f"Inventory and cost management are working well.")
                question = "What drove this week — and can the same conditions be repeated?"
                return "Strong week.", note, question, C['green_light']

            note = (f"{fmt(rev)} revenue, {txn} transactions, {fmt(basket)} average basket. "
                    f"Profit: {fmt(profit)} — a {margin:.1f}% margin. "
                    f"Store is stable. "
                    f"There is {BENCHMARKS['margin']['excellent']-margin:.1f} points between here and excellent.")
            question = "Is there one product category where pricing could be tested upward without losing customers?"
            return "Solid week.", note, question, C['blue_light']

        # Ecommerce
        orders = m.get('orders', 0)
        aov    = m.get('avg_order_value', 0)

        if margin < 0:
            top     = max(cats, key=cats.get) if cats else 'expenses'
            top_val = cats.get(top, 0)
            top_pct = (top_val / rev * 100) if rev > 0 else 0
            note = (f"This week the business spent {fmt(abs(profit))} more than it earned. "
                    f"Revenue came in at {fmt(rev)} across {orders} orders (avg order {fmt(aov)}). "
                    f"Total costs: {fmt(m.get('expenses',0))}. "
                    f"{top.replace('_',' ').title()} alone was {fmt(top_val)} ({top_pct:.0f}% of revenue). "
                    f"That is the number to focus on first.")
            question = f"If {top.replace('_',' ').title()} came down by 20%, would the business break even?"
            return "This week was a loss.", note, question, C['red_light']

        elif margin < BENCHMARKS['margin']['warning']:
            note = (f"Revenue was {fmt(rev)} across {orders} orders — avg order value {fmt(aov)}. "
                    f"After costs, {fmt(profit)} was left — a {margin:.1f}% margin. "
                    f"That is thin. The gap to healthy (around {BENCHMARKS['margin']['good']}%) "
                    f"is {BENCHMARKS['margin']['good']-margin:.1f} percentage points.")
            question = "Which products could absorb a 5% price increase without losing customers?"
            return "Margins are tight.", note, question, C['yellow_light']

        elif margin > BENCHMARKS['margin']['excellent']:
            note = (f"Good week. {fmt(rev)} revenue, {orders} orders at {fmt(aov)} average. "
                    f"After all costs, {fmt(profit)} remained — a {margin:.1f}% margin. "
                    f"Above the {BENCHMARKS['margin']['excellent']}% benchmark. Ready to grow.")
            question = "What drove this week — and can you make it happen again?"
            return "Strong week.", note, question, C['green_light']

        note = (f"{fmt(rev)} revenue, {orders} orders at {fmt(aov)} average. "
                f"Profit: {fmt(profit)} — a {margin:.1f}% margin. Business is healthy. "
                f"{BENCHMARKS['margin']['excellent']-margin:.1f} points between here and excellent.")
        question = "What is the one thing — price, cost, or volume — easiest to improve this week?"
        return "Solid week.", note, question, C['blue_light']


# ── Layout helpers ─────────────────────────────────────────────────────────────
def rule(w: float = CONTENT_W) -> HRFlowable:
    return HRFlowable(width=w, thickness=0.5,
                      color=colors.HexColor(C['border']), spaceAfter=5, spaceBefore=2)

def callout(text: str, bg: str, ST: dict, bold_first_line: bool = False) -> Table:
    parts = text.split('\n', 1) if '\n' in text else [text]
    is_light = bg in (C['green_light'], C['yellow_light'], C['red_light'],
                      C['blue_light'], C['bg'], C['bg_dark'])
    paras = []
    for i, part in enumerate(parts):
        if is_light:
            style = 'CalloutDarkBold' if i == 0 and bold_first_line else 'CalloutDark'
        else:
            style = 'CalloutWhiteBold' if i == 0 and bold_first_line else 'CalloutWhite'
        paras.append(Paragraph(part, ST[style]))

    t = Table([[paras]], colWidths=[CONTENT_W])
    t.setStyle(TableStyle([
        ('BACKGROUND',    (0,0), (-1,-1), colors.HexColor(bg)),
        ('LEFTPADDING',   (0,0), (-1,-1), 5*mm),
        ('RIGHTPADDING',  (0,0), (-1,-1), 5*mm),
        ('TOPPADDING',    (0,0), (-1,-1), 4*mm),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4*mm),
    ]))
    return t

def section_header(title: str, ST: dict) -> List:
    return [Paragraph(title, ST['SectionLabel']), rule()]

def pct_change_str(curr: Dict, prev: Optional[Dict], key: str) -> str:
    if not prev: return ""
    pv = prev.get(key, 0)
    cv = curr.get(key, 0)
    if not pv: return ""
    chg = (cv - pv) / abs(pv) * 100
    return f"{chg:+.0f}% vs last week"


# ── Main report class ──────────────────────────────────────────────────────────
class Report:
    def __init__(self, client_id: str, data_dir: str = "data"):
        self.client_id     = client_id
        self.data_dir      = Path(data_dir)
        self.hist_dir      = self.data_dir / "clients" / client_id / "history"
        self.out_dir       = self.data_dir / "clients" / client_id / "output"
        self.out_dir.mkdir(parents=True, exist_ok=True)

        self.m             = self._load("current_week.json")
        self.tr            = TrendLoader(data_dir).get_trends(client_id)
        self.prev          = self._load_prev()
        self.narr          = Narrator(self.m or {}, self.prev, self.tr)
        self.business_type = (self.m or {}).get('business_type', 'ecommerce')
        self.is_retail     = self.business_type == 'retail'

        self.FONT_R, self.FONT_B = setup_fonts()
        self.ST     = make_styles(self.FONT_R, self.FONT_B)
        self.tmp    = self.out_dir / "_tmp"
        self.charts = Charts(self.tmp)
        self.tbls   = Tables(self.ST, self.FONT_R, self.FONT_B)

    def _load(self, fn: str) -> Optional[Dict]:
        try:
            with open(self.hist_dir / fn) as f:
                return json.load(f)
        except Exception:
            return None

    def _load_prev(self) -> Optional[Dict]:
        if not self.m: return None
        curr    = self.m.get('week_ending')
        history = TrendLoader(str(self.data_dir)).load(self.client_id, 4)
        for e in reversed(history):
            if e.get('week_ending') != curr:
                return e
        return None

    # ── PAGE 1 — How did this week go? ────────────────────────────────────────
    def page1(self) -> List:
        el = []
        m  = self.m or {}

        el.append(Paragraph("How did this week go?", self.ST['HeroTitle']))
        el.append(Paragraph(f"Week ending {m.get('week_ending','')}", self.ST['HeroSub']))

        # Headline callout
        big, supporting, hcol = self.narr.headline()
        el.append(callout(f"{big}\n{supporting}", hcol, self.ST, bold_first_line=True))
        el.append(Spacer(1, 10))

        # KPI scorecard — adapts per business type
        rev    = m.get('revenue', 0)
        profit = m.get('profit', 0)
        margin = m.get('profit_margin', 0)
        p_col  = C['green'] if profit >= 0 else C['red']
        m_col  = status_color(margin)
        score, zone = self.narr.health_score()
        zone_col = (C['green'] if zone == 'Strong' else C['yellow'] if zone == 'Moderate' else C['red'])

        if self.is_retail:
            txn    = m.get('transactions', 0)
            basket = m.get('avg_basket_value', 0)
            retail = m.get('retail_metrics', {})
            units  = retail.get('total_units_sold')
            kpis = [
                {'label': 'Revenue',          'value': fmt(rev),          'change': pct_change_str(m, self.prev, 'revenue'),                  'color': C['blue']},
                {'label': 'Net Profit',        'value': fmt(profit),       'change': pct_change_str(m, self.prev, 'profit'),                   'color': p_col},
                {'label': 'Margin',            'value': pct_plain(margin), 'change': '',                                                       'color': m_col},
                {'label': 'Transactions',      'value': str(txn),          'change': pct_change_str(m, self.prev, 'transactions'),              'color': C['text']},
                {'label': 'Avg Basket',        'value': fmt(basket),       'change': pct_change_str(m, self.prev, 'avg_basket_value'),         'color': C['text']},
                {'label': 'Health Score',      'value': f"{score}/100",    'change': zone,                                                     'color': zone_col},
            ]
            if units is not None:
                kpis[4] = {'label': 'Units Sold', 'value': f"{units:,}", 'change': '', 'color': C['text']}
        else:
            orders = m.get('orders', 0)
            aov    = m.get('avg_order_value', 0)
            kpis = [
                {'label': 'Revenue',       'value': fmt(rev),          'change': pct_change_str(m, self.prev, 'revenue'),          'color': C['blue']},
                {'label': 'Net Profit',    'value': fmt(profit),       'change': pct_change_str(m, self.prev, 'profit'),            'color': p_col},
                {'label': 'Margin',        'value': pct_plain(margin), 'change': '',                                               'color': m_col},
                {'label': 'Orders',        'value': str(orders),       'change': pct_change_str(m, self.prev, 'orders'),            'color': C['text']},
                {'label': 'Avg Order',     'value': fmt(aov),          'change': pct_change_str(m, self.prev, 'avg_order_value'),  'color': C['text']},
                {'label': 'Health Score',  'value': f"{score}/100",    'change': zone,                                             'color': zone_col},
            ]

        el.append(self.tbls.kpi_scorecard(kpis))
        el.append(Spacer(1, 12))

        # Health score explanation — plain text, no chart
        el.extend(section_header("BUSINESS HEALTH", self.ST))
        health_text = (
            f"Score: {score}/100 — {zone}.  "
            f"{'Strong margin and growing revenue.' if score >= 70 else 'Operational pressure detected — margin or cost issues need attention.' if score < 40 else 'Healthy but room to improve margin or revenue consistency.'}"
        )
        el.append(Paragraph(health_text, self.ST['Story']))

        # Retail-specific: quick inventory alert inline on page 1
        if self.is_retail:
            retail = m.get('retail_metrics', {})
            stockout = retail.get('stockout_risks', [])
            dead     = retail.get('dead_inventory', [])
            if stockout or dead:
                el.extend(section_header("INVENTORY ALERTS", self.ST))
                if stockout:
                    names = ', '.join(r['name'][:20] for r in stockout[:3])
                    el.append(callout(
                        f"⚠ Stockout risk: {names}{'...' if len(stockout) > 3 else ''} — reorder now.",
                        C['yellow_light'], self.ST))
                    el.append(Spacer(1, 4))
                if dead:
                    el.append(callout(
                        f"● {len(dead)} product(s) with zero sales in 14+ days — cash sitting idle on shelf.",
                        C['bg_dark'], self.ST))

        return el

    # ── PAGE 2 — Better or worse than last week? ──────────────────────────────
    def page2(self) -> List:
        el = []
        el.append(Paragraph("Is this week better or worse?", self.ST['HeroTitle']))
        el.append(Paragraph("How the key numbers shifted compared to last week.", self.ST['HeroSub']))

        el.append(callout(self.narr.wow_story(), C['blue_light'], self.ST))
        el.append(Spacer(1, 10))

        if self.prev and self.m:
            # WoW bar chart — still useful here as visual signal
            img = self.charts.wow_bars(self.m, self.prev, self.business_type)
            el.append(Image(str(img), width=CONTENT_W, height=80*mm))
            el.append(Spacer(1, 10))

            # Detailed comparison table
            el.extend(section_header("FULL WEEK-OVER-WEEK BREAKDOWN", self.ST))
            el.append(self.tbls.wow_comparison_table(self.m, self.prev, self.business_type))
            el.append(Spacer(1, 8))

            # Product table — adapts per business type
            if self.is_retail:
                retail = (self.m or {}).get('retail_metrics', {})
                pt = self.tbls.product_table_retail(retail)
                if pt:
                    el.extend(section_header("TOP PRODUCTS THIS WEEK", self.ST))
                    el.append(pt)
            else:
                pm = (self.m or {}).get('product_metrics', {})
                pt = self.tbls.product_table_ecom(pm)
                if pt:
                    el.extend(section_header("TOP PRODUCTS THIS WEEK", self.ST))
                    el.append(pt)
        else:
            el.append(Spacer(1, 20*mm))
            el.append(callout(
                "No prior week yet — comparison will appear from next report.",
                C['bg'], self.ST))

            # Still show product table even without prior week
            if self.is_retail:
                retail = (self.m or {}).get('retail_metrics', {})
                pt = self.tbls.product_table_retail(retail)
            else:
                pm = (self.m or {}).get('product_metrics', {})
                pt = self.tbls.product_table_ecom(pm)
            if pt:
                el.extend(section_header("TOP PRODUCTS THIS WEEK", self.ST))
                el.append(pt)

        return el

    # ── PAGE 3 — Where did the money go? ──────────────────────────────────────
    def page3(self) -> List:
        el = []
        el.append(Paragraph("Where did the money go?", self.ST['HeroTitle']))
        el.append(Paragraph("Every rupee of revenue, mapped to where it went.", self.ST['HeroSub']))

        m      = self.m or {}
        rev    = m.get('revenue', 0)
        cats   = m.get('expense_breakdown', {}).get('categories', {})
        profit = m.get('profit', 0)

        # P&L table — replaces waterfall chart
        el.extend(section_header("PROFIT & LOSS BREAKDOWN", self.ST))
        el.append(self.tbls.pl_table(rev, cats, profit))
        el.append(Spacer(1, 12))

        # Plain English read
        el.extend(section_header("WHAT THIS TELLS YOU", self.ST))
        el.append(Paragraph(self.narr.expense_story(), self.ST['Story']))
        el.append(Spacer(1, 4))
        el.append(Paragraph(
            "Status guide:  ✓ OK = within benchmark  ·  ⚠ Watch = approaching limit  ·  ✗ High = above target",
            self.ST['Small']))
        el.append(Spacer(1, 12))

        # Retail: category revenue breakdown + inventory health
        if self.is_retail:
            retail = m.get('retail_metrics', {})

            cat_rev = retail.get('revenue_by_category', {})
            if cat_rev:
                el.extend(section_header("REVENUE BY CATEGORY", self.ST))
                el.append(self.tbls.category_table(cat_rev, rev))
                el.append(Spacer(1, 12))

            inv_table = self.tbls.inventory_table(
                retail.get('slow_movers', []),
                retail.get('dead_inventory', []),
                retail.get('stockout_risks', []),
            )
            if inv_table:
                el.extend(section_header("INVENTORY HEALTH", self.ST))
                el.append(inv_table)
                el.append(Spacer(1, 4))
                el.append(Paragraph(
                    "⚠ Stockout Risk = reorder needed within days  ·  "
                    "● Dead Inventory = zero sales 14+ days  ·  "
                    "↓ Slow Mover = bottom 20% this week",
                    self.ST['Small']))
        else:
            # Ecommerce: weak products table
            pm = m.get('product_metrics', {})
            weak = pm.get('weak_products', [])
            if weak:
                el.extend(section_header("UNDERPERFORMING PRODUCTS", self.ST))
                rows = [[
                    Paragraph('Product',  self.ST['TH']),
                    Paragraph('Revenue',  self.ST['THR']),
                    Paragraph('Orders',   self.ST['THR']),
                ]]
                for p in weak:
                    rows.append([
                        Paragraph(p['name'][:40],   self.ST['TD']),
                        Paragraph(fmt(p['revenue']),self.ST['TDR']),
                        Paragraph(str(p['orders']), self.ST['TDR']),
                    ])
                cws = [110*mm, 40*mm, 30*mm]
                t   = Table(rows, colWidths=cws)
                t.setStyle(TableStyle(self.tbls._base_style(1)))
                el.append(t)

        return el

    # ── PAGE 4 — Is the business improving? ───────────────────────────────────
    def page4(self) -> List:
        el = []
        el.append(Paragraph("Is the business improving?", self.ST['HeroTitle']))
        el.append(Paragraph(
            "Profit across recent weeks — oldest on the left, this week on the right.",
            self.ST['HeroSub']))

        # Trend chart only if 2+ weeks of data — otherwise replace with table
        if self.tr.get('has_history') and self.tr.get('weeks_available', 0) >= 2:
            trend_img = self.charts.profit_trend(self.tr)
            el.append(Image(str(trend_img), width=CONTENT_W, height=85*mm))
            el.append(Spacer(1, 8))
        else:
            el.append(callout(
                "Trend chart appears from week 2 onwards. "
                "Run the pipeline again next week to see direction.",
                C['bg_dark'], self.ST))
            el.append(Spacer(1, 8))

        el.extend(section_header("WHAT THE PATTERN SAYS", self.ST))
        el.append(Paragraph(self.narr.trend_story(), self.ST['Story']))
        el.append(Spacer(1, 10))

        # Multi-week data table if available
        if self.tr.get('has_history') and self.tr.get('weeks_available', 0) >= 2:
            el.extend(section_header("WEEK-BY-WEEK SUMMARY", self.ST))
            weeks    = self.tr['weeks']
            revenues = self.tr['revenue_trend']
            profits  = self.tr['profit_trend']
            margins  = self.tr['margin_trend']
            orders   = self.tr.get('orders_trend', [0]*len(weeks))
            orders_label = 'Transactions' if self.is_retail else 'Orders'

            rows = [[
                Paragraph('Week',           self.ST['TH']),
                Paragraph('Revenue',        self.ST['THR']),
                Paragraph('Profit',         self.ST['THR']),
                Paragraph('Margin',         self.ST['THR']),
                Paragraph(orders_label,     self.ST['THR']),
            ]]
            for i, (wk, rv, pr, mg, od) in enumerate(zip(weeks, revenues, profits, margins, orders)):
                is_current = (i == len(weeks) - 1)
                p_col_row  = C['green'] if pr >= 0 else C['red']
                style_td   = 'TDB' if is_current else 'TD'
                style_tdr  = 'TDBR' if is_current else 'TDR'
                rows.append([
                    Paragraph(f"{'→ ' if is_current else ''}{wk}",         self.ST[style_td]),
                    Paragraph(fmt(rv),                                       self.ST[style_tdr]),
                    Paragraph(f"<font color='{p_col_row}'>{fmt(pr)}</font>", self.ST[style_tdr]),
                    Paragraph(f"{mg:.1f}%",                                  self.ST[style_tdr]),
                    Paragraph(str(int(od)) if od else '—',                   self.ST[style_tdr]),
                ])

            cws = [30*mm, 38*mm, 38*mm, 30*mm, 44*mm]
            t   = Table(rows, colWidths=cws)
            style = self.tbls._base_style(1)
            # Highlight current week row
            cur_row = len(rows) - 1
            style.append(('BACKGROUND', (0, cur_row), (-1, cur_row), colors.HexColor(C['blue_mid'])))
            t.setStyle(TableStyle(style))
            el.append(t)

        return el

    # ── PAGE 5 — What should I focus on? ──────────────────────────────────────
    def page5(self) -> List:
        el = []
        el.append(Paragraph("What should I focus on?", self.ST['HeroTitle']))
        el.append(Spacer(1, 6))

        status, note, question, bg = self.narr.founder_note()

        status_text_col = {
            C['red_light']:    C['red'],
            C['yellow_light']: C['yellow'],
            C['green_light']:  C['green'],
            C['blue_light']:   C['blue'],
        }.get(bg, C['text'])

        pill = Table(
            [[Paragraph(f"<font color='{status_text_col}'><b>{status}</b></font>",
                        self.ST['Story'])]],
            colWidths=[CONTENT_W])
        pill.setStyle(TableStyle([
            ('BACKGROUND',    (0,0), (-1,-1), colors.HexColor(bg)),
            ('LEFTPADDING',   (0,0), (-1,-1), 5*mm),
            ('TOPPADDING',    (0,0), (-1,-1), 3*mm),
            ('BOTTOMPADDING', (0,0), (-1,-1), 3*mm),
        ]))
        el.append(pill)
        el.append(Spacer(1, 12))

        el.append(Paragraph(note, self.ST['Story']))
        el.append(Spacer(1, 14))

        el.extend(section_header("ONE QUESTION FOR THIS WEEK", self.ST))
        el.append(Spacer(1, 4))
        el.append(Paragraph(f'"{question}"', self.ST['Question']))
        el.append(Spacer(1, 16))

        # Insights table — structured, scannable
        insights = (self.m or {}).get('insights', [])
        if insights:
            el.extend(section_header("SIGNALS FROM YOUR DATA", self.ST))
            ins_table = self.tbls.insights_table(insights)
            if ins_table:
                el.append(ins_table)
                el.append(Spacer(1, 10))

        # Next report
        week_str = (self.m or {}).get('week_ending')
        if week_str:
            try:
                wd      = datetime.strptime(week_str, '%Y-%m-%d')
                nxt     = wd + timedelta(days=7)
                next_str = nxt.strftime("%B %d, %Y")
            except Exception:
                next_str = "next week"
        else:
            next_str = "next week"

        el.append(Paragraph(f"Next report: {next_str}", self.ST['Small']))
        el.append(Spacer(1, 16))
        el.append(rule())
        el.append(Paragraph(
            f"FounderVision  ·  Confidential  ·  "
            f"For {self.client_id.replace('_',' ').title()} only",
            self.ST['Footer']))

        return el

    # ── GENERATE ──────────────────────────────────────────────────────────────
    def generate(self, out_filename: Optional[str] = None) -> str:
        if not self.m:
            raise ValueError(f"No metrics found for {self.client_id}. Run pipeline first.")

        week  = self.m.get('week_ending', datetime.now().strftime('%Y-%m-%d'))
        fname = out_filename or f"report_{self.client_id}_{week}.pdf"
        path  = self.out_dir / fname

        dressing = PageDressing(self.client_id, week, self.business_type)
        doc = SimpleDocTemplate(
            str(path), pagesize=A4,
            rightMargin=MARGIN, leftMargin=MARGIN,
            topMargin=MARGIN + 12*mm, bottomMargin=MARGIN + 8*mm,
        )

        story = []
        story.extend(self.page1()); story.append(PageBreak())
        story.extend(self.page2()); story.append(PageBreak())
        story.extend(self.page3()); story.append(PageBreak())
        story.extend(self.page4()); story.append(PageBreak())
        story.extend(self.page5())

        try:
            doc.build(story, onFirstPage=dressing.draw, onLaterPages=dressing.draw)
            print(f"Report ready: {path}")
            return str(path)
        finally:
            self.charts.cleanup()


# ── Entry point ────────────────────────────────────────────────────────────────
def generate_report(client_id: str, data_dir: str = "data") -> str:
    return Report(client_id, data_dir).generate()


if __name__ == "__main__":
    import sys
    client = sys.argv[1] if len(sys.argv) > 1 else "test_store"
    try:
        p = generate_report(client)
        print(f"Done: {p}")
    except Exception as e:
        print(f"Error: {e}")
        import traceback; traceback.print_exc()