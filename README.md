# DataTalksClub DE Module 04 (GCP)

Data Engineering Zoomcamp - Module 4: Analytics Engineering with containerized dbt and BigQuery on Google Cloud Platform.

This project builds a complete analytics pipeline for NYC taxi trip data (green, yellow, and for-hire vehicles) using a dimensional modeling approach. Raw trip records are transformed through staging, intermediate, and marts layers into business-ready fact and dimension tables.

## Architecture

```text
Raw Data (Parquet in GCS)
  |
  v
BigQuery ──► Staging (Views) ──► Intermediate (Tables) ──► Marts (Tables) ──► Reporting (Tables)
                |                      |                       |
         Type casting,          Union green/yellow,     Fact & dimension
         filtering nulls        deduplication,          tables with zone
                                payment enrichment      and vendor context
```

### Data Flow

```text
green_tripdata ──► stg_green_tripdata ──┐
                                        ├──► int_trips_unioned ──► int_trips ──► fct_trips ──► fct_monthly_zone_revenue
yellow_tripdata ──► stg_yellow_tripdata ┘         |                   |              |
                                                  |                   |              ├── dim_zones (pickup/dropoff)
fhv_tripdata ──► stg_fhv_tripdata        service_type added    payment_type_lookup  └── dim_vendors
```

### Tech Stack

| Tool     | Purpose                         |
|----------|---------------------------------|
| dbt      | Data transformation and testing |
| BigQuery | Cloud data warehouse            |
| Docker   | Containerized execution         |
| Python   | Data ingestion scripts          |
| GCS      | Raw parquet file storage        |

## Project Structure

```text
.
├── docker-compose.yml
├── Dockerfile
├── profiles.yml
├── requirements.txt
├── .env                               # GCP environment variables
├── credentials/
│   └── service-account.json           # GCP service account key (read-only mount)
├── notebooks/
│   ├── raw_load.py                    # GCS-to-BigQuery ingestion script
│   └── query.py                       # BigQuery query utilities
└── taxi_rides_ny/                     # dbt project
    ├── dbt_project.yml
    ├── packages.yml
    ├── macros/
    │   ├── get_trip_duration_minutes.sql
    │   ├── get_vendor_data.sql
    │   └── safe_cast.sql
    ├── models/
    │   ├── staging/                    # Views - type casting and filtering
    │   │   ├── stg_green_tripdata.sql
    │   │   ├── stg_yellow_tripdata.sql
    │   │   ├── stg_fhv_tripdata.sql
    │   │   ├── sources.yml
    │   │   └── schema.yml
    │   ├── intermediate/              # Tables - union, dedup, enrichment
    │   │   ├── int_trips_unioned.sql
    │   │   ├── int_trips.sql
    │   │   └── schema.yml
    │   └── marts/                     # Tables - dimensional model
    │       ├── dim_zones.sql
    │       ├── dim_vendors.sql
    │       ├── fct_trips.sql          # Incremental
    │       ├── schema.yml
    │       └── reporting/
    │           ├── fct_monthly_zone_revenue.sql
    │           └── schema.yml
    └── seeds/
        ├── taxi_zone_lookup.csv       # 265 NYC taxi zones
        └── payment_type_lookup.csv    # Payment type descriptions
```

## Models

### Staging

| Model                 | Materialization | Description                                                   |
|-----------------------|-----------------|---------------------------------------------------------------|
| `stg_green_tripdata`  | View            | Standardizes green taxi columns, casts types, filters nulls   |
| `stg_yellow_tripdata` | View            | Standardizes yellow taxi columns, casts types, filters nulls  |
| `stg_fhv_tripdata`    | View            | Standardizes for-hire vehicle columns, casts types            |

### Intermediate

| Model               | Materialization | Description                                                          |
|---------------------|-----------------|----------------------------------------------------------------------|
| `int_trips_unioned` | Table           | Unions green and yellow trips with a `service_type` column           |
| `int_trips`         | Table           | Generates surrogate keys, deduplicates, joins payment descriptions   |

### Marts

| Model                      | Materialization | Description                                                      |
|----------------------------|-----------------|------------------------------------------------------------------|
| `dim_zones`                | Table           | NYC taxi zone dimension (borough, zone, service zone)            |
| `dim_vendors`              | Table           | Vendor dimension (Creative Mobile Technologies, VeriFone Inc.)   |
| `fct_trips`                | Incremental     | Core fact table with trip details, zone context, and duration    |
| `fct_monthly_zone_revenue` | Table           | Aggregated monthly revenue by pickup zone and service type       |

### Macros

| Macro                       | Description                                                          |
|-----------------------------|----------------------------------------------------------------------|
| `get_trip_duration_minutes` | Calculates trip duration in minutes using `dbt.datediff`             |
| `get_vendor_data`           | Maps vendor IDs to company names via a Jinja CASE statement          |
| `safe_cast`                 | Cross-database safe type casting (BigQuery `safe_cast` vs `cast`)    |

## Setup

### Prerequisites

- Docker and Docker Compose
- A Google Cloud Platform project with BigQuery enabled
- A GCP service account key with BigQuery access

### Environment Variables

Create a `.env` file in the project root:

```env
GCP_PROJECT=your-gcp-project-id
BQ_DATASET=your_dataset_name
BQ_LOCATION=US
```

Place your service account JSON key at `credentials/service-account.json`.

### Build and Start the Container

```bash
docker compose up -d --build
```

### Run dbt Commands

Commands can be executed from outside the container:

```bash
docker compose exec dbt-bigquery dbt debug   # Verify connection
docker compose exec dbt-bigquery dbt deps    # Install dependencies
docker compose exec dbt-bigquery dbt seed    # Load seed data
docker compose exec dbt-bigquery dbt run     # Run models
docker compose exec dbt-bigquery dbt test    # Run tests
docker compose exec dbt-bigquery dbt build   # Run + test combined
```

Alternatively, use the [Dev Containers](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers) VS Code extension:

1. `Shift+Command+P` > **Attach to Running Container**
1. Open the `taxi_rides_ny` folder
1. Run dbt commands directly from the integrated terminal

### Build for Production

```bash
docker compose exec dbt-bigquery dbt build --target prod
```

### Environments

| Target | Dataset              | Threads | Data Scope                     |
|--------|----------------------|---------|--------------------------------|
| `dev`  | `${BQ_DATASET}-dev`  | 4       | Sampled (Jan 1 - Feb 1, 2019)  |
| `prod` | `${BQ_DATASET}`      | 8       | Full dataset                   |

## Dependencies

| Package            | Version          |
|--------------------|------------------|
| dbt-labs/dbt_utils | >=1.3.0, <2.0.0  |
| dbt-labs/codegen   | >=0.14.0, <1.0.0 |

| Python Package                  | Version  |
|---------------------------------|----------|
| dbt-bigquery                    | >=1.9.0  |
| google-cloud-bigquery           | latest   |
| google-cloud-bigquery-storage   | latest   |
| pandas                          | latest   |
| pyarrow                         | latest   |
| db-dtypes                       | latest   |

## Homework Questions

### Question 1. dbt Lineage and Execution

Given a dbt project with the following structure:

```
models/
├── staging/
│   ├── stg_green_tripdata.sql
│   └── stg_yellow_tripdata.sql
└── intermediate/
    └── int_trips_unioned.sql (depends on stg_green_tripdata & stg_yellow_tripdata)
```

If you run `dbt run --select int_trips_unioned`, what models will be built?

#### *Answer:*

`stg_green_tripdata`, `stg_yellow_tripdata`, and `int_trips_unioned` (upstream dependencies)

---

### Question 2. dbt Tests

You've configured a generic test like this in your `schema.yml`:

```yaml
columns:
  - name: payment_type
    data_tests:
      - accepted_values:
          arguments:
            values: [1, 2, 3, 4, 5]
            quote: false
```

Your model `fct_trips` has been running successfully for months. A new value `6` now appears in the source data.

What happens when you run `dbt test --select fct_trips`?

#### *Answer:*

dbt will fail the test, returning a non-zero exit code

---

### Question 3. Counting Records in `fct_monthly_zone_revenue`

After running your dbt project, query the `fct_monthly_zone_revenue` model.

What is the count of records in the `fct_monthly_zone_revenue` model?

#### *Answer:*

12,184

```sql
SELECT count(*) 
FROM `fct_monthly_zone_revenue` 
```

---

### Question 4. Best Performing Zone for Green Taxis (2020)

Using the `fct_monthly_zone_revenue` table, find the pickup zone with the **highest total revenue** (`revenue_monthly_total_amount`) for **Green** taxi trips in 2020.

Which zone had the highest revenue?

#### *Answer:*

East Harlem North

```sql
SELECT 
pickup_zone, sum(revenue_monthly_total_amount)
FROM `fct_monthly_zone_revenue`
WHERE 
service_type = 'Green' AND EXTRACT(YEAR FROM revenue_month) = 2020
group by pickup_zone
ORDER BY sum(revenue_monthly_total_amount) desc
LIMIT 1
```

---

### Question 5. Green Taxi Trip Counts (October 2019)

Using the `fct_monthly_zone_revenue` table, what is the **total number of trips** (`total_monthly_trips`) for Green taxis in October 2019?

#### *Answer:*

384,624

```sql
SELECT sum(total_monthly_trips)
FROM `fct_monthly_zone_revenue` 
WHERE service_type = 'Green' AND EXTRACT(YEAR FROM revenue_month) = 2019 AND EXTRACT(MONTH FROM revenue_month) = 10;
```

---

### Question 6. Build a Staging Model for FHV Data

Create a staging model for the **For-Hire Vehicle (FHV)** trip data for 2019.

1. Load the [FHV trip data for 2019](https://github.com/DataTalksClub/nyc-tlc-data/releases/tag/fhv) into your data warehouse
2. Create a staging model `stg_fhv_tripdata` with these requirements:
   - Filter out records where `dispatching_base_num IS NULL`
   - Rename fields to match your project's naming conventions (e.g., `PUlocationID` → `pickup_location_id`)

What is the count of records in `stg_fhv_tripdata`?

#### *Answer:*

43,244,693

```sql
SELECT count(*) FROM `stg_fhv_tripdata`
```

---
