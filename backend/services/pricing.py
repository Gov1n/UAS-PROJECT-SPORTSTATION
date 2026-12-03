# Harga jual efektif: diskon hanya berlaku selama NOW() berada dalam [DiscountStart, DiscountEnd];
# selebihnya (hangus) kembali ke BasePrice.
ACTIVE_DISCOUNT_SQL = "(p.DiscountPercent > 0 AND NOW() BETWEEN p.DiscountStart AND p.DiscountEnd)"

EFFECTIVE_PRICE_SQL = (
    "CASE WHEN " + ACTIVE_DISCOUNT_SQL + " "
    "THEN ROUND(p.BasePrice * (1 - p.DiscountPercent / 100), 0) ELSE p.BasePrice END"
)