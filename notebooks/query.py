from google.cloud import bigquery
import pandas as pd
import os

# GOOGLE_APPLICATION_CREDENTIALS is already set in the environment
client = bigquery.Client(project=os.environ["GCP_PROJECT"])

# # Query a dbt model
# query = """
#     SELECT *
#     FROM `my-gcp-project-id.my_dbt_dataset.my_model`
#     LIMIT 100
# """
# df = client.query(query).to_dataframe()
# print(df)

# List all tables in your dbt dataset
dataset_ref = client.dataset(os.environ["BQ_DATASET"])
tables = list(client.list_tables(dataset_ref))
for t in tables:
    print(f"{t.table_type}: {t.table_id}")