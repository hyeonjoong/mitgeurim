Make a one-page report from sales.csv (columns: order_id, date, region, product, amount_eur, refunded) for the five people in the sales team.
- Output: one Markdown file, `report.md`, in English. No charts, no HTML, no PDF.
- Period: 1 January to 31 December 2025. Leave out rows where refunded is "yes" and say how many were left out.
- Contents, in this order: total revenue in EUR, a table of revenue per month, a table of revenue per region, the five products with the highest revenue.
- Round to whole euros. Do not compare with other years, do not give recommendations, do not explain causes.
- Rows with a missing amount or date: leave out, and give their number at the end.
- Do not change sales.csv. Calculate with a Python script `report.py` that uses only the standard library and keep that script.
