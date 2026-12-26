# Learning guide

Start with the saved [notebooks](../notebooks/). You can read their output without running the project. For a local copy of the processed data, follow the [setup instructions](../README.md#local-setup).

1. [Inspect the source](../notebooks/01_data_understanding.ipynb). Use the [dictionary](DATA_DICTIONARY.md) to explain why Electronics has two category IDs.
2. [Review cleaning](../notebooks/02_data_cleaning.ipynb). Check the count of repaired customer rows in the [quality report](../data/processed/data_quality_report.json). Check how [cleaning.py](../scripts/cleaning.py) flags unusual values while keeping the rows.
3. [Follow the transformations](../notebooks/03_data_transformation.ipynb). Pick an order with several lines and add its sales once. Check the result against [transformation.py](../scripts/transformation.py).
4. [Explore the charts](../notebooks/04_exploratory_analysis.ipynb). Compare orders with lines per order around October 2017. Use the [SQL guide](SQL_GUIDE.md) to reproduce the comparison with Q37.
5. [Read the statistical tests](../notebooks/05_statistical_analysis.ipynb). Compare the dollar difference in profit with the p-value. A small p-value alone says little about the size or cause of a difference.
6. [Study customer behavior](../notebooks/06_business_analytics.ipynb). Check whether popular product pairs occur together more often than expected.
7. [Compare forecasts](../notebooks/07_advanced_analytics.ipynb). Look at how errors change when the test period includes October 2017.

Open the [Excel workbook](../excel/Retail_Sales_Analytics.xlsx) and change the year in `Dashboard!C4`. Compare the results with the [executive summary](../reports/EXECUTIVE_SUMMARY.md). The workbook uses full totals alongside a stratified sample of 2,500 lines in `Data_Sample`.

To regenerate the charts or workbook after setup, run `python -m scripts.generate_visuals` or `python -m scripts.build_excel`. These commands replace the corresponding outputs.
