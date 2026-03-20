"""
SWOT PDF GENERATOR - UNIVERSAL VERSION
Handles: ecommerce + retail/supermarket
Profitable/unprofitable, growing/declining, diversified/concentrated.
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.enums import TA_CENTER


class SWOTPDFGenerator:
    """
    Generates professional one-page SWOT analysis PDF.
    Adapts thresholds and language based on business type (ecom vs retail).
    """

    def __init__(self, client_id: str, data_dir: str = "data"):
        self.client_id = client_id
        self.data_dir = Path(data_dir)
        self.client_dir = self.data_dir / "clients" / client_id
        self.history_dir = self.client_dir / "history"
        self.output_dir = self.client_dir / "output"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._register_fonts()

        self.colors = {
            'strength':    colors.Color(0.2, 0.6, 0.3),
            'weakness':    colors.Color(0.9, 0.5, 0.1),
            'opportunity': colors.Color(0.2, 0.5, 0.8),
            'threat':      colors.Color(0.8, 0.2, 0.2),
            'action':      colors.Color(0.9, 0.3, 0.1),
            'text_dark':   colors.Color(0.2, 0.2, 0.2),
            'text_gray':   colors.Color(0.4, 0.4, 0.4),
        }
        self.currency = "Rs"

    def _register_fonts(self):
        try:
            font_path = Path("fonts")
            if (font_path / "Inter-Regular.ttf").exists():
                pdfmetrics.registerFont(TTFont('Inter',      str(font_path / "Inter-Regular.ttf")))
                pdfmetrics.registerFont(TTFont('Inter-Bold', str(font_path / "Inter-Bold.ttf")))
                self.font_regular = 'Inter'
                self.font_bold    = 'Inter-Bold'
            else:
                self.font_regular = 'Helvetica'
                self.font_bold    = 'Helvetica-Bold'
        except Exception:
            self.font_regular = 'Helvetica'
            self.font_bold    = 'Helvetica-Bold'

    def load_metrics(self) -> Optional[Dict]:
        metrics_file = self.history_dir / "current_week.json"
        if not metrics_file.exists():
            return None
        try:
            with open(metrics_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading metrics: {e}")
            return None

    # ══════════════════════════════════════════════════════════════════════════
    # DYNAMIC THRESHOLDS — adapts per business type and size
    # ══════════════════════════════════════════════════════════════════════════

    def _calculate_dynamic_thresholds(self, metrics: Dict) -> Dict:
        revenue       = metrics.get('revenue', 0)
        profit_margin = metrics.get('profit_margin', 0)
        business_type = metrics.get('business_type', 'ecommerce')

        # Size buckets
        if revenue < 20000:
            size = 'micro'
        elif revenue < 100000:
            size = 'small'
        else:
            size = 'growing'

        if business_type == 'retail':
            # Retail: lower basket values are normal, tighter margins
            basket_thresholds = {
                'micro':   {'low': 150,  'good': 300,  'excellent': 500},
                'small':   {'low': 300,  'good': 600,  'excellent': 1000},
                'growing': {'low': 500,  'good': 1000, 'excellent': 2000},
            }
            aov_thresholds = basket_thresholds[size]
            # Retail margin benchmarks (gross margin is different from net)
            margin_thresholds = {'critical': 0, 'weak': 8, 'healthy': 18, 'excellent': 28}
            # Retail doesn't rely on digital ads — low ad spend is normal
            ad_thresholds = {'low': 2, 'optimal': 8, 'high': 15, 'critical': 20}
        else:
            # Ecommerce: higher AOV expectations, more ad-dependent
            ecom_aov = {
                'micro':   {'low': 500,  'good': 1000, 'excellent': 1500},
                'small':   {'low': 800,  'good': 1500, 'excellent': 2500},
                'growing': {'low': 1000, 'good': 2000, 'excellent': 3500},
            }
            aov_thresholds    = ecom_aov[size]
            margin_thresholds = {'critical': 0, 'weak': 10, 'healthy': 20, 'excellent': 30}
            if profit_margin < 10:
                ad_thresholds = {'low': 10, 'optimal': 15, 'high': 20, 'critical': 25}
            else:
                ad_thresholds = {'low': 5,  'optimal': 15, 'high': 25, 'critical': 35}

        return {
            'size':   size,
            'aov':    aov_thresholds,
            'margin': margin_thresholds,
            'ad_spend': ad_thresholds,
        }

    # ══════════════════════════════════════════════════════════════════════════
    # SWOT CLASSIFICATION — ecom path + retail path
    # ══════════════════════════════════════════════════════════════════════════

    def classify_swot(self, metrics: Dict) -> Dict[str, List[Dict]]:
        business_type = metrics.get('business_type', 'ecommerce')
        if business_type == 'retail':
            return self._classify_swot_retail(metrics)
        else:
            return self._classify_swot_ecommerce(metrics)

    # ── ECOMMERCE SWOT (original logic, unchanged) ─────────────────────────

    def _classify_swot_ecommerce(self, metrics: Dict) -> Dict[str, List[Dict]]:
        swot = {'strengths': [], 'weaknesses': [], 'opportunities': [], 'threats': []}
        th = self._calculate_dynamic_thresholds(metrics)

        revenue          = metrics.get('revenue', 0)
        profit           = metrics.get('profit', 0)
        profit_margin    = metrics.get('profit_margin', 0)
        aov              = metrics.get('avg_order_value', 0)
        orders           = metrics.get('orders', 0)
        product_metrics  = metrics.get('product_metrics', {})
        expense_breakdown = metrics.get('expense_breakdown', {})

        ad_spend  = expense_breakdown.get('advertising', 0)
        ad_ratio  = (ad_spend / revenue * 100) if revenue > 0 else 0
        returns      = metrics.get('returns', 0)
        gross_sales  = metrics.get('gross_sales', 1)
        return_rate  = (returns / gross_sales * 100) if gross_sales > 0 else 0
        hero_products = product_metrics.get('hero_products', [])
        concentration = product_metrics.get('revenue_concentration', 0)
        uncategorized = expense_breakdown.get('uncategorized_pct', 0)

        # ── STRENGTHS ──
        if profit_margin >= th['margin']['excellent']:
            swot['strengths'].append({'title': 'Excellent Profitability',    'metric': f'{profit_margin:.1f}% margin',           'context': f'{self.currency}{profit:,.0f} weekly profit - reinvest ready'})
        elif profit_margin >= th['margin']['healthy']:
            swot['strengths'].append({'title': 'Healthy Margins',            'metric': f'{profit_margin:.1f}% margin',           'context': 'Sustainable business model'})
        elif profit > 0 and profit_margin >= th['margin']['weak']:
            swot['strengths'].append({'title': 'Profitable Operations',      'metric': f'{self.currency}{profit:,.0f} weekly profit', 'context': 'Positive cash flow, room to optimize'})

        if revenue >= 100000:
            swot['strengths'].append({'title': 'Strong Revenue Scale',       'metric': f'{self.currency}{revenue/1000:.0f}K weekly', 'context': 'Proven market demand'})
        elif revenue >= 50000:
            swot['strengths'].append({'title': 'Solid Revenue Base',         'metric': f'{self.currency}{revenue:,.0f} weekly',      'context': 'Established sales velocity'})

        if orders >= 20:
            swot['strengths'].append({'title': 'High Transaction Volume',    'metric': f'{orders} orders/week',                  'context': 'Strong customer acquisition'})
        elif orders >= 10:
            swot['strengths'].append({'title': 'Consistent Order Flow',      'metric': f'{orders} orders/week',                  'context': 'Regular customer demand'})

        if aov >= th['aov']['excellent']:
            swot['strengths'].append({'title': 'Premium Pricing Power',      'metric': f'{self.currency}{aov:,.0f} AOV',         'context': f'Above {self.currency}{th["aov"]["excellent"]:,.0f} threshold'})
        elif aov >= th['aov']['good']:
            swot['strengths'].append({'title': 'Strong Order Values',        'metric': f'{self.currency}{aov:,.0f} AOV',         'context': 'Healthy customer spend'})

        if len(hero_products) >= 2:
            swot['strengths'].append({'title': 'Diversified Revenue',        'metric': f'{len(hero_products)} strong products',  'context': 'No single point of failure'})
        elif product_metrics.get('product_count', 0) >= 5:
            swot['strengths'].append({'title': 'Broad Product Range',        'metric': f'{product_metrics["product_count"]} SKUs', 'context': 'Multiple customer options'})

        if ad_ratio < th['ad_spend']['low'] and revenue > 30000:
            swot['strengths'].append({'title': 'Organic Growth Engine',      'metric': f'{ad_ratio:.1f}% ad spend',              'context': 'Low customer acquisition cost'})

        if uncategorized < 10:
            swot['strengths'].append({'title': 'Clean Financial Data',       'metric': f'{uncategorized:.0f}% uncategorized',    'context': 'Accurate cost tracking'})

        # ── WEAKNESSES ──
        if profit_margin < th['margin']['critical']:
            swot['weaknesses'].append({'title': 'Priority: Profitability Risk',   'metric': f'{profit_margin:.1f}% margin',     'context': f'{self.currency}{abs(profit):,.0f} weekly loss - immediate fix required'})
        elif profit_margin < th['margin']['weak']:
            swot['weaknesses'].append({'title': 'Low Profit Margin',              'metric': f'{profit_margin:.1f}% margin',     'context': f'Below {th["margin"]["weak"]}% - pricing review needed'})

        if concentration > 70:
            hero = hero_products[0] if hero_products else {}
            swot['weaknesses'].append({'title': 'Extreme Product Dependency',     'metric': f'{concentration:.0f}% from top product', 'context': f'{hero.get("name","One SKU")[:20]}... drives most revenue'})
        elif concentration > 50:
            swot['weaknesses'].append({'title': 'Product Concentration Risk',     'metric': f'{concentration:.0f}% from top product', 'context': 'Diversify to reduce dependency'})

        if aov < th['aov']['low'] and orders > 5:
            swot['weaknesses'].append({'title': 'Low Order Values',               'metric': f'{self.currency}{aov:,.0f} AOV',   'context': f'Below {self.currency}{th["aov"]["low"]:,.0f} - bundle opportunity'})

        if metrics.get('is_partial_week', False):
            swot['weaknesses'].append({'title': 'Incomplete Data Capture',        'metric': f'{orders} orders only',            'context': 'Upload complete week for accurate analysis'})

        if uncategorized > 30:
            swot['weaknesses'].append({'title': 'Poor Expense Tracking',          'metric': f'{uncategorized:.0f}% uncategorized', 'context': 'Categorize expenses for cost control'})

        if orders < 3 and revenue < 10000:
            swot['weaknesses'].append({'title': 'Low Transaction Volume',         'metric': f'{orders} orders/week',            'context': 'Scale marketing or improve conversion'})

        # ── OPPORTUNITIES ──
        if ad_ratio < th['ad_spend']['optimal'] and revenue > 30000 and profit_margin > 15:
            headroom = th['ad_spend']['optimal'] - ad_ratio
            swot['opportunities'].append({'title': 'Scale Paid Acquisition',      'metric': f'{ad_ratio:.1f}% spend (room for +{headroom:.0f}%)', 'context': 'Test 20% budget increase on hero product'})

        weak_products = product_metrics.get('weak_products', [])
        if len(weak_products) >= 2:
            swot['opportunities'].append({'title': 'Revive Underperformers',      'metric': f'{len(weak_products)} weak SKUs',  'context': 'Bundle with hero products or discontinue'})

        if aov < th['aov']['good'] and orders >= 5:
            gap = th['aov']['good'] - aov
            swot['opportunities'].append({'title': 'Increase Order Values',       'metric': f'Gap of {self.currency}{gap:,.0f} to target', 'context': 'Add bundles, free shipping threshold, upsells'})

        if 0 < profit_margin < 20 and revenue > 20000:
            potential = min(20 - profit_margin, 5)
            swot['opportunities'].append({'title': 'Optimize Unit Economics',     'metric': f'Potential +{potential:.1f}% margin', 'context': 'Reduce returns, negotiate supplier costs'})

        if concentration > 50 and len(hero_products) == 1:
            swot['opportunities'].append({'title': 'Develop 2nd Hero Product',   'metric': 'Single product dependency',         'context': 'Launch variant of top seller to reduce risk'})

        # ── THREATS ──
        if ad_ratio > th['ad_spend']['critical']:
            swot['threats'].append({'title': 'Priority: Ad Spend Too High',       'metric': f'{ad_ratio:.1f}% of revenue',      'context': 'Spend may be unsustainable. Review campaign efficiency.'})
        elif ad_ratio > th['ad_spend']['high']:
            swot['threats'].append({'title': 'High Acquisition Costs',            'metric': f'{ad_ratio:.1f}% of revenue',      'context': 'Optimize campaigns or reduce spend'})

        if return_rate > 20:
            swot['threats'].append({'title': 'High Return Rate',                  'metric': f'{return_rate:.1f}% of orders',    'context': 'Quality issue or wrong expectations - fix immediately'})
        elif return_rate > 10:
            swot['threats'].append({'title': 'Elevated Returns',                  'metric': f'{return_rate:.1f}% of orders',    'context': 'Review product descriptions and QC'})

        platform_fees  = expense_breakdown.get('categories', {}).get('platform_fees', 0)
        platform_ratio = (platform_fees / revenue * 100) if revenue > 0 else 0
        if platform_ratio > 25:
            swot['threats'].append({'title': 'Platform Dependency Risk',          'metric': f'{platform_ratio:.1f}% to platforms', 'context': 'Build direct channel to reduce commission burden'})

        if profit < -5000:
            swot['threats'].append({'title': 'Rapid Cash Burn',                   'metric': f'{self.currency}{abs(profit):,.0f} weekly loss', 'context': 'Runway limited - emergency cost cut needed'})

        self._apply_fallbacks(swot, metrics)
        return swot

    # ── RETAIL SWOT ────────────────────────────────────────────────────────

    def _classify_swot_retail(self, metrics: Dict) -> Dict[str, List[Dict]]:
        swot = {'strengths': [], 'weaknesses': [], 'opportunities': [], 'threats': []}
        th   = self._calculate_dynamic_thresholds(metrics)

        revenue          = metrics.get('revenue', 0)
        profit           = metrics.get('profit', 0)
        profit_margin    = metrics.get('profit_margin', 0)
        transactions     = metrics.get('transactions', 0)
        avg_basket       = metrics.get('avg_basket_value', 0)
        expense_breakdown = metrics.get('expense_breakdown', {})
        retail           = metrics.get('retail_metrics', {})

        returns     = metrics.get('returns', 0)
        gross_sales = metrics.get('gross_sales', 1)
        return_rate = (returns / gross_sales * 100) if gross_sales > 0 else 0
        uncategorized = expense_breakdown.get('uncategorized_pct', 0)

        top_by_revenue   = retail.get('top_by_revenue', [])
        concentration    = retail.get('revenue_concentration', 0)
        slow_movers      = retail.get('slow_movers', [])
        dead_inventory   = retail.get('dead_inventory', [])
        stockout_risks   = retail.get('stockout_risks', [])
        product_count    = retail.get('product_count', 0)
        category_count   = len(retail.get('revenue_by_category', {}))
        gross_margin_pct = retail.get('gross_margin_pct')
        peak_day         = retail.get('peak_sales_day')
        inventory_turn   = retail.get('inventory_turnover')
        units_sold       = retail.get('total_units_sold')
        avg_items        = retail.get('avg_items_per_basket')

        # ── STRENGTHS ──

        # Profitability
        if profit_margin >= th['margin']['excellent']:
            swot['strengths'].append({'title': 'Strong Store Profitability',    'metric': f'{profit_margin:.1f}% margin',               'context': f'{self.currency}{profit:,.0f} weekly profit'})
        elif profit_margin >= th['margin']['healthy']:
            swot['strengths'].append({'title': 'Healthy Margins',               'metric': f'{profit_margin:.1f}% margin',               'context': 'Well-managed cost structure'})
        elif profit > 0 and profit_margin >= th['margin']['weak']:
            swot['strengths'].append({'title': 'Profitable Operations',         'metric': f'{self.currency}{profit:,.0f} weekly profit', 'context': 'Positive cash flow'})

        # Revenue scale
        if revenue >= 100000:
            swot['strengths'].append({'title': 'Strong Weekly Revenue',         'metric': f'{self.currency}{revenue/1000:.0f}K/week',    'context': 'High footfall and sales volume'})
        elif revenue >= 50000:
            swot['strengths'].append({'title': 'Solid Weekly Revenue',          'metric': f'{self.currency}{revenue:,.0f}/week',         'context': 'Consistent customer demand'})

        # Transaction volume
        if transactions >= 50:
            swot['strengths'].append({'title': 'High Customer Footfall',        'metric': f'{transactions} transactions/week',           'context': 'Strong store traffic'})
        elif transactions >= 20:
            swot['strengths'].append({'title': 'Consistent Footfall',           'metric': f'{transactions} transactions/week',           'context': 'Regular customer base'})

        # Basket size
        if avg_basket >= th['aov']['excellent']:
            swot['strengths'].append({'title': 'High Basket Value',             'metric': f'{self.currency}{avg_basket:,.0f} avg basket', 'context': 'Customers spending well per visit'})
        elif avg_basket >= th['aov']['good']:
            swot['strengths'].append({'title': 'Healthy Basket Size',           'metric': f'{self.currency}{avg_basket:,.0f} avg basket', 'context': 'Good per-visit spend'})

        # Category diversity
        if category_count >= 6:
            swot['strengths'].append({'title': 'Wide Category Range',           'metric': f'{category_count} categories',               'context': 'One-stop shop appeal for customers'})
        elif category_count >= 3:
            swot['strengths'].append({'title': 'Diverse Product Mix',           'metric': f'{category_count} categories, {product_count} SKUs', 'context': 'Multiple revenue streams'})

        # Gross margin (if available)
        if gross_margin_pct is not None and gross_margin_pct >= 25:
            swot['strengths'].append({'title': 'Strong Gross Margin',           'metric': f'{gross_margin_pct:.1f}% gross margin',      'context': 'Good buying vs selling price spread'})

        # Inventory turnover (if available)
        if inventory_turn is not None and inventory_turn >= 3:
            swot['strengths'].append({'title': 'Good Inventory Movement',       'metric': f'{inventory_turn:.1f}x turnover',            'context': 'Stock converting to sales efficiently'})

        # Peak day awareness
        if peak_day:
            swot['strengths'].append({'title': f'{peak_day} is Peak Day',       'metric': 'Sales pattern identified',                   'context': f'Staff and stock up on {peak_day}s for best results'})

        # Clean data
        if uncategorized < 10:
            swot['strengths'].append({'title': 'Clean Expense Records',         'metric': f'{uncategorized:.0f}% uncategorized',        'context': 'Reliable cost visibility'})

        # ── WEAKNESSES ──

        # Profitability
        if profit_margin < th['margin']['critical']:
            swot['weaknesses'].append({'title': 'Priority: Store Losing Money', 'metric': f'{profit_margin:.1f}% margin',               'context': f'{self.currency}{abs(profit):,.0f} weekly loss — urgent review needed'})
        elif profit_margin < th['margin']['weak']:
            swot['weaknesses'].append({'title': 'Thin Profit Margin',           'metric': f'{profit_margin:.1f}% margin',               'context': f'Below {th["margin"]["weak"]}% — review pricing or supplier costs'})

        # Dead inventory
        if len(dead_inventory) >= 3:
            swot['weaknesses'].append({'title': 'Significant Dead Inventory',   'metric': f'{len(dead_inventory)} products not selling', 'context': 'Cash tied up in unsold stock'})
        elif len(dead_inventory) > 0:
            swot['weaknesses'].append({'title': 'Dead Inventory Present',       'metric': f'{len(dead_inventory)} zero-sales products',  'context': 'Review shelf space allocation'})

        # Slow movers
        if len(slow_movers) >= 5:
            swot['weaknesses'].append({'title': 'Many Slow-Moving SKUs',        'metric': f'{len(slow_movers)} underperforming products', 'context': 'Review pricing or placement on these items'})

        # Low basket value
        if avg_basket < th['aov']['low'] and transactions > 5:
            swot['weaknesses'].append({'title': 'Low Basket Value',             'metric': f'{self.currency}{avg_basket:,.0f} avg basket', 'context': f'Below {self.currency}{th["aov"]["low"]:,.0f} — cross-sell opportunity'})

        # Product concentration
        if concentration > 60:
            top = top_by_revenue[0]['name'][:25] if top_by_revenue else 'Top product'
            swot['weaknesses'].append({'title': 'Revenue Concentration Risk',   'metric': f'{concentration:.0f}% from one product',     'context': f'{top}... carries too much weight'})

        # Low gross margin (if available)
        if gross_margin_pct is not None and gross_margin_pct < 15:
            swot['weaknesses'].append({'title': 'Low Gross Margin',             'metric': f'{gross_margin_pct:.1f}% gross margin',      'context': 'Buying costs are high relative to selling price'})

        # Partial week
        if metrics.get('is_partial_week', False):
            swot['weaknesses'].append({'title': 'Incomplete Week Data',         'metric': f'{transactions} transactions only',          'context': 'Upload full week for accurate analysis'})

        # Poor expense tracking
        if uncategorized > 30:
            swot['weaknesses'].append({'title': 'Poor Expense Tracking',        'metric': f'{uncategorized:.0f}% uncategorized',        'context': 'Categorize expenses for cost control'})

        # ── OPPORTUNITIES ──

        # Stockout = fastest win for retail
        if stockout_risks:
            names = ', '.join(r['name'][:15] for r in stockout_risks[:2])
            swot['opportunities'].append({'title': 'Restock Before Stockout',   'metric': f'{len(stockout_risks)} products at risk',    'context': f'{names}... running low — reorder now to avoid lost sales'})

        # Dead inventory clearance
        if dead_inventory:
            swot['opportunities'].append({'title': 'Clear Dead Stock',          'metric': f'{len(dead_inventory)} stagnant products',   'context': 'Discount or bundle to recover cash from idle inventory'})

        # Basket value improvement
        if avg_basket < th['aov']['good'] and transactions >= 5:
            gap = th['aov']['good'] - avg_basket
            swot['opportunities'].append({'title': 'Grow Basket Size',          'metric': f'Gap of {self.currency}{gap:,.0f} to target', 'context': 'Try cross-merchandising or combo deals near checkout'})

        # Margin expansion
        if 0 < profit_margin < 18 and revenue > 20000:
            potential = min(18 - profit_margin, 5)
            swot['opportunities'].append({'title': 'Margin Improvement Room',   'metric': f'Potential +{potential:.1f}%',               'context': 'Renegotiate supplier terms or adjust pricing on fast movers'})

        # Leverage peak day
        if peak_day and profit_margin > 0:
            swot['opportunities'].append({'title': f'Maximise {peak_day} Sales', 'metric': 'Peak day identified',                      'context': f'Run deals or promotions specifically on {peak_day}s'})

        # Category expansion (if narrow)
        if category_count < 4 and revenue > 30000:
            swot['opportunities'].append({'title': 'Expand Category Range',     'metric': f'Only {category_count} categories',         'context': 'Adding more categories increases basket size and footfall'})

        # ── THREATS ──

        # Stockout = lost sales risk
        if stockout_risks:
            swot['threats'].append({'title': 'Stockout Risk — Lost Sales',      'metric': f'{len(stockout_risks)} products nearly out', 'context': 'Running out of fast movers directly costs revenue'})

        # Returns (unusual for retail but handle it)
        if return_rate > 10:
            swot['threats'].append({'title': 'Elevated Returns',                'metric': f'{return_rate:.1f}% return rate',            'context': 'Review product quality or customer expectations'})

        # Cash burn
        if profit < -5000:
            swot['threats'].append({'title': 'Rapid Cash Burn',                 'metric': f'{self.currency}{abs(profit):,.0f} weekly loss', 'context': 'High expense load — review fixed costs vs revenue'})
        elif profit < 0:
            swot['threats'].append({'title': 'Operating at a Loss',             'metric': f'{self.currency}{abs(profit):,.0f} weekly loss', 'context': 'Costs exceeding revenue — needs attention'})

        # High inventory spend relative to revenue
        cogs = expense_breakdown.get('cogs', 0)
        staff = expense_breakdown.get('staff', 0)
        total_exp = expense_breakdown.get('total', 0)
        if total_exp > 0 and revenue > 0:
            cogs_ratio  = (cogs / revenue * 100)
            staff_ratio = (staff / revenue * 100)
            if cogs_ratio > 70:
                swot['threats'].append({'title': 'High Inventory Cost Ratio',   'metric': f'{cogs_ratio:.0f}% of revenue on stock',    'context': 'Buying more than selling — reduce order quantities'})
            if staff_ratio > 35:
                swot['threats'].append({'title': 'High Staff Cost Ratio',       'metric': f'{staff_ratio:.0f}% of revenue on staff',   'context': 'Staffing costs eating into margin — review scheduling'})

        # Wastage / shrinkage (retail-specific)
        wastage = expense_breakdown.get('categories', {}).get('wastage', 0)
        shrinkage = expense_breakdown.get('categories', {}).get('shrinkage', 0)
        wastage_total = wastage + shrinkage
        if wastage_total > 0 and revenue > 0:
            wastage_ratio = (wastage_total / revenue * 100)
            if wastage_ratio > 5:
                swot['threats'].append({'title': 'Wastage / Shrinkage Loss',    'metric': f'{self.currency}{wastage_total:,.0f} ({wastage_ratio:.1f}%)', 'context': 'Perishable waste or theft — review storage and processes'})

        self._apply_fallbacks(swot, metrics, business_type='retail')
        return swot

    # ── SHARED FALLBACKS ───────────────────────────────────────────────────

    def _apply_fallbacks(self, swot: Dict, metrics: Dict, business_type: str = 'ecommerce'):
        """Guarantee every quadrant has at least one item."""
        profit_margin = metrics.get('profit_margin', 0)
        transactions  = metrics.get('transactions', metrics.get('orders', 0))

        if not swot['strengths']:
            if transactions > 0:
                label = 'transactions' if business_type == 'retail' else 'orders'
                swot['strengths'].append({'title': 'Active Sales',              'metric': f'{transactions} {label} this week',  'context': 'Business is transacting — optimize from here'})
            else:
                swot['strengths'].append({'title': 'Data Connected',            'metric': 'Pipeline operational',              'context': 'Upload complete week for full analysis'})

        if not swot['opportunities']:
            if len(swot['threats']) > 0:
                swot['opportunities'].append({'title': 'Turnaround Potential',  'metric': 'Issues identified',                 'context': 'Fixing key threats can unlock profitability'})
            elif profit_margin > 0:
                swot['opportunities'].append({'title': 'Stability to Scale',    'metric': 'Profitable baseline',               'context': 'Test incremental improvements from solid base'})
            else:
                swot['opportunities'].append({'title': 'Profit Recovery',       'metric': 'Loss identified',                   'context': 'Cost optimization can restore profitability'})

        if not swot['weaknesses']:
            swot['weaknesses'].append({'title': 'No Major Issues Detected',     'metric': 'All key metrics healthy',           'context': 'Keep monitoring weekly for early signals'})

        if not swot['threats']:
            swot['threats'].append({'title': 'No Immediate Threats',            'metric': 'Risk profile stable',               'context': 'Maintain current discipline and track trends'})

    # ══════════════════════════════════════════════════════════════════════════
    # TOP ACTION — adapts language per business type
    # ══════════════════════════════════════════════════════════════════════════

    def get_top_action(self, swot: Dict, metrics: Dict) -> Dict:
        business_type = metrics.get('business_type', 'ecommerce')
        profit        = metrics.get('profit', 0)
        profit_margin = metrics.get('profit_margin', 0)
        retail        = metrics.get('retail_metrics', {})

        if business_type == 'retail':
            return self._get_top_action_retail(swot, metrics, retail)
        else:
            return self._get_top_action_ecommerce(swot, metrics)

    def _get_top_action_ecommerce(self, swot: Dict, metrics: Dict) -> Dict:
        profit_margin    = metrics.get('profit_margin', 0)
        profit           = metrics.get('profit', 0)
        expense_breakdown = metrics.get('expense_breakdown', {})

        critical_threats = [t for t in swot['threats'] if 'Priority' in t['title'] or 'Critical' in t['title']]
        if critical_threats:
            threat = critical_threats[0]
            if 'Ad Spend' in threat['title']:
                return {'category': 'URGENT', 'title': 'Review Ad Efficiency',
                        'action': 'Acquisition cost is disproportionately high. Pause underperforming campaigns and shift budget to best-performing channels.',
                        'color': self.colors['threat']}
            if 'Return' in threat['title']:
                return {'category': 'URGENT', 'title': 'Investigate Return Drivers',
                        'action': 'Return rate is elevated. Review product clarity, sizing guides, and fulfilment quality.',
                        'color': self.colors['threat']}
            if 'Cash Burn' in threat['title']:
                return {'category': 'URGENT', 'title': 'Stabilise Cost Structure',
                        'action': 'Cash burn is unsustainable. Evaluate non-essential spend and prioritise high-ROI operations.',
                        'color': self.colors['threat']}

        if profit_margin < 0:
            return {'category': 'FIX', 'title': 'Profitability Recovery',
                    'action': 'Revenue is not covering costs. Review pricing, reduce returns, and audit the biggest expense categories first.',
                    'color': self.colors['weakness']}
        elif profit_margin < 10:
            return {'category': 'FIX', 'title': 'Margin Optimisation',
                    'action': 'Margins are tight. Consider supplier renegotiation, reducing returns, or testing a small price increase on top products.',
                    'color': self.colors['weakness']}

        if any('Concentration' in w['title'] for w in swot['weaknesses']):
            return {'category': 'FIX', 'title': 'Reduce Revenue Concentration',
                    'action': 'Heavy reliance on one product is a risk. Start testing or promoting a secondary product to build a more resilient revenue base.',
                    'color': self.colors['weakness']}

        if swot['opportunities']:
            opp = swot['opportunities'][0]
            if 'Scale' in opp['title']:
                return {'category': 'GROW', 'title': 'Test Acquisition Scaling',
                        'action': 'Margins are healthy enough to test more ad spend. Try a controlled 20% budget increase on your best-performing campaign.',
                        'color': self.colors['opportunity']}
            if 'AOV' in opp['title'] or 'Order Values' in opp['title']:
                return {'category': 'GROW', 'title': 'Grow Average Order Value',
                        'action': 'There is room to increase what customers spend per order. Try bundles, upsells, or a free shipping threshold.',
                        'color': self.colors['opportunity']}

        return {'category': 'MAINTAIN', 'title': 'Steady Operations',
                'action': 'Business is healthy. Focus on retention and small incremental improvements rather than big changes.',
                'color': self.colors['strength']}

    def _get_top_action_retail(self, swot: Dict, metrics: Dict, retail: Dict) -> Dict:
        profit_margin  = metrics.get('profit_margin', 0)
        profit         = metrics.get('profit', 0)
        stockout_risks = retail.get('stockout_risks', [])
        dead_inventory = retail.get('dead_inventory', [])
        slow_movers    = retail.get('slow_movers', [])

        # Stockout = immediate revenue at risk
        if stockout_risks:
            names = ', '.join(r['name'][:20] for r in stockout_risks[:2])
            return {'category': 'URGENT', 'title': 'Restock Fast Movers Now',
                    'action': f'{names}... are running low. Place a reorder today — stocking out on top sellers directly cuts weekly revenue.',
                    'color': self.colors['threat']}

        # Losing money
        if profit_margin < 0:
            return {'category': 'URGENT', 'title': 'Cost Structure Review',
                    'action': 'Store is spending more than it earns. Start with the biggest expense category and check if inventory orders match actual sales velocity.',
                    'color': self.colors['threat']}

        # Dead inventory = cash stuck on shelves
        if len(dead_inventory) >= 3:
            return {'category': 'FIX', 'title': 'Free Up Dead Stock Capital',
                    'action': f'{len(dead_inventory)} products have had zero sales. Run a clearance promotion or bundle them with fast movers to recover the cash.',
                    'color': self.colors['weakness']}

        # Thin margins
        if 0 < profit_margin < 8:
            return {'category': 'FIX', 'title': 'Improve Margin on Key SKUs',
                    'action': 'Margins are thin. Review supplier pricing on your top 5 products — even a small cost reduction there has an outsized impact.',
                    'color': self.colors['weakness']}

        # Slow movers piling up
        if len(slow_movers) >= 5:
            return {'category': 'FIX', 'title': 'Address Slow-Moving Inventory',
                    'action': f'{len(slow_movers)} SKUs are barely moving. Try repositioning them near high-traffic areas, running combo deals, or reducing order quantities.',
                    'color': self.colors['weakness']}

        # Basket value opportunity
        avg_basket = metrics.get('avg_basket_value', 0)
        if avg_basket > 0 and avg_basket < 500:
            return {'category': 'GROW', 'title': 'Increase Basket Value',
                    'action': 'Customers are spending below potential per visit. Try placing complementary products together and testing a small combo deal near checkout.',
                    'color': self.colors['opportunity']}

        # All good
        return {'category': 'MAINTAIN', 'title': 'Steady Store Operations',
                'action': 'Store metrics are healthy. Focus on keeping shelves stocked, maintaining peak-day readiness, and tracking trends week on week.',
                'color': self.colors['strength']}

    # ══════════════════════════════════════════════════════════════════════════
    # PDF GENERATION
    # ══════════════════════════════════════════════════════════════════════════

    def create_pdf(self, output_filename: Optional[str] = None) -> str:
        metrics = self.load_metrics()
        if not metrics:
            raise ValueError(f"No metrics found for {self.client_id}. Run pipeline first.")

        swot   = self.classify_swot(metrics)
        action = self.get_top_action(swot, metrics)

        if not output_filename:
            week_ending     = metrics.get('week_ending', datetime.now().strftime('%Y-%m-%d'))
            output_filename = f"SWOT_{self.client_id}_{week_ending}.pdf"

        output_path = self.output_dir / output_filename
        doc = SimpleDocTemplate(
            str(output_path), pagesize=A4,
            rightMargin=15*mm, leftMargin=15*mm,
            topMargin=15*mm,   bottomMargin=15*mm
        )

        story = []
        story.extend(self._build_header(metrics))
        story.append(self._build_swot_table(swot))
        story.append(Spacer(1, 5*mm))
        story.append(self._build_action_box(action))
        story.append(self._build_footer(metrics))
        doc.build(story)

        print(f"✅ SWOT PDF: {output_path}")
        return str(output_path)

    def _build_header(self, metrics: Dict) -> List:
        elements = []
        logo_path = Path("logo.png")
        if logo_path.exists():
            try:
                elements.append(Image(str(logo_path), width=50*mm, height=50*mm))
                elements.append(Spacer(1, 2*mm))
            except Exception:
                pass

        title_style = ParagraphStyle('Title', fontName=self.font_bold, fontSize=24,
                                     textColor=self.colors['text_dark'], spaceAfter=8*mm)

        # Adapt title label per business type
        business_type = metrics.get('business_type', 'ecommerce')
        title_label   = "Weekly Store SWOT" if business_type == 'retail' else "Weekly Business SWOT"
        elements.append(Paragraph(title_label, title_style))

        week_ending = metrics.get('week_ending', 'Current Week')
        revenue     = metrics.get('revenue', 0)
        profit      = metrics.get('profit', 0)
        margin      = metrics.get('profit_margin', 0)

        if profit >= 0:
            profit_text  = f'Profit: {self.currency}{profit:,.0f} ({margin:.1f}%)'
            profit_color = self.colors['strength'].hexval()
        else:
            profit_text  = f'Loss: {self.currency}{abs(profit):,.0f} ({abs(margin):.1f}%)'
            profit_color = self.colors['threat'].hexval()

        subtitle = (f'Week of {week_ending}&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;'
                    f'Revenue: {self.currency}{revenue:,.0f}&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;'
                    f'<font color="{profit_color}"><b>{profit_text}</b></font>')

        sub_style = ParagraphStyle('Subtitle', fontName=self.font_regular, fontSize=11,
                                   textColor=self.colors['text_gray'], spaceAfter=10*mm)
        elements.append(Paragraph(subtitle, sub_style))
        return elements

    def _build_swot_table(self, swot: Dict) -> Table:
        def build_cell(title: str, items: List[Dict], color) -> str:
            if not items:
                return f'<font color="#aaaaaa"><i>No {title.lower()}</i></font>'
            content = f'<font color="{color.hexval()}" size="11"><b>{title}</b></font><br/><br/>'
            for item in items[:2]:
                content += f'<font color="#333333" size="10"><b>• {item["title"]}</b></font><br/>'
                content += f'<font color="#666666" size="9">{item["metric"]}</font><br/>'
                content += f'<font color="#888888" size="8"><i>{item["context"]}</i></font><br/><br/>'
            return content

        data = [
            [
                Paragraph(build_cell('STRENGTHS',    swot['strengths'][:2],    self.colors['strength']),    self._cell_style()),
                Paragraph(build_cell('WEAKNESSES',   swot['weaknesses'][:2],   self.colors['weakness']),    self._cell_style()),
            ],
            [
                Paragraph(build_cell('OPPORTUNITIES', swot['opportunities'][:2], self.colors['opportunity']), self._cell_style()),
                Paragraph(build_cell('THREATS',       swot['threats'][:2],       self.colors['threat']),      self._cell_style()),
            ]
        ]

        table = Table(data, colWidths=[87*mm, 87*mm], rowHeights=[68*mm, 68*mm])
        table.setStyle(TableStyle([
            ('GRID',       (0, 0), (-1, -1), 1, colors.Color(0.85, 0.85, 0.85)),
            ('BOX',        (0, 0), (-1, -1), 2, colors.Color(0.7,  0.7,  0.7)),
            ('BACKGROUND', (0, 0), (0, 0),   colors.Color(0.92, 0.98, 0.92)),
            ('BACKGROUND', (1, 0), (1, 0),   colors.Color(1,    0.96, 0.92)),
            ('BACKGROUND', (0, 1), (0, 1),   colors.Color(0.92, 0.96, 1)),
            ('BACKGROUND', (1, 1), (1, 1),   colors.Color(1,    0.92, 0.92)),
            ('LEFTPADDING',   (0, 0), (-1, -1), 4*mm),
            ('RIGHTPADDING',  (0, 0), (-1, -1), 4*mm),
            ('TOPPADDING',    (0, 0), (-1, -1), 4*mm),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4*mm),
            ('VALIGN',     (0, 0), (-1, -1), 'TOP'),
        ]))
        return table

    def _cell_style(self):
        return ParagraphStyle('Cell', fontName=self.font_regular, fontSize=9,
                              leading=13, textColor=self.colors['text_dark'])

    def _build_action_box(self, action: Dict) -> Table:
        content = (f'<font color="white" size="12"><b>⚡ {action["category"]} ACTION THIS WEEK</b></font><br/><br/>'
                   f'<font color="white" size="11"><b>{action["title"]}</b></font><br/>'
                   f'<font color="white" size="10">{action["action"]}</font>')

        data  = [[Paragraph(content, self._action_style())]]
        table = Table(data, colWidths=[180*mm], rowHeights=[32*mm])
        table.setStyle(TableStyle([
            ('BACKGROUND',    (0, 0), (-1, -1), action['color']),
            ('LEFTPADDING',   (0, 0), (-1, -1), 5*mm),
            ('RIGHTPADDING',  (0, 0), (-1, -1), 5*mm),
            ('TOPPADDING',    (0, 0), (-1, -1), 4*mm),
            ('VALIGN',        (0, 0), (-1, -1), 'TOP'),
        ]))
        return table

    def _action_style(self):
        return ParagraphStyle('Action', fontName=self.font_regular, fontSize=10,
                              leading=14, textColor=colors.white)

    def _build_footer(self, metrics: Dict) -> Paragraph:
        timestamp     = datetime.now().strftime('%b %d, %H:%M')
        business_type = metrics.get('business_type', 'ecommerce').capitalize()
        text = (f"<font color='#aaaaaa' size='8'>"
                f"FounderVision • {business_type} Report • Generated {timestamp} • {self.client_id}"
                f"</font>")
        style = ParagraphStyle('Footer', fontName=self.font_regular, fontSize=8,
                               textColor=colors.Color(0.6, 0.6, 0.6),
                               alignment=TA_CENTER, spaceTop=5*mm)
        return Paragraph(text, style)


# ══════════════════════════════════════════════════════════════════════════════
# RUNNER
# ══════════════════════════════════════════════════════════════════════════════

def generate_swot_for_client(client_id: str) -> str:
    generator = SWOTPDFGenerator(client_id)
    return generator.create_pdf()


if __name__ == "__main__":
    import sys
    client = sys.argv[1] if len(sys.argv) > 1 else "testclient"
    try:
        path = generate_swot_for_client(client)
        print(f"\n🎉 PDF ready: {path}")
    except Exception as e:
        print(f"\n❌ Error: {e}")