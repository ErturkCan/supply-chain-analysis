-- Fictional yearly revenue and backlog, in arbitrary billions.
SELECT
    CAST(year AS INT) AS fiscal_year,
    CAST(revenue_bn AS DOUBLE) AS revenue_bn,
    CAST(backlog_bn AS DOUBLE) AS backlog_bn,
    CAST(advanced_units AS INT) AS advanced_units,
    CAST(standard_units AS INT) AS standard_units
FROM raw_supplier_financials
