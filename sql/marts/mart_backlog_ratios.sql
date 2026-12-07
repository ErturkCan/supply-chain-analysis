-- Backlog and bookings ratios per year. Implied bookings are revenue plus the
-- change in backlog, which ignores cancellations. The first year has none.
SELECT
    fiscal_year,
    revenue_bn,
    backlog_bn,
    backlog_bn / revenue_bn AS backlog_to_revenue,
    12 * (backlog_bn / revenue_bn) AS backlog_months,
    revenue_bn + backlog_bn - LAG(backlog_bn) OVER (ORDER BY fiscal_year) AS implied_bookings_bn,
    (revenue_bn + backlog_bn - LAG(backlog_bn) OVER (ORDER BY fiscal_year)) / revenue_bn AS book_to_bill,
    revenue_bn / LAG(revenue_bn) OVER (ORDER BY fiscal_year) - 1 AS revenue_growth,
    CAST(advanced_units AS DOUBLE) / (advanced_units + standard_units) AS advanced_unit_share
FROM stg_supplier_financials
