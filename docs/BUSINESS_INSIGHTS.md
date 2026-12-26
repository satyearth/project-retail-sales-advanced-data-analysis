# Business findings

The [DataCo dataset](../data/README.md) has 180,519 lines from 65,752 orders. Unless stated otherwise, figures cover the 172,765 lines on 62,897 valid orders from 20,261 customers. Valid orders exclude cancellations and suspected fraud. All amounts are in USD.

Gross sales were $35,214,429.67 and discounts totaled $3,569,808.33. Reported net sales were $31,644,665.09, which is $0.25 below gross sales less discounts across all valid lines. Profit was $3,806,420.63, or 12.03% of net sales. Orders averaged 2.75 lines and $503.12 per order, compared with $183.17 per line. See [reconciliation](VERIFICATION.md) for rounding differences.

## More orders, smaller baskets

Net sales were $10.62M in 2015, $10.60M in 2016 and $10.14M in 2017. From 2016 to 2017, orders rose from 19,955 to 20,910 (+4.8%) while sales fell 4.3%. Smaller baskets coincided with new departments appearing in October 2017.

| Period | Orders | Lines | Lines per order | Net sales | Average order value |
| --- | ---: | ---: | ---: | ---: | ---: |
| Jan 2015–Sep 2017 | 54,854 | 164,572 | 3.00 | $29.46M | $537.13 |
| Oct 2017–Jan 2018 | 8,043 | 8,193 | 1.02 | $2.18M | $271.16 |

January 2018 alone had 2,037 orders, $284,672.01 in sales and a $139.75 average order value.

The [forecast comparison](../notebooks/07_advanced_analytics.ipynb) tested three methods. For January–September 2017, the last observed value gave the lowest mean absolute percentage error (3.67%) and the lowest mean absolute error ($34,324.67). Seasonal naive scored 4.41% and Holt-Winters 4.62%. Extending the test through January 2018 raised those errors to 32.62%, 32.95% and 33.67%, respectively. Root mean square errors ranged from $237K to $242K.

## Products and margins

It took eight of 118 products (6.8%) to reach the 80% sales threshold. Their combined share was 84.73%. The top five accounted for 60.6%. The Field & Stream Sportsman 16 Gun Fire Safe led with $5.96M (18.85%).

Four departments accounted for 91.6% of sales.

| Department | Net sales | Share | Margin |
| --- | ---: | ---: | ---: |
| Fan Shop | $14.73M | 46.55% | 11.95% |
| Apparel | $6.86M | 21.67% | 12.33% |
| Golf | $3.96M | 12.52% | 12.02% |
| Footwear | $3.44M | 10.88% | 11.29% |

Margins were highest in Fitness (13.23%), Outdoors (13.10%) and Technology (12.49%). Book Shop (7.84%), Pet Shop (9.78%) and Health and Beauty (10.17%) had the lowest margins. In Health and Beauty, 23.41% of lines lost money.

Two categories share the name Electronics. Footwear (ID 13, four products) earned $11,086.44 on $98,939.75 in sales. Outdoors (ID 37, seven products) earned $27,423.62 on $221,607.34.

## Discounts and losses

Across all valid orders, 32,295 lines (18.69%) lost $3,708,393.18 before gains on other lines. From no discount through discounts above 20%, loss rates ranged from 18.27% to 19.02% and weighted margins from 11.70% to 12.95%.

Discounted lines averaged $21.77 profit (median $31.32), compared with $26.42 (median $35.20) at full price. The [statistical tests](../notebooks/05_statistical_analysis.ipynb) found a difference (Welch’s t = −3.99, p = 6.58 × 10⁻⁵ and Mann–Whitney p = 1.12 × 10⁻¹⁶). They cannot establish that discounts caused the difference.

Line sales explained only 1.83% of profit variation (Pearson r = 0.1353, linear regression with HC3 standard errors, R² = 0.0183). Unit costs and actual freight charges are unavailable.

## Shipping and excluded orders

The late delivery flag appeared on 57.29% of valid lines. Rates varied little across markets (56.84%–57.69%) but differed by service (χ² = 40,058.7, Cramér’s V = 0.4815). Days and rates below are weighted by line item.

| Service | Orders | Scheduled days | Mean actual days | Flagged lines |
| --- | ---: | ---: | ---: | ---: |
| First Class | 9,602 | 1 | 2.00 | 100.00% |
| Second Class | 12,256 | 2 | 3.99 | 79.83% |
| Same Day | 3,407 | 0 | 0.48 | 47.93% |
| Standard Class | 37,632 | 4 | 3.99 | 39.77% |

Across all orders, 2,855 exclusions covered 7,754 lines and $1,409,737.30. Cancellations accounted for 3,692 lines ($668,244.99) and suspected fraud for 4,062 ($741,492.32). Rounding each status separately adds one cent.

- Combined exclusions totaled $420.8K in Europe, $405.9K in LATAM, $297.0K in Pacific Asia, $206.5K in USCA and $79.5K in Africa.
- Of 18,077 `TRANSFER` orders, 1,488 (8.23%) carried a suspected fraud flag. No `CASH`, `DEBIT` or `PAYMENT` orders carried one. The flags do not confirm fraud.
- Among destinations with at least 500 orders, flag rates were highest in Nicaragua (2.77%), Cuba (2.69%), Francia (2.61%), Brasil (2.53%) and Colombia (2.47%).

## Customers and repeat purchases

Consumer buyers accounted for $16.42M (51.88%, $503.39 per order), Corporate $9.62M (30.40%, $505.92) and Home Office $5.61M (17.72%, $497.61). Neither test found a significant difference in order values at 5% (ANOVA F = 2.39, p = 0.092 and Kruskal–Wallis H = 5.34, p = 0.069).

Across the full period, 11,644 buyers (57.47%) placed at least two valid orders. Of 9,971 buyers in 2015, 8,064 returned in 2016 (80.87%). Of 10,050 in 2016, 7,091 returned in 2017 (70.56%). Across all three years, 5,714 bought every year. For the January 2015 cohort, repeat rates at months 1, 3, 6 and 12 were 11.0%, 12.2%, 11.2% and 11.9%.

It took 8,353 customers (41.2%) to reach 80% of sales. The [customer analysis](../notebooks/06_business_analytics.ipynb) groups buyers by recency, frequency and monetary value (RFM). At Risk included 7,512 buyers (37.1%) and $17.37M (54.9%) of past sales. Loyal Customers included 3,258 (16.1%) and $10.28M (32.5%). Recent / New included 7,453 (36.8%).

In the 54,854 orders before October 2017, Nike CJ Elite 2 cleats and the Perfect Rip Deck appeared together 5,910 times (10.77%). Leading pairs had lift of 0.93–0.94. Values below 1 mean the products appeared together less often than their individual popularity would predict under independence.
