# ecommerce-analysis-dashboard
E-commerce analysis and dashboard Python project.

Project Description:
E-commerce analysis provided by the data from brazilian online store Olist. Goal of the project was to answer three research questions:
* Which product categories generate the highest profits?
* What factors influence product popularity (e.g. price, length of description, number of photos, etc.)?
* What distinguishes the best sellers (that were found in the marketing dataset, which contains more information about such sellers)?

In order to answer those research questions, I handled and cleaned the data, performed initial analysis and then moved the cleaned dataframes to a database in which I connected related dataframes. Using Django, I created an interactive dashboard containing many graphs, many of them interactive/changable, which allow for the analysis of stated research questions.

Dataset:
Original dataset link (it’s actually two):
* Main dataset – 9 files - https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce?select=olist_order_payments_dataset.csv
* Second, connected dataset – 2 files - https://www.kaggle.com/datasets/olistbr/marketing-funnel-olist?select=olist_marketing_qualified_leads_dataset.csv

How to Run:
1. Download the dataset from the links above.
2. Place the data files in folder ‘data’ (has to be manually created), which should be located in the main project folder that also contains exploratory.py file and PythonProject folder.
3. Run exploratory.py. (best done in interpreter as it makes point 4. easier)
4. Open terminal in the python interpreter and type: ‘cd PythonProject’ (Enter) and then ‘python manage.py runserver’ (Enter)
(If ran in cmd then specify full path to the project folder: ‘cd C:\.........................................\python_project_ecommerce\PythonProject’ )
5. Open displayed link and dashboard with populated tables, charts, tabs and text should be shown.
