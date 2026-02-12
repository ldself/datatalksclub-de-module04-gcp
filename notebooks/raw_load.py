from google.cloud import bigquery
from google.cloud import storage
import os

# --- CONFIGURATION ---
PROJECT_ID = os.environ["GCP_PROJECT"]
DATASET_ID = os.environ["BQ_DATASET"]
TABLE_ID = "raw_{taxi_color}_tripdata"
BUCKET_NAME = os.environ["BUCKET_NAME"]
TABLE_REF_TEMPLATE = f"{PROJECT_ID}.{DATASET_ID}.{TABLE_ID}"
TEMP_TABLE_REF = f"{PROJECT_ID}.{DATASET_ID}.temp_tripdata"

GREEN_SCHEMA = [
    bigquery.SchemaField("VendorID", "INT64"),
    bigquery.SchemaField("lpep_pickup_datetime", "TIMESTAMP"),
    bigquery.SchemaField("lpep_dropoff_datetime", "TIMESTAMP"),
    bigquery.SchemaField("store_and_fwd_flag", "STRING"),
    bigquery.SchemaField("RatecodeID", "INTEGER"),
    bigquery.SchemaField("PULocationID", "INTEGER"),
    bigquery.SchemaField("DOLocationID", "INTEGER"),
    bigquery.SchemaField("passenger_count", "INTEGER"),
    bigquery.SchemaField("trip_distance", "FLOAT64"),
    bigquery.SchemaField("fare_amount", "FLOAT64"),
    bigquery.SchemaField("extra", "FLOAT64"),
    bigquery.SchemaField("mta_tax", "FLOAT64"),
    bigquery.SchemaField("tip_amount", "FLOAT64"),
    bigquery.SchemaField("tolls_amount", "FLOAT64"),
    bigquery.SchemaField("ehail_fee", "FLOAT64"),
    bigquery.SchemaField("improvement_surcharge", "FLOAT64"),
    bigquery.SchemaField("total_amount", "FLOAT64"),
    bigquery.SchemaField("payment_type", "INTEGER"),
    bigquery.SchemaField("trip_type", "INTEGER"),
    bigquery.SchemaField("congestion_surcharge", "FLOAT64"),
]

YELLOW_SCHEMA = [
    bigquery.SchemaField("VendorID", "INT64"),
    bigquery.SchemaField("tpep_pickup_datetime", "TIMESTAMP"),
    bigquery.SchemaField("tpep_dropoff_datetime", "TIMESTAMP"),
    bigquery.SchemaField("passenger_count", "INTEGER"),
    bigquery.SchemaField("trip_distance", "FLOAT64"),
    bigquery.SchemaField("RatecodeID", "INTEGER"),
    bigquery.SchemaField("store_and_fwd_flag", "STRING"),
    bigquery.SchemaField("PULocationID", "INTEGER"),
    bigquery.SchemaField("DOLocationID", "INTEGER"),
    bigquery.SchemaField("payment_type", "INTEGER"),
    bigquery.SchemaField("fare_amount", "FLOAT64"),
    bigquery.SchemaField("extra", "FLOAT64"),
    bigquery.SchemaField("mta_tax", "FLOAT64"),
    bigquery.SchemaField("tip_amount", "FLOAT64"),
    bigquery.SchemaField("tolls_amount", "FLOAT64"),
    bigquery.SchemaField("improvement_surcharge", "FLOAT64"),
    bigquery.SchemaField("total_amount", "FLOAT64"),
    bigquery.SchemaField("congestion_surcharge", "FLOAT64"),
    bigquery.SchemaField("airport_fee", "FLOAT64"),
]

def load_data():
    bq_client = bigquery.Client(project=PROJECT_ID)
    storage_client = storage.Client(project=PROJECT_ID)

    for taxi_color in ["yellow", "green"]:
        print(f"Processing {taxi_color} taxi data...")
        SCHEMA = {"green": GREEN_SCHEMA, "yellow": YELLOW_SCHEMA}[taxi_color]

        TABLE_REF = TABLE_REF_TEMPLATE.replace("{taxi_color}", taxi_color)
    
        # 1. Delete the table if it exists
        bq_client.delete_table(f"{TABLE_REF}", not_found_ok=True)
        print(f"Deleted table {TABLE_REF} (if it existed).")

        # 2. Create the table with Partitioning and Clustering
        table = bigquery.Table(TABLE_REF, schema=SCHEMA)
        table.time_partitioning = bigquery.TimePartitioning(
            type_=bigquery.TimePartitioningType.MONTH,
            field={"green": "lpep_pickup_datetime", "yellow": "tpep_pickup_datetime"}[taxi_color],
        )
        table.clustering_fields = ["PULocationID", "VendorID"]
    
        table = bq_client.create_table(table)
        print(f"Created table {TABLE_REF} with partitioning and clustering.")

        # 3. List all parquet files in the bucket
        bucket = storage_client.get_bucket(BUCKET_NAME)
        blobs = bucket.list_blobs(prefix=f"{taxi_color}_tripdata_")
        parquet_files = [f"gs://{BUCKET_NAME}/{blob.name}" 
                         for blob in blobs 
                         if ((blob.name.endswith('.parquet')) and (taxi_color in blob.name) and
                             ('2019' in blob.name or '2020' in blob.name))]

        # 4. Loop through each file and load it
        for file_uri in sorted(parquet_files):
            print(f"Starting load for: {file_uri}")
            
            try:
                # Step 1: Load into temp table with autodetect
                temp_job_config = bigquery.LoadJobConfig(
                    source_format=bigquery.SourceFormat.PARQUET,
                    autodetect=True,
                    write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
                )
                load_job = bq_client.load_table_from_uri(file_uri, TEMP_TABLE_REF, job_config=temp_job_config)
                load_job.result()
                print(f"Loaded {file_uri} into temp table")

                # Step 2: Append from temp table to target table, casting types
                cast_columns = ", ".join(
                    f"CAST(`{field.name}` AS {field.field_type}) AS `{field.name}`"
                    for field in SCHEMA
                )
                insert_query = f"""
                    INSERT INTO `{TABLE_REF}` ({', '.join(f'`{f.name}`' for f in SCHEMA)})
                    SELECT {cast_columns}
                    FROM `{TEMP_TABLE_REF}`
                """
                query_job = bq_client.query(insert_query)
                query_job.result()
                print(f"Successfully appended {file_uri} to {TABLE_REF}")

                # Step 3: Delete temp table
                bq_client.delete_table(TEMP_TABLE_REF, not_found_ok=True)
                print("Deleted temp table")

            except Exception as e:
                bq_client.delete_table(TEMP_TABLE_REF, not_found_ok=True)
                print(f"FAILED to load {file_uri}. Error: {e}")

if __name__ == "__main__":
    load_data()