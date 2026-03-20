# PROFESSIONAL BUSINESS INTELLIGENCE PIPELINE
# Supports: Ecommerce + Retail/Supermarket
# Real-world data ready: graceful fallbacks, fuzzy column detection, messy data handling

import pandas as pd
import numpy as np
import os
import json
from datetime import datetime, timedelta
from pathlib import Path
import re
from typing import Dict, List, Tuple, Optional


class BusinessIntelligencePipeline:
    """
    Production-grade pipeline for weekly business intelligence reports.
    Supports: ecommerce, retail/supermarket, saas (generic fallback)
    Real-world data ready — graceful fallbacks on every metric.
    """

    def __init__(self, client_id: str, data_dir: str = "data"):
        self.client_id = client_id
        self.data_dir = Path(data_dir)
        self.client_dir = self.data_dir / "clients" / client_id
        self.raw_dir = self.client_dir / "raw"
        self.clean_dir = self.client_dir / "clean"
        self.history_dir = self.client_dir / "history"
        self.output_dir = self.client_dir / "output"

        for dir_path in [self.raw_dir, self.clean_dir, self.history_dir, self.output_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)

        self.config = {
            'client_id': client_id,
            'processed_at': datetime.now().isoformat(),
            'validation_issues': [],
            'business_type': 'unknown'
        }

        # ── Expense category maps ──────────────────────────────────────────────
        self.category_map = {
            # Advertising
            'ads': 'advertising', 'advertisement': 'advertising', 'marketing': 'advertising',
            'facebook': 'advertising', 'instagram': 'advertising', 'google': 'advertising',
            'fb ads': 'advertising', 'meta': 'advertising', 'ad spend': 'advertising',
            # Operations
            'rent': 'operations', 'office': 'operations', 'utilities': 'operations',
            'electricity': 'operations', 'internet': 'operations', 'phone': 'operations',
            # Staff (retail-specific)
            'staff': 'staff', 'wages': 'staff', 'salary': 'staff', 'salaries': 'staff',
            'labour': 'staff', 'labor': 'staff', 'payroll': 'staff',
            # Logistics
            'shipping': 'logistics', 'delivery': 'logistics', 'courier': 'logistics',
            'packaging': 'logistics', 'transport': 'logistics',
            # Inventory / COGS
            'inventory': 'cogs', 'product cost': 'cogs', 'materials': 'cogs',
            'manufacturing': 'cogs', 'purchase': 'cogs', 'stock purchase': 'cogs',
            'restock': 'cogs', 'procurement': 'cogs',
            # Retail-specific ops
            'shrinkage': 'shrinkage', 'wastage': 'wastage', 'spoilage': 'wastage',
            'refrigeration': 'operations', 'cold storage': 'operations',
            'security': 'operations', 'cleaning': 'operations', 'maintenance': 'operations',
            # Platform fees
            'commission': 'platform_fees', 'platform fee': 'platform_fees',
            'shopify': 'platform_fees', 'payment gateway': 'platform_fees',
            'meesho': 'platform_fees', 'amazon': 'platform_fees',
            # Software / Tools
            'software': 'tools', 'subscription': 'tools', 'saas': 'tools',
            'app': 'tools', 'plugin': 'tools', 'pos': 'tools',
            # Miscellaneous
            'other': 'miscellaneous', 'misc': 'miscellaneous', 'unknown': 'miscellaneous'
        }

        # ── Thresholds ─────────────────────────────────────────────────────────
        self.thresholds = {
            'min_orders_per_week': 3,
            'max_single_order_ratio': 0.5,
            'max_expense_uncategorized': 0.3,
            'date_range_days': 14,
            # Retail-specific
            'dead_inventory_days': 14,
            'slow_mover_percentile': 20,
            'stockout_risk_days': 5,
            'min_transactions_basket': 500,
        }

        self._setup_logging()

    # ══════════════════════════════════════════════════════════════════════════
    # LOGGING
    # ══════════════════════════════════════════════════════════════════════════

    def _setup_logging(self):
        import logging
        self.logger = logging.getLogger(f"pipeline.{self.client_id}")
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter('%(asctime)s - %(message)s', datefmt='%H:%M:%S')
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

    def log(self, message: str, level: str = "info"):
        icons = {
            'info': 'ℹ️', 'success': '✅', 'warning': '⚠️',
            'error': '❌', 'critical': '🆘'
        }
        self.logger.info(f"{icons.get(level, '📝')} {message}")

    # ══════════════════════════════════════════════════════════════════════════
    # UTILITIES
    # ══════════════════════════════════════════════════════════════════════════

    def find_column(self, df: pd.DataFrame, possible_names: List[str]) -> Optional[str]:
        """
        Case-insensitive column finder. Priority order:
        1. Exact match
        2. Column starts with search term
        3. Column ends with search term
        4. Contains match (only 5+ char terms to avoid short words like price hitting unit_price)
        Search list order matters — put most specific names first.
        """
        if df is None or df.empty:
            return None
        df_cols_lower = [str(col).lower().strip() for col in df.columns]

        # Pass 1: exact match
        for possible in possible_names:
            p = possible.lower().strip()
            if p in df_cols_lower:
                return df.columns[df_cols_lower.index(p)]

        # Pass 2: col starts with search term (total -> total_amount)
        for possible in possible_names:
            p = possible.lower().strip()
            for i, col in enumerate(df_cols_lower):
                if col.startswith(p + "_") or col.startswith(p + " "):
                    return df.columns[i]

        # Pass 3: col ends with search term (total_amount <- amount)
        for possible in possible_names:
            p = possible.lower().strip()
            for i, col in enumerate(df_cols_lower):
                if col.endswith("_" + p) or col.endswith(" " + p):
                    return df.columns[i]

        # Pass 4: contains — only 5+ char terms to avoid "price" hitting "unit_price"
        for possible in possible_names:
            p = possible.lower().strip()
            if len(p) >= 5:
                for i, col in enumerate(df_cols_lower):
                    if p in col:
                        return df.columns[i]

        return None

    def clean_currency(self, value) -> float:
        """Handles ₹, Rs, commas, lakh, crore, negatives — real world ready."""
        if pd.isna(value):
            return 0.0
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            cleaned = value.replace('Rs', '').replace('₹', '').replace('$', '').replace(',', '').strip()
            lower = cleaned.lower()
            if 'lakh' in lower or 'lac' in lower:
                num = ''.join(c for c in cleaned if c.isdigit() or c == '.')
                return float(num) * 100000 if num else 0.0
            if 'crore' in lower or 'cr' in lower:
                num = ''.join(c for c in cleaned if c.isdigit() or c == '.')
                return float(num) * 10000000 if num else 0.0
            if cleaned.startswith('~'):
                cleaned = '-' + cleaned[1:]
            try:
                return float(cleaned) if cleaned else 0.0
            except ValueError:
                numbers = re.findall(r'[-+]?\d*\.?\d+', cleaned)
                return float(numbers[0]) if numbers else 0.0
        return 0.0

    def standardize_category(self, category: str) -> str:
        if pd.isna(category) or str(category).strip() == '':
            return 'uncategorized'
        cat_lower = str(category).lower().strip()
        if cat_lower in self.category_map:
            return self.category_map[cat_lower]
        for key, value in self.category_map.items():
            if key in cat_lower:
                return value
        return 'miscellaneous'

    # ══════════════════════════════════════════════════════════════════════════
    # BUSINESS TYPE DETECTION
    # ══════════════════════════════════════════════════════════════════════════

    def detect_business_type(self, sales_df: pd.DataFrame, expenses_df: Optional[pd.DataFrame]) -> str:
        all_columns = []
        if sales_df is not None:
            all_columns.extend([str(col).lower() for col in sales_df.columns])
        if expenses_df is not None:
            all_columns.extend([str(col).lower() for col in expenses_df.columns])
        col_str = ' '.join(all_columns)

        # Column-level signals
        # Note: 'quantity' and 'category' intentionally in retail — they appear in ecom too
        # but are far more diagnostic of retail/supermarket data structures
        ecommerce_indicators = ['sku', 'variant', 'delivery', 'shipping', 'tracking',
                                'cart', 'checkout', 'shopify', 'woocommerce']
        saas_indicators      = ['mrr', 'arr', 'subscription', 'recurring', 'churn', 'ltv']
        retail_indicators    = ['category', 'invoice', 'invoice_id', 'item', 'quantity',
                                'qty', 'unit_price', 'payment_method', 'barcode', 'pos',
                                'reorder', 'stock', 'units', 'shelf', 'aisle', 'cashier',
                                'till', 'basket', 'transaction', 'footfall',
                                'shrinkage', 'wastage']

        scores = {
            'ecommerce': sum(1 for w in ecommerce_indicators if w in col_str),
            'saas':      sum(1 for w in saas_indicators      if w in col_str),
            'retail':    sum(1 for w in retail_indicators    if w in col_str),
        }

        # Expense category clues — strong retail signals
        if expenses_df is not None:
            category_col = self.find_column(expenses_df, ['category', 'expense_category', 'type', 'for', 'purpose'])
            if category_col:
                exp_cats = ' '.join(expenses_df[category_col].dropna().astype(str).str.lower())
                retail_exp_signals = ['rent', 'staff', 'wages', 'salaries', 'shrinkage',
                                      'wastage', 'maintenance', 'inventory purchase', 'logistics']
                retail_exp_hits = sum(1 for w in retail_exp_signals if w in exp_cats)
                scores['retail'] += retail_exp_hits * 2  # expense signals weighted more heavily

            # Check description column too
            desc_col = self.find_column(expenses_df, ['description', 'desc', 'details', 'notes'])
            if desc_col:
                desc_text = ' '.join(expenses_df[desc_col].dropna().astype(str).str.lower())
                if any(w in desc_text for w in ['restock', 'refill', 'bulk order', 'supplier', 'wages']):
                    scores['retail'] += 2

        # Also scan actual data values for strong retail signals
        if sales_df is not None:
            payment_col = self.find_column(sales_df, ['payment_method', 'payment', 'mode'])
            if payment_col:
                payment_vals = ' '.join(sales_df[payment_col].dropna().astype(str).str.lower())
                if any(w in payment_vals for w in ['upi', 'cash', 'card', 'pos']):
                    scores['retail'] += 3  # UPI/Cash/Card payment methods = strong retail signal

        best = max(scores, key=scores.get)
        return best if scores[best] > 0 else 'generic'

    # ══════════════════════════════════════════════════════════════════════════
    # DATA FILTERING
    # ══════════════════════════════════════════════════════════════════════════

    def filter_current_week(self, sales_df: pd.DataFrame, date_col: str = 'date_clean') -> Tuple[pd.DataFrame, bool]:
        if date_col not in sales_df.columns or sales_df[date_col].isna().all():
            self.log("No valid dates found, using all data", "warning")
            return sales_df, True

        latest_date = sales_df[date_col].max()
        if pd.isna(latest_date):
            return sales_df, True

        week_start = latest_date - timedelta(days=7)
        original_count = len(sales_df)
        filtered_df = sales_df[sales_df[date_col] >= week_start].copy()
        removed = original_count - len(filtered_df)

        if removed > 0:
            self.log(f"Filtered {removed} orders outside current week (using last 7 days only)")

        if len(filtered_df) < 3:
            self.log(f"Only {len(filtered_df)} orders in current week — marking as partial week analysis", "warning")
            return filtered_df, True

        return filtered_df, False

    def filter_expenses_to_week(self, expenses_df: pd.DataFrame, sales_week_ending: datetime) -> pd.DataFrame:
        if expenses_df is None or expenses_df.empty:
            return expenses_df
        date_col = self.find_column(expenses_df, ['date', 'expense_date', 'timestamp', 'created_at'])
        if not date_col:
            self.log("No date column in expenses — using all expenses", "warning")
            return expenses_df

        expenses_df = expenses_df.copy()
        expenses_df['date_clean'] = pd.to_datetime(expenses_df[date_col], errors='coerce')
        week_start = sales_week_ending - timedelta(days=7)
        original = len(expenses_df)
        filtered = expenses_df[expenses_df['date_clean'] >= week_start].copy()

        if len(filtered) < original:
            self.log(f"Filtered expenses to current week: {len(filtered)}/{original} entries")

        return filtered

    # ══════════════════════════════════════════════════════════════════════════
    # VALIDATION
    # ══════════════════════════════════════════════════════════════════════════

    def validate_data(self, sales_df: pd.DataFrame, expenses_df: Optional[pd.DataFrame]) -> Tuple[bool, List[Dict]]:
        issues = []
        is_valid = True

        if sales_df is None or sales_df.empty:
            issues.append({'severity': 'critical', 'type': 'missing_sales', 'message': 'No sales data provided'})
            return False, issues

        # Strip fully empty rows
        sales_df.dropna(how='all', inplace=True)

        if len(sales_df) < self.thresholds['min_orders_per_week']:
            issues.append({
                'severity': 'warning', 'type': 'low_volume',
                'message': f'Only {len(sales_df)} rows found. Minimum recommended: {self.thresholds["min_orders_per_week"]}'
            })

        amount_col = self.find_column(sales_df, ['total_amount', 'total amount', 'amount', 'total', 'revenue', 'sales', 'sale_price', 'sale price', 'value', 'price'])
        if not amount_col:
            issues.append({
                'severity': 'critical', 'type': 'missing_amount_column',
                'message': f'No amount column found. Available: {list(sales_df.columns)}'
            })
            is_valid = False
        else:
            sales_df['amount_clean'] = sales_df[amount_col].apply(self.clean_currency)
            positive = sales_df[sales_df['amount_clean'] > 0]['amount_clean']
            if not positive.empty:
                total_pos = positive.sum()
                max_order = positive.max()
                if total_pos > 0 and max_order / total_pos > self.thresholds['max_single_order_ratio']:
                    issues.append({
                        'severity': 'warning', 'type': 'outlier_order',
                        'message': f'Largest entry (₹{max_order:,.0f}) is {(max_order/total_pos)*100:.0f}% of weekly revenue. Verify it\'s not a duplicate.'
                    })
            neg_count = (sales_df['amount_clean'] < 0).sum()
            if neg_count > 0:
                issues.append({
                    'severity': 'info', 'type': 'returns_detected',
                    'message': f'{neg_count} returns/cancellations detected. Will be subtracted from revenue.'
                })

        date_col = self.find_column(sales_df, ['date', 'order_date', 'created_at', 'timestamp', 'sale_date', 'transaction_date'])
        if date_col:
            try:
                sales_df['date_clean'] = pd.to_datetime(sales_df[date_col], errors='coerce')
                latest = sales_df['date_clean'].max()
                if not pd.isna(latest):
                    days_old = (datetime.now() - latest).days
                    if days_old > self.thresholds['date_range_days']:
                        issues.append({
                            'severity': 'info', 'type': 'stale_data',
                            'message': f'Data from {latest.strftime("%b %d, %Y")}. Analysis assumes this is current week.'
                        })
            except Exception as e:
                issues.append({'severity': 'warning', 'type': 'date_error', 'message': f'Date processing error: {str(e)}'})

        if sales_df.duplicated().any():
            dup_count = sales_df.duplicated().sum()
            issues.append({'severity': 'warning', 'type': 'duplicates', 'message': f'{dup_count} duplicate rows detected. Will be removed.'})

        if expenses_df is not None and not expenses_df.empty:
            category_col = self.find_column(expenses_df, ['category', 'type', 'for', 'purpose'])
            if category_col:
                uncategorized = expenses_df[category_col].isna().sum() + (expenses_df[category_col] == '').sum()
                total_exp = len(expenses_df)
                if total_exp > 0 and uncategorized / total_exp > self.thresholds['max_expense_uncategorized']:
                    issues.append({
                        'severity': 'warning', 'type': 'uncategorized_expenses',
                        'message': f'{uncategorized}/{total_exp} expenses uncategorized. Accuracy may be limited.'
                    })

        return is_valid, issues

    # ══════════════════════════════════════════════════════════════════════════
    # REVENUE
    # ══════════════════════════════════════════════════════════════════════════

    def calculate_net_revenue(self, sales_df: pd.DataFrame, amount_col: str) -> Tuple[float, float, float]:
        if amount_col not in sales_df.columns:
            return 0.0, 0.0, 0.0
        sales_df['amount_clean'] = sales_df[amount_col].apply(self.clean_currency)
        gross = sales_df[sales_df['amount_clean'] > 0]['amount_clean'].sum()
        returns_df = sales_df[sales_df['amount_clean'] < 0]
        returns = abs(returns_df['amount_clean'].sum()) if not returns_df.empty else 0.0
        if returns > 0:
            self.log(f"Found returns/cancellations: ₹{returns:,.2f}", "warning")
        return gross, returns, gross - returns

    # ══════════════════════════════════════════════════════════════════════════
    # ECOMMERCE METRICS
    # ══════════════════════════════════════════════════════════════════════════

    def calculate_product_metrics(self, sales_df: pd.DataFrame) -> Dict:
        """Ecommerce-style product metrics."""
        result = {
            'has_product_data': False,
            'hero_products': [], 'weak_products': [],
            'product_count': 0, 'revenue_concentration': 0
        }

        product_col = self.find_column(sales_df, ['product', 'sku', 'product_name', 'item', 'title'])
        if not product_col:
            return result

        result['has_product_data'] = True
        if 'amount_clean' not in sales_df.columns:
            return result

        positive = sales_df[sales_df['amount_clean'] > 0].copy()
        stats = positive.groupby(product_col).agg({'amount_clean': ['sum', 'count']}).reset_index()
        stats.columns = ['product', 'revenue', 'orders']
        stats = stats.sort_values('revenue', ascending=False)
        result['product_count'] = len(stats)

        total = stats['revenue'].sum()
        if total > 0:
            for _, row in stats.head(3).iterrows():
                share = row['revenue'] / total * 100
                if share >= 10:
                    result['hero_products'].append({
                        'name': str(row['product'])[:50],
                        'revenue': float(row['revenue']),
                        'orders': int(row['orders']),
                        'revenue_share': round(share, 1)
                    })
            if len(stats) >= 5:
                threshold = stats['revenue'].quantile(0.2)
                for _, row in stats[stats['revenue'] <= threshold].tail(3).iterrows():
                    result['weak_products'].append({
                        'name': str(row['product'])[:50],
                        'revenue': float(row['revenue']),
                        'orders': int(row['orders'])
                    })
            result['revenue_concentration'] = round(stats.iloc[0]['revenue'] / total * 100, 1)

        return result

    # ══════════════════════════════════════════════════════════════════════════
    # RETAIL METRICS
    # ══════════════════════════════════════════════════════════════════════════

    def calculate_retail_metrics(self, sales_df: pd.DataFrame, full_sales_df: Optional[pd.DataFrame] = None) -> Dict:
        """
        All retail/supermarket specific metrics.
        full_sales_df = unfiltered data (needed for dead inventory check across more days).
        Gracefully skips any metric where required columns are missing.
        """
        metrics = {
            'has_product_data': False,
            'total_units_sold': None,
            'avg_items_per_basket': None,
            'top_by_revenue': [],
            'top_by_quantity': [],
            'slow_movers': [],
            'dead_inventory': [],
            'revenue_by_category': {},
            'gross_margin_pct': None,
            'inventory_turnover': None,
            'stockout_risks': [],
            'peak_sales_day': None,
            'revenue_concentration': 0,
            'product_count': 0,
            'skipped_metrics': []
        }

        if sales_df is None or sales_df.empty:
            return metrics

        # ── Detect columns ─────────────────────────────────────────────────
        product_col  = self.find_column(sales_df, ['product', 'product_name', 'item', 'item_name', 'sku', 'name', 'description'])
        qty_col      = self.find_column(sales_df, ['qty', 'quantity', 'units', 'units_sold', 'pieces', 'count'])
        category_col = self.find_column(sales_df, ['category', 'dept', 'department', 'section', 'type', 'group'])
        cost_col     = self.find_column(sales_df, ['cost', 'cost_price', 'purchase_price', 'buying_price', 'cogs'])
        stock_col    = self.find_column(sales_df, ['stock', 'stock_qty', 'inventory', 'current_stock', 'on_hand', 'available'])
        date_col     = 'date_clean' if 'date_clean' in sales_df.columns else None

        if not product_col:
            metrics['skipped_metrics'].append('product analysis (no product column found)')
            return metrics

        metrics['has_product_data'] = True

        # ── Work with positive sales only ──────────────────────────────────
        if 'amount_clean' not in sales_df.columns:
            metrics['skipped_metrics'].append('revenue metrics (no amount column)')
            return metrics

        pos = sales_df[sales_df['amount_clean'] > 0].copy()

        # ── Total units sold ───────────────────────────────────────────────
        if qty_col:
            pos['qty_clean'] = pd.to_numeric(pos[qty_col], errors='coerce').fillna(0)
            metrics['total_units_sold'] = int(pos['qty_clean'].sum())
        else:
            metrics['skipped_metrics'].append('total units sold (no quantity column found)')

        # ── Avg items per basket ───────────────────────────────────────────
        # Use quantity per row as a proxy for items per transaction
        if qty_col and metrics['total_units_sold'] is not None:
            txn_count = len(pos)
            if txn_count > 0:
                metrics['avg_items_per_basket'] = round(metrics['total_units_sold'] / txn_count, 1)
        else:
            metrics['skipped_metrics'].append('avg items per basket (no quantity column found)')

        # ── Product count ──────────────────────────────────────────────────
        product_groups = pos.groupby(product_col)
        metrics['product_count'] = pos[product_col].nunique()

        # ── Top by revenue ─────────────────────────────────────────────────
        rev_stats = pos.groupby(product_col)['amount_clean'].sum().reset_index()
        rev_stats.columns = ['product', 'revenue']
        rev_stats = rev_stats.sort_values('revenue', ascending=False)
        total_rev = rev_stats['revenue'].sum()

        for _, row in rev_stats.head(5).iterrows():
            metrics['top_by_revenue'].append({
                'name': str(row['product'])[:50],
                'revenue': float(row['revenue']),
                'revenue_share': round(row['revenue'] / total_rev * 100, 1) if total_rev > 0 else 0
            })

        if not rev_stats.empty and total_rev > 0:
            metrics['revenue_concentration'] = round(rev_stats.iloc[0]['revenue'] / total_rev * 100, 1)

        # ── Top by quantity ────────────────────────────────────────────────
        if qty_col:
            qty_stats = pos.groupby(product_col)['qty_clean'].sum().reset_index()
            qty_stats.columns = ['product', 'units']
            qty_stats = qty_stats.sort_values('units', ascending=False)
            for _, row in qty_stats.head(5).iterrows():
                metrics['top_by_quantity'].append({
                    'name': str(row['product'])[:50],
                    'units': int(row['units'])
                })
        else:
            metrics['skipped_metrics'].append('top by quantity (no quantity column found)')

        # ── Slow movers ────────────────────────────────────────────────────
        if len(rev_stats) >= 5:
            slow_threshold = rev_stats['revenue'].quantile(self.thresholds['slow_mover_percentile'] / 100)
            slow = rev_stats[rev_stats['revenue'] <= slow_threshold].copy()
            for _, row in slow.head(10).iterrows():
                metrics['slow_movers'].append({
                    'name': str(row['product'])[:50],
                    'revenue': float(row['revenue'])
                })

        # ── Dead inventory ─────────────────────────────────────────────────
        # Uses full unfiltered data if available to check sales history
        check_df = full_sales_df if full_sales_df is not None else sales_df
        if date_col and date_col in check_df.columns:
            latest_date = check_df[date_col].max()
            cutoff = latest_date - timedelta(days=self.thresholds['dead_inventory_days'])
            all_products = set(check_df[product_col].dropna().unique())
            # Products that sold at least once in the dataset
            recent_sellers = set(
                check_df[check_df[date_col] >= cutoff][product_col].dropna().unique()
            )
            dead = all_products - recent_sellers
            for p in list(dead)[:10]:
                metrics['dead_inventory'].append({'name': str(p)[:50]})
        else:
            metrics['skipped_metrics'].append('dead inventory (no date column found)')

        # ── Revenue by category ────────────────────────────────────────────
        if category_col:
            cat_stats = pos.groupby(category_col)['amount_clean'].sum().sort_values(ascending=False)
            metrics['revenue_by_category'] = {
                str(k)[:40]: float(v) for k, v in cat_stats.items()
            }
        else:
            metrics['skipped_metrics'].append('revenue by category (no category column found)')

        # ── Gross margin ───────────────────────────────────────────────────
        if cost_col:
            pos['cost_clean'] = pos[cost_col].apply(self.clean_currency)
            total_cost = pos['cost_clean'].sum()
            if total_rev > 0 and total_cost > 0:
                metrics['gross_margin_pct'] = round(((total_rev - total_cost) / total_rev) * 100, 1)
        else:
            metrics['skipped_metrics'].append('gross margin (no cost price column found)')

        # ── Inventory turnover ─────────────────────────────────────────────
        if qty_col and stock_col:
            pos['stock_clean'] = pd.to_numeric(pos[stock_col], errors='coerce').fillna(0)
            avg_stock = pos['stock_clean'].mean()
            if avg_stock > 0 and metrics['total_units_sold']:
                metrics['inventory_turnover'] = round(metrics['total_units_sold'] / avg_stock, 2)
        else:
            metrics['skipped_metrics'].append('inventory turnover (need both quantity and stock columns)')

        # ── Stockout risk ──────────────────────────────────────────────────
        if qty_col and stock_col and metrics['total_units_sold']:
            try:
                product_velocity = pos.groupby(product_col).agg(
                    units_sold=('qty_clean', 'sum'),
                    current_stock=(stock_col, 'last')
                ).reset_index()
                product_velocity['current_stock'] = pd.to_numeric(
                    product_velocity['current_stock'], errors='coerce').fillna(0)
                # Daily velocity over 7 days
                product_velocity['daily_velocity'] = product_velocity['units_sold'] / 7
                product_velocity['days_remaining'] = product_velocity.apply(
                    lambda r: r['current_stock'] / r['daily_velocity']
                    if r['daily_velocity'] > 0 else 999, axis=1
                )
                at_risk = product_velocity[
                    product_velocity['days_remaining'] <= self.thresholds['stockout_risk_days']
                ].sort_values('days_remaining')
                for _, row in at_risk.head(5).iterrows():
                    metrics['stockout_risks'].append({
                        'name': str(row[product_col])[:50],
                        'days_remaining': int(row['days_remaining']),
                        'daily_velocity': round(float(row['daily_velocity']), 1)
                    })
            except Exception as e:
                metrics['skipped_metrics'].append(f'stockout risk (calculation error: {str(e)[:40]})')
        else:
            metrics['skipped_metrics'].append('stockout risk (need quantity and stock columns)')

        # ── Peak sales day ─────────────────────────────────────────────────
        if date_col and date_col in sales_df.columns:
            try:
                day_rev = sales_df[sales_df['amount_clean'] > 0].groupby(
                    sales_df[date_col].dt.day_name()
                )['amount_clean'].sum()
                if len(day_rev) > 1:
                    metrics['peak_sales_day'] = day_rev.idxmax()
            except Exception:
                metrics['skipped_metrics'].append('peak sales day (date parsing issue)')
        else:
            metrics['skipped_metrics'].append('peak sales day (no date column found)')

        return metrics

    # ══════════════════════════════════════════════════════════════════════════
    # EXPENSE BREAKDOWN
    # ══════════════════════════════════════════════════════════════════════════

    def calculate_expense_breakdown(self, expenses_df: Optional[pd.DataFrame]) -> Dict:
        breakdown = {
            'total': 0, 'categories': {},
            'uncategorized_amount': 0, 'uncategorized_pct': 0,
            'advertising': 0, 'advertising_pct': 0,
            'staff': 0, 'staff_pct': 0,
            'cogs': 0, 'cogs_pct': 0
        }
        if expenses_df is None or expenses_df.empty:
            return breakdown

        amount_col = 'amount_clean' if 'amount_clean' in expenses_df.columns else \
            self.find_column(expenses_df, ['amount', 'cost', 'expense', 'spend'])
        if not amount_col or amount_col not in expenses_df.columns:
            return breakdown

        category_col = self.find_column(expenses_df, ['category', 'type', 'for'])
        expenses_df = expenses_df.copy()
        expenses_df['category_std'] = expenses_df[category_col].apply(self.standardize_category) \
            if category_col else 'uncategorized'

        category_totals = expenses_df.groupby('category_std')[amount_col].sum().to_dict()
        total = sum(category_totals.values())
        breakdown['total'] = float(total)
        breakdown['categories'] = {k: float(v) for k, v in category_totals.items()}

        for key in ['advertising', 'staff', 'cogs']:
            val = float(category_totals.get(key, 0))
            breakdown[key] = val
            breakdown[f'{key}_pct'] = round(val / total * 100, 1) if total > 0 else 0

        if 'uncategorized' in category_totals:
            breakdown['uncategorized_amount'] = float(category_totals['uncategorized'])
            breakdown['uncategorized_pct'] = round(category_totals['uncategorized'] / total * 100, 1) if total > 0 else 0

        return breakdown

    # ══════════════════════════════════════════════════════════════════════════
    # HISTORY
    # ══════════════════════════════════════════════════════════════════════════

    def load_previous_metrics(self, current_week_ending: str) -> Optional[Dict]:
        history_file = self.history_dir / "metrics_history.jsonl"
        if not history_file.exists():
            return None
        try:
            current_dt = datetime.strptime(current_week_ending, '%Y-%m-%d')
            with open(history_file, 'r') as f:
                for line in reversed(f.readlines()):
                    data = json.loads(line)
                    prev_ending = data.get('week_ending')
                    if prev_ending and prev_ending != current_week_ending:
                        prev_dt = datetime.strptime(prev_ending, '%Y-%m-%d')
                        if 6 <= (current_dt - prev_dt).days <= 14:
                            return data
        except Exception as e:
            self.log(f"Could not load history: {e}", "warning")
        return None

    def save_metrics(self, metrics: Dict):
        history_file = self.history_dir / "metrics_history.jsonl"
        with open(history_file, 'a') as f:
            metrics['processed_at'] = datetime.now().isoformat()
            f.write(json.dumps(metrics) + '\n')
        with open(self.history_dir / "current_week.json", 'w') as f:
            json.dump(metrics, f, indent=2)

    # ══════════════════════════════════════════════════════════════════════════
    # INSIGHTS — MODULAR
    # ══════════════════════════════════════════════════════════════════════════

    def _calc_change(self, current: float, previous: Optional[Dict], key: str) -> Optional[float]:
        if previous is None or previous.get(key) is None:
            return None
        prev_val = previous.get(key, 0)
        if prev_val == 0:
            return None
        return ((current - prev_val) / abs(prev_val)) * 100

    def _insights_universal(self, metrics: Dict, previous: Optional[Dict]) -> List[Dict]:
        """Insights that apply to every business type."""
        insights = []
        margin = metrics.get('profit_margin', 0)
        revenue = metrics.get('revenue', 0)
        profit = metrics.get('profit', 0)

        # Profitability
        if margin < 0:
            insights.append({
                'type': 'critical', 'category': 'profitability',
                'title': '🚨 BUSINESS LOSING MONEY',
                'description': f'Margin is NEGATIVE ({margin:.1f}%). Losing ₹{abs(profit):,.0f} this week.',
                'action': 'Costs are exceeding revenue. Try reviewing your biggest expense categories and see if any can be reduced or deferred.'
            })
        elif margin < 10:
            insights.append({
                'type': 'warning', 'category': 'profitability',
                'title': 'Thin Profit Margin',
                'description': f'Margin at {margin:.1f}% is below a healthy level (15%+).',
                'action': 'Margins are tight. Could be worth testing a small price increase on top sellers or trimming lower-priority costs.'
            })
        elif margin > 25:
            insights.append({
                'type': 'positive', 'category': 'profitability',
                'title': 'Strong Profit Margin',
                'description': f'Margin at {margin:.1f}% is healthy.',
                'action': 'Good position to be in. Could consider reinvesting into stock or marketing when ready.'
            })

        # WoW revenue
        rev_change = self._calc_change(revenue, previous, 'revenue')
        if rev_change is not None:
            if rev_change > 25:
                insights.append({
                    'type': 'positive', 'category': 'growth',
                    'title': 'Revenue Growing Fast',
                    'description': f'Revenue up {rev_change:.0f}% vs last week.',
                    'action': 'Good momentum. Make sure stock and staffing can keep up with the growth.'
                })
            elif rev_change < -15:
                insights.append({
                    'type': 'warning', 'category': 'growth',
                    'title': 'Revenue Declining',
                    'description': f'Revenue down {abs(rev_change):.0f}% vs last week.',
                    'action': 'Worth checking if a specific category or product drove the dip, or if it was a slow week in general.'
                })

        # Profit vs revenue divergence
        profit_change = self._calc_change(profit, previous, 'profit')
        if profit_change is not None and rev_change is not None:
            if profit_change < -20 and rev_change > 0:
                insights.append({
                    'type': 'critical', 'category': 'efficiency',
                    'title': 'Costs Growing Faster Than Revenue',
                    'description': f'Revenue up but profit down {abs(profit_change):.0f}%. Expenses are outpacing sales.',
                    'action': 'Check which expense categories grew this week. Usually one or two categories are responsible.'
                })

        # Partial week
        if metrics.get('is_partial_week', False):
            insights.append({
                'type': 'warning', 'category': 'data_quality',
                'title': 'Partial Week Data',
                'description': 'Less than 3 transactions found. Analysis may not reflect a full week.',
                'action': 'Results are based on limited data — treat insights as directional rather than conclusive.'
            })

        return insights

    def _insights_ecommerce(self, metrics: Dict, previous: Optional[Dict]) -> List[Dict]:
        """Ecommerce-specific insights."""
        insights = []
        revenue = metrics.get('revenue', 0)
        exp_breakdown = metrics.get('expense_breakdown', {})
        ad_spend = exp_breakdown.get('advertising', 0)
        product_metrics = metrics.get('product_metrics', {})

        # Ad spend ratio
        if ad_spend > 0 and revenue > 0:
            ad_ratio = (ad_spend / revenue) * 100
            if ad_ratio > 30:
                insights.append({
                    'type': 'critical', 'category': 'marketing',
                    'title': 'Ad Spend Too High',
                    'description': f'{ad_ratio:.0f}% of revenue is going into ads.',
                    'action': 'Ad cost is eating into margins. Try pausing the lowest-performing campaigns and shifting budget to what\'s working.'
                })
            elif ad_ratio > 20:
                insights.append({
                    'type': 'warning', 'category': 'marketing',
                    'title': 'High Ad Spend',
                    'description': f'Ad spend at {ad_ratio:.0f}% of revenue, above the ideal 15%.',
                    'action': 'Worth reviewing targeting and creatives to improve return on ad spend before scaling further.'
                })
            elif ad_ratio < 5 and revenue > 50000:
                insights.append({
                    'type': 'positive', 'category': 'marketing',
                    'title': 'Low Ad Spend — Room to Grow',
                    'description': f'Only {ad_ratio:.0f}% spent on ads. Could test scaling.',
                    'action': 'Margins look healthy enough to test increasing ad spend on proven campaigns and see if revenue follows.'
                })

        # AOV
        aov = metrics.get('avg_order_value', 0)
        if aov < 1000 and revenue > 30000:
            insights.append({
                'type': 'warning', 'category': 'pricing',
                'title': 'Low Average Order Value',
                'description': f'Customers averaging ₹{aov:,.0f} per order.',
                'action': 'Could try product bundles or a minimum order threshold for free shipping to nudge up basket size.'
            })

        # Product concentration
        if product_metrics.get('revenue_concentration', 0) > 60:
            hero = product_metrics['hero_products'][0]['name'][:30] if product_metrics.get('hero_products') else 'Top product'
            insights.append({
                'type': 'warning', 'category': 'risk',
                'title': 'Heavy Reliance on One Product',
                'description': f'{hero}... drives {product_metrics["revenue_concentration"]}% of revenue.',
                'action': 'High concentration is a risk. Worth developing a second strong product or expanding variants.'
            })

        return insights

    def _insights_retail(self, metrics: Dict, previous: Optional[Dict]) -> List[Dict]:
        """Retail/supermarket specific insights."""
        insights = []
        retail = metrics.get('retail_metrics', {})
        revenue = metrics.get('revenue', 0)

        # Stockout risk — highest priority for retail
        stockout_risks = retail.get('stockout_risks', [])
        if stockout_risks:
            names = ', '.join(r['name'][:20] for r in stockout_risks[:3])
            insights.append({
                'type': 'critical', 'category': 'inventory',
                'title': 'Stockout Risk on Fast Movers',
                'description': f'{len(stockout_risks)} product(s) may run out within {self.thresholds["stockout_risk_days"]} days — {names}...',
                'action': 'These are actively selling and running low. Worth placing a reorder soon to avoid losing sales.'
            })

        # Dead inventory
        dead = retail.get('dead_inventory', [])
        if dead:
            insights.append({
                'type': 'warning', 'category': 'inventory',
                'title': 'Dead Inventory Detected',
                'description': f'{len(dead)} product(s) have had zero sales in {self.thresholds["dead_inventory_days"]}+ days.',
                'action': 'Capital is sitting idle. Could try moving these with a discount, bundle deal, or placing them near high-traffic spots.'
            })

        # Slow movers
        slow = retail.get('slow_movers', [])
        if slow:
            insights.append({
                'type': 'warning', 'category': 'inventory',
                'title': 'Slow Moving Products',
                'description': f'{len(slow)} SKUs are in the bottom 20% by sales this week.',
                'action': 'These products are underperforming. Worth reviewing shelf placement, pricing, or whether to continue stocking them.'
            })

        # Product concentration risk
        concentration = retail.get('revenue_concentration', 0)
        if concentration > 50:
            top = retail['top_by_revenue'][0]['name'][:30] if retail.get('top_by_revenue') else 'Top product'
            insights.append({
                'type': 'warning', 'category': 'risk',
                'title': 'Revenue Concentrated in Few Products',
                'description': f'{top}... accounts for {concentration}% of revenue.',
                'action': 'Heavy reliance on one product. If supply or demand shifts, it could impact the whole week\'s numbers.'
            })

        # Low basket size
        avg_basket = metrics.get('avg_basket_value', 0)
        if avg_basket and 0 < avg_basket < 300 and revenue > 50000:
            insights.append({
                'type': 'warning', 'category': 'pricing',
                'title': 'Low Average Basket Value',
                'description': f'Average transaction is ₹{avg_basket:,.0f}.',
                'action': 'Customers are spending less per visit. Could try cross-merchandising or promotions on complementary products near checkout.'
            })

        # Gross margin flag if available
        gm = retail.get('gross_margin_pct')
        if gm is not None and gm < 15:
            insights.append({
                'type': 'warning', 'category': 'profitability',
                'title': 'Low Gross Margin',
                'description': f'Gross margin at {gm:.1f}% leaves little room after operating costs.',
                'action': 'Low gross margin can compress overall profitability. Consider reviewing supplier pricing or adjusting selling prices on key SKUs.'
            })

        return insights

    def generate_insights(self, metrics: Dict, previous: Optional[Dict]) -> List[Dict]:
        """Coordinator — runs universal + type-specific insight modules."""
        business_type = metrics.get('business_type', 'generic')

        insights = self._insights_universal(metrics, previous)

        if business_type == 'ecommerce':
            insights += self._insights_ecommerce(metrics, previous)
        elif business_type == 'retail':
            insights += self._insights_retail(metrics, previous)
        else:
            # Generic: run both, cap total
            insights += self._insights_ecommerce(metrics, previous)
            insights += self._insights_retail(metrics, previous)

        # If all clear
        if not any(i['type'] in ['critical', 'warning'] for i in insights):
            insights.append({
                'type': 'positive', 'category': 'overall',
                'title': 'Business Performing Well',
                'description': 'Key metrics are within healthy ranges.',
                'action': 'Things look stable. Good time to focus on retention, small operational improvements, or testing a new product.'
            })

        # Sort by priority and cap at 5
        priority = {'critical': 0, 'warning': 1, 'positive': 2}
        insights.sort(key=lambda x: priority[x['type']])
        return insights[:5]

    # ══════════════════════════════════════════════════════════════════════════
    # MAIN PIPELINE
    # ══════════════════════════════════════════════════════════════════════════

    def process(self, sales_file: str, expenses_file: Optional[str] = None) -> Dict:
        self.log("=" * 60)
        self.log(f"PROCESSING CLIENT: {self.client_id}")
        self.log(f"{'='*60}")
        self.log(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

        result = {
            'client_id': self.client_id,
            'status': 'error',
            'metrics': None,
            'insights': [],
            'validation_issues': [],
            'files': {}
        }

        # ── 1. LOAD ────────────────────────────────────────────────────────
        self.log("[1/6] LOADING DATA...")

        sales_path = self.raw_dir / sales_file
        if not sales_path.exists():
            result['validation_issues'].append({'severity': 'critical', 'message': f'Sales file not found: {sales_path}'})
            self.log(f"Sales file not found: {sales_path}", "error")
            return result

        try:
            sales_df = pd.read_csv(sales_path)
            sales_df.dropna(how='all', inplace=True)
            self.log(f"Sales: {len(sales_df)} rows", "success")
        except Exception as e:
            result['validation_issues'].append({'severity': 'critical', 'message': f'Failed to load sales: {str(e)}'})
            self.log(f"Failed to load sales: {str(e)}", "error")
            return result

        expenses_df = None
        if expenses_file:
            expenses_path = self.raw_dir / expenses_file
            if expenses_path.exists():
                try:
                    expenses_df = pd.read_csv(expenses_path)
                    expenses_df.dropna(how='all', inplace=True)
                    self.log(f"Expenses: {len(expenses_df)} rows", "success")
                except Exception as e:
                    self.log(f"Expenses load failed: {e}", "warning")

        # ── 2. VALIDATE ────────────────────────────────────────────────────
        self.log("[2/6] VALIDATING DATA...")
        is_valid, issues = self.validate_data(sales_df, expenses_df)
        result['validation_issues'] = issues

        for issue in issues:
            icon = '🔴' if issue['severity'] == 'critical' else ('🟡' if issue['severity'] == 'warning' else '🔵')
            self.log(f"{icon} {issue['type']}: {issue['message']}")

        if not is_valid:
            self.log("VALIDATION FAILED — Processing stopped", "error")
            return result

        # ── 3. DETECT & CLEAN ──────────────────────────────────────────────
        self.log("[3/6] DETECTING & CLEANING...")
        business_type = self.detect_business_type(sales_df, expenses_df)
        self.config['business_type'] = business_type
        self.log(f"Business Type: {business_type.upper()}")

        amount_col = self.find_column(sales_df, ['total_amount', 'total amount', 'amount', 'total', 'revenue', 'sales', 'sale_price', 'sale price', 'value', 'price'])
        if not amount_col:
            msg = f"No amount column found. Available: {list(sales_df.columns)}"
            result['validation_issues'].append({'severity': 'critical', 'type': 'missing_amount_column', 'message': msg})
            self.log(msg, "error")
            return result

        sales_df['amount_clean'] = sales_df[amount_col].apply(self.clean_currency)

        date_col = self.find_column(sales_df, ['date', 'order_date', 'created_at', 'timestamp', 'sale_date', 'transaction_date'])
        is_partial_week = False
        full_sales_df = sales_df.copy()  # Keep unfiltered for dead inventory check

        if date_col:
            sales_df['date_clean'] = pd.to_datetime(sales_df[date_col], errors='coerce')
            full_sales_df['date_clean'] = sales_df['date_clean']
            sales_df, is_partial_week = self.filter_current_week(sales_df, 'date_clean')
        else:
            self.log("No date column found. Cannot filter by week.", "warning")
            is_partial_week = True

        # Remove duplicates
        before = len(sales_df)
        sales_df = sales_df.drop_duplicates()
        if len(sales_df) < before:
            self.log(f"Removed {before - len(sales_df)} duplicates")

        # Clean expenses
        if expenses_df is not None:
            exp_amount_col = self.find_column(expenses_df, ['amount', 'cost', 'expense', 'spend'])
            if exp_amount_col:
                expenses_df['amount_clean'] = expenses_df[exp_amount_col].apply(self.clean_currency)
            cat_col = self.find_column(expenses_df, ['category', 'type', 'for'])
            if cat_col:
                expenses_df['category_std'] = expenses_df[cat_col].apply(self.standardize_category)

        # ── 4. CALCULATE METRICS ───────────────────────────────────────────
        self.log("[4/6] CALCULATING METRICS...")

        if date_col and 'date_clean' in sales_df.columns and not sales_df['date_clean'].isna().all():
            week_ending_dt = sales_df['date_clean'].max()
            week_ending = week_ending_dt.strftime('%Y-%m-%d')
        else:
            week_ending_dt = datetime.now()
            week_ending = week_ending_dt.strftime('%Y-%m-%d')

        if expenses_df is not None:
            expenses_df = self.filter_expenses_to_week(expenses_df, week_ending_dt)

        gross_sales, returns, net_revenue = self.calculate_net_revenue(sales_df, amount_col)

        expenses_total = 0.0
        if expenses_df is not None and 'amount_clean' in expenses_df.columns:
            expenses_total = float(expenses_df['amount_clean'].sum())

        profit = net_revenue - expenses_total
        profit_margin = (profit / net_revenue * 100) if net_revenue > 0 else 0

        expense_breakdown = self.calculate_expense_breakdown(expenses_df)
        previous_metrics = self.load_previous_metrics(week_ending)

        # ── Type-specific metrics ──────────────────────────────────────────
        product_metrics = {}
        retail_metrics = {}

        if business_type == 'ecommerce':
            orders = len(sales_df[sales_df['amount_clean'] > 0])
            aov = net_revenue / orders if orders > 0 else 0
            product_metrics = self.calculate_product_metrics(sales_df)

            self.log(f"Revenue: ₹{net_revenue:,.2f} (Gross: ₹{gross_sales:,.2f}, Returns: ₹{returns:,.2f})", "success")
            self.log(f"Expenses: ₹{expenses_total:,.2f}")
            self.log(f"Profit: ₹{profit:+,.2f} ({profit_margin:+.1f}%)",
                     "success" if profit > 0 else "error" if profit < 0 else "warning")
            self.log(f"Orders: {orders}")
            self.log(f"AOV: ₹{aov:,.2f}")
            if product_metrics.get('has_product_data'):
                self.log(f"Products: {product_metrics['product_count']} SKUs")
                if product_metrics.get('hero_products'):
                    h = product_metrics['hero_products'][0]
                    self.log(f"Top Product: {h['name'][:30]}... ({h['revenue_share']}% of revenue)")

        else:
            # Retail / supermarket
            transactions = len(sales_df[sales_df['amount_clean'] > 0])
            avg_basket_value = net_revenue / transactions if transactions > 0 else 0
            aov = avg_basket_value  # Unified field name for PDF generator

            retail_metrics = self.calculate_retail_metrics(sales_df, full_sales_df)

            self.log(f"Revenue: ₹{net_revenue:,.2f} (Gross: ₹{gross_sales:,.2f}, Returns: ₹{returns:,.2f})", "success")
            self.log(f"Expenses: ₹{expenses_total:,.2f}")
            self.log(f"Profit: ₹{profit:+,.2f} ({profit_margin:+.1f}%)",
                     "success" if profit > 0 else "error" if profit < 0 else "warning")
            self.log(f"Transactions: {transactions}")
            self.log(f"Avg Basket Value: ₹{avg_basket_value:,.2f}")

            if retail_metrics.get('total_units_sold') is not None:
                self.log(f"Total Units Sold: {retail_metrics['total_units_sold']:,}")
            if retail_metrics.get('avg_items_per_basket') is not None:
                self.log(f"Avg Items per Basket: {retail_metrics['avg_items_per_basket']}")

            if retail_metrics.get('has_product_data'):
                cats = len(retail_metrics.get('revenue_by_category', {}))
                cat_str = f" across {cats} categories" if cats > 0 else ""
                self.log(f"Products: {retail_metrics['product_count']} SKUs{cat_str}")
                if retail_metrics.get('top_by_revenue'):
                    t = retail_metrics['top_by_revenue'][0]
                    self.log(f"Top Product by Revenue: {t['name'][:30]}... ({t['revenue_share']}% of revenue)")
                if retail_metrics.get('top_by_quantity'):
                    t = retail_metrics['top_by_quantity'][0]
                    self.log(f"Top Product by Quantity: {t['name'][:30]}... ({t['units']} units)")
                if retail_metrics.get('slow_movers'):
                    self.log(f"Slow Movers: {len(retail_metrics['slow_movers'])} products with very low sales this week", "warning")
                if retail_metrics.get('dead_inventory'):
                    self.log(f"Dead Inventory: {len(retail_metrics['dead_inventory'])} products with zero sales in {self.thresholds['dead_inventory_days']}+ days", "warning")
                if retail_metrics.get('inventory_turnover') is not None:
                    self.log(f"Inventory Turnover: {retail_metrics['inventory_turnover']}x  (stock + cost data found)")
                else:
                    self.log("Inventory Turnover: skipped (need quantity and stock columns)")
                if retail_metrics.get('stockout_risks'):
                    self.log(f"Stockout Risk: {len(retail_metrics['stockout_risks'])} products may run out within {self.thresholds['stockout_risk_days']} days", "warning")
                if retail_metrics.get('gross_margin_pct') is not None:
                    self.log(f"Gross Margin: {retail_metrics['gross_margin_pct']}%  (cost price data found)")
                else:
                    self.log("Gross Margin: skipped (no cost price column found)")
                if retail_metrics.get('peak_sales_day'):
                    self.log(f"Peak Sales Day: {retail_metrics['peak_sales_day']}")
                else:
                    self.log("Peak Sales Day: skipped (insufficient day variance in data)")

            # Log any gracefully skipped metrics
            for skipped in retail_metrics.get('skipped_metrics', []):
                self.log(f"Skipped: {skipped}")

        if is_partial_week:
            self.log("WARNING: Partial week analysis", "warning")

        # ── 5. INSIGHTS ────────────────────────────────────────────────────
        self.log("[5/6] GENERATING INSIGHTS...")

        # Build unified metrics dict for insight engine
        metrics = {
            'client_id': self.client_id,
            'business_type': business_type,
            'week_ending': week_ending,
            'is_partial_week': is_partial_week,
            'revenue': float(net_revenue),
            'gross_sales': float(gross_sales),
            'returns': float(returns),
            'expenses': float(expenses_total),
            'profit': float(profit),
            'profit_margin': float(profit_margin),
            'avg_order_value': float(aov),
            'avg_basket_value': float(aov),
            'expense_breakdown': expense_breakdown,
            'previous_week': previous_metrics.get('week_ending') if previous_metrics else None,
            'processed_at': datetime.now().isoformat()
        }

        if business_type == 'ecommerce':
            metrics['orders'] = int(orders)
            metrics['product_metrics'] = product_metrics
        else:
            metrics['transactions'] = int(transactions)
            metrics['retail_metrics'] = retail_metrics

        insights = self.generate_insights(metrics, previous_metrics)
        metrics['insights'] = insights
        result['insights'] = insights

        critical_count = sum(1 for i in insights if i['type'] == 'critical')
        warning_count  = sum(1 for i in insights if i['type'] == 'warning')
        positive_count = sum(1 for i in insights if i['type'] == 'positive')

        self.log(f"Generated {len(insights)} insights:")
        self.log(f"  🔴 Critical: {critical_count}")
        self.log(f"  🟡 Warnings: {warning_count}")
        self.log(f"  🟢 Positive: {positive_count}")

        for insight in insights[:3]:
            icon = '🔴' if insight['type'] == 'critical' else ('🟡' if insight['type'] == 'warning' else '🟢')
            self.log(f"{icon} {insight['title']}: {insight['description'][:70]}...")

        # ── 6. SAVE ────────────────────────────────────────────────────────
        self.log("[6/6] SAVING OUTPUTS...")
        timestamp = datetime.now().strftime('%Y%m%d_%H%M')

        sales_clean_path = self.clean_dir / f"sales_{timestamp}.csv"
        sales_df.to_csv(sales_clean_path, index=False)
        result['files']['sales_clean'] = str(sales_clean_path)

        if expenses_df is not None:
            exp_clean_path = self.clean_dir / f"expenses_{timestamp}.csv"
            expenses_df.to_csv(exp_clean_path, index=False)
            result['files']['expenses_clean'] = str(exp_clean_path)

        self.save_metrics(metrics)
        result['files']['metrics_history'] = str(self.history_dir / "metrics_history.jsonl")
        result['files']['current_metrics'] = str(self.history_dir / "current_week.json")

        with open(self.client_dir / "config.json", 'w') as f:
            json.dump(self.config, f, indent=2)

        result['status'] = 'success'
        result['metrics'] = metrics

        self.log(f"\n{'='*60}")
        self.log("✅ PIPELINE COMPLETE")
        self.log(f"{'='*60}")
        health = "PROFITABLE 🟢" if profit > 0 else ("BREAK-EVEN 🟡" if profit == 0 else "LOSING MONEY 🔴")
        self.log(f"Business Health: {health}")
        self.log(f"Week Ending: {week_ending}")
        if is_partial_week:
            self.log("Note: Partial week analysis — data quality warning")
        self.log("Next: Generate PDF report from saved metrics")

        return result


# ══════════════════════════════════════════════════════════════════════════════
# RUNNER
# ══════════════════════════════════════════════════════════════════════════════

def run_client_pipeline(client_id: str):
    """
    Run the pipeline for a client.
    Usage: run_client_pipeline('my_store')
    Expects: data/clients/my_store/raw/sales.csv (and optionally expenses.csv)
    """
    print(f"\n🚀 Starting Business Intelligence Pipeline for: {client_id}")
    print(f"   Looking for files in: data/clients/{client_id}/raw/")
    print("-" * 60)

    pipeline = BusinessIntelligencePipeline(client_id)

    sales_path    = pipeline.raw_dir / "sales.csv"
    expenses_path = pipeline.raw_dir / "expenses.csv"

    if not sales_path.exists():
        print(f"❌ Error: {sales_path} not found!")
        print("   Please add sales.csv to the raw/ folder")
        return

    print("✅ Found: sales.csv")
    exp_file = "expenses.csv" if expenses_path.exists() else None
    if exp_file:
        print("✅ Found: expenses.csv")
    else:
        print("ℹ️  No expenses file found. Will process sales only.")

    result = pipeline.process("sales.csv", exp_file)

    if result['status'] == 'success':
        m = result['metrics']
        bt = m.get('business_type', 'generic')

        print(f"\n🎉 Pipeline completed successfully!")
        print(f"📊 Revenue: ₹{m['revenue']:,.2f}")
        print(f"💰 Profit:  ₹{m['profit']:+,.2f}")
        print(f"📈 Margin:  {m['profit_margin']:+.1f}%")

        if bt == 'ecommerce':
            print(f"📦 Orders: {m.get('orders', 0)}")
            print(f"🎯 AOV:    ₹{m.get('avg_order_value', 0):,.2f}")
        else:
            print(f"🛒 Transactions:      {m.get('transactions', 0)}")
            print(f"🧺 Avg Basket Value:  ₹{m.get('avg_basket_value', 0):,.2f}")
            rm = m.get('retail_metrics', {})
            if rm.get('total_units_sold') is not None:
                print(f"📦 Units Sold:        {rm['total_units_sold']:,}")

        print(f"🎯 Insights: {len(result['insights'])} generated")

        critical = [i for i in result['insights'] if i['type'] == 'critical']
        if critical:
            print(f"\n🚨 CRITICAL INSIGHTS:")
            for i in critical:
                print(f"   • {i['title']}: {i['description']}")

        print(f"\n📄 Next step: Generate PDF report from these metrics")
        print(f"💾 Metrics saved to: data/clients/{client_id}/history/current_week.json")

    else:
        print(f"\n❌ Pipeline failed!")
        for issue in result['validation_issues']:
            print(f"   • {issue['message']}")


# ══════════════════════════════════════════════════════════════════════════════
# TEST DATA GENERATOR
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import sys

    # Usage: python pipeline.py [client_id] [ecom|retail]
    # Defaults to retail test if no args
    client_id   = sys.argv[1] if len(sys.argv) > 1 else "test_supermarket"
    data_type   = sys.argv[2] if len(sys.argv) > 2 else "retail"

    test_dir = Path("data/clients") / client_id / "raw"
    test_dir.mkdir(parents=True, exist_ok=True)

    sales_path    = test_dir / "sales.csv"
    expenses_path = test_dir / "expenses.csv"

    if not sales_path.exists():
        print(f"📝 Creating sample {data_type} test data...")

        dates = pd.date_range(end=datetime.now(), periods=50, freq='D')

        if data_type == "retail":
            products   = ['Amul Milk 1L', 'Fortune Sunflower Oil 1L', 'Parle-G Biscuits 100g',
                          'Aashirvaad Atta 5kg', 'Tata Salt 1kg', 'Maggi Noodles 70g',
                          'Lays Classic 26g', 'Surf Excel 1kg', 'Colgate 200g', 'Vim Bar 200g']
            categories = ['Dairy', 'Oils', 'Snacks', 'Staples', 'Staples', 'Instant Food',
                          'Snacks', 'Household', 'Personal Care', 'Household']
            n = 200
            sample_sales = pd.DataFrame({
                'sale_date':    [dates[i % len(dates)] for i in range(n)],
                'product_name': [products[i % len(products)] for i in range(n)],
                'category':     [categories[i % len(products)] for i in range(n)],
                'qty':          [np.random.randint(1, 15) for _ in range(n)],
                'sale_price':   [np.random.choice([60, 145, 10, 320, 25, 14, 20, 210, 85, 22]) for _ in range(n)],
                'cost_price':   [np.random.choice([45, 110, 7, 240, 18, 10, 14, 160, 60, 15]) for _ in range(n)],
                'stock':        [np.random.randint(5, 100) for _ in range(n)],
            })
            # Sprinkle in some returns
            sample_sales.loc[sample_sales.index[:5], 'sale_price'] *= -1

            sample_expenses = pd.DataFrame({
                'date':     pd.date_range(end=datetime.now(), periods=12, freq='2D'),
                'category': ['rent', 'staff', 'electricity', 'cogs', 'staff',
                             'maintenance', 'wastage', 'cogs', 'staff', 'utilities',
                             'shrinkage', 'cogs'],
                'amount':   [25000, 18000, 4500, 32000, 18000,
                             2000, 3500, 28000, 18000, 1500,
                             2000, 25000]
            })

        else:
            products = ['Premium T-Shirt', 'Designer Jeans', 'Casual Shoes', 'Winter Jacket']
            n = 30
            sample_sales = pd.DataFrame({
                'order_date':   [dates[i % len(dates)] for i in range(n)],
                'product_name': [products[i % len(products)] for i in range(n)],
                'amount':       [1299, 2999, 1999, 3999] * (n // 4) + [1299] * (n % 4),
                'status':       ['delivered'] * (n - 3) + ['returned'] * 3
            })
            sample_sales.loc[sample_sales['status'] == 'returned', 'amount'] *= -1

            sample_expenses = pd.DataFrame({
                'date':     pd.date_range(end=datetime.now(), periods=10, freq='3D'),
                'category': ['facebook', 'google', 'shipping', 'packaging', 'shopify',
                             'rent', 'inventory', 'instagram', 'software', 'other'],
                'amount':   [15000, 8000, 4500, 2000, 3000,
                             8000, 25000, 6000, 1500, 2000]
            })

        sample_sales.to_csv(sales_path, index=False)
        sample_expenses.to_csv(expenses_path, index=False)
        print(f"✅ Created sample {data_type} data in {test_dir}")

    run_client_pipeline(client_id)