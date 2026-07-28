# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository purpose

This is a personal coursework repository for a Data Engineering training program (EPAM BDCC — Big Data & Cloud Computing). Each top-level directory is an **independent homework module** covering a Kafka or Spark topic, deployed against a real cloud provider (AWS or Azure) for the duration of the exercise and then torn down. There is no shared build system, dependency file, or source tree across modules — treat each directory as its own project root.

## Repository layout

| Module | Topic | Cloud | Runtime |
|---|---|---|---|
| `KAFKA-BASICS/` | Clickstream demo: ksqlDB, Kafka Connect (datagen), Elasticsearch, Grafana | local Docker only | docker-compose |
| `KAFKA-CONNECT/` | Kafka Connect reading Avro from Azure Blob Storage into a topic | Azure (AKS) | Kubernetes + Helm |
| `KAFKA-STREAM/` | Faust stream processor enriching the `expedia` topic into `expedia_ext` | Azure (AKS) | Kubernetes + Docker + Python (Faust) |
| `SPARK-BASICS/` | PySpark batch ETL joining hotels/weather, geocoding + PII encryption | AWS (EKS) | spark-submit in Docker |
| `SPARK STREAMING/` | Structured Streaming medallion pipeline (bronze/silver/gold) with Auto Loader | Azure Databricks | Databricks notebooks |
| `SPARK-SQL-WITH-DATABRICKS/` | Same medallion pipeline, SQL/analysis focus | Azure Databricks | Databricks notebooks |
| `SPARK-ML/` | MLflow end-to-end example | Azure Databricks (ML runtime) | Databricks notebook / MLflow |

Each module directory follows the same internal convention:
- `README.md` — step-by-step instructions for that module's exercise (infra provisioning → deploy → verify → **destroy**).
- `setup-windows.md` / `setup-macos.md` / `setup-ubuntu.md` — OS-specific prerequisite/tooling setup.
- `terraform/` — IaC for that module's cloud resources (own state, own `main.tf`/`variables.tf`/`versions.tf`).
- `result/` — a PDF write-up of the completed homework (submitted deliverable, not source).
- Module-specific app code (`src/`, `connectors/`, notebooks, Dockerfiles) as needed.

Because each module is graded/submitted independently, **do not merge code or add cross-module abstractions/shared libraries** — changes belong inside the one module directory they concern.

## Working in a module

### KAFKA-BASICS (local only)
```bash
mkdir -p confluent-hub-components/ && chmod -R 777 confluent-hub-components/
docker-compose up -d
docker-compose ps -a                 # verify all services are Up
./sessionize-data.sh                 # from repo root, generates session windows
docker-compose down --remove-orphans # teardown
```
ksqlDB statements live in `ksql/ksql-clickstream-demo/`; loaded via `RUN SCRIPT '/scripts/....sql'` inside `docker-compose exec ksqldb-cli ksql http://ksqldb-server:8088`.

### KAFKA-CONNECT / KAFKA-STREAM (Azure + AKS)
Both follow the same lifecycle: Terraform provisions AKS/ACR/storage → build & push a connector/app Docker image to ACR → `kubectl apply -f confluent-platform.yaml` and `producer-app-data.yaml` → create Kafka topics via `kubectl exec kafka-0 -c kafka -- kafka-topics ...` → verify in Control Center (`kubectl port-forward controlcenter-0 9021:9021`).
```bash
cd terraform/ && terraform init && terraform plan -out terraform.plan && terraform apply terraform.plan
# ... build/push image, kubectl apply manifests ...
terraform destroy   # required teardown step — free-tier accounts have strict quotas
```
`KAFKA-STREAM/src/main.py` is a Faust app (`faust.App`, `@app.agent`) consuming `expedia` and producing `expedia_ext`, classifying each booking's `stay_category` from `srch_ci`/`srch_co` dates.

### SPARK-BASICS (AWS + EKS)
```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python3 setup.py bdist_egg           # builds sparkbasics egg into docker/dist/
docker build -t m06-spark-image -f docker/Dockerfile docker/ --build-context extra-source=./
# local smoke test:
docker run --rm -it m06-spark-image spark-submit --master "local[*]" --py-files PATH_TO_EGG.egg /PATH/TO/main_etl.py
```
Run the unit tests (pytest):
```bash
pytest src/test/etl_tests.py -v --html=src/test/report.html
```
Notes on tests: `TestGeocodingAPI`/`TestLatLngWithAPI` make **real** calls to the OpenCage geocoding API and require `OPENCAGE_API_KEY` in the environment — they `pytest.skip` if it's not set. `TestEncryption`/`TestGeohash` are pure unit tests with no external dependency.

Cluster deploy is via `spark-submit --master k8s://... --deploy-mode cluster` (see `SPARK-BASICS/README.md` §6) after setting up an IAM service account (`eksctl create iamserviceaccount`) and applying `spark_config/spark-role.yaml` + `spark-rolebinding.yaml`.

### SPARK STREAMING / SPARK-SQL-WITH-DATABRICKS / SPARK-ML (Azure Databricks)
Terraform provisions the Databricks workspace; notebooks are run interactively on a Databricks cluster (single node, ML runtime for `SPARK-ML`, standard runtime otherwise). Notebook execution order for the streaming/SQL modules:
1. `01_create_metadata.ipynb` — creates `bronze`, `silver`, `gold` schemas.
2. `02_load_bronze_data.ipynb` — Auto Loader streaming read → PII encrypt → write Bronze Delta table (checkpoints under `/checkpoints/bronze/...`).
3. `03_bronze_to_silver.ipynb` — decrypt, trim/clean, dedupe → Silver Delta table.
4. `04_silver_to_gold.ipynb` — aggregate/curate → Gold Delta table.
`encryption_utils.ipynb` defines the shared `PIIEncryptor` used via `%run ./encryption_utils` at the top of each notebook — it must be run (or `%run`) before the load/transform cells.

## Cross-module conventions

- **PII handling**: PII columns (names, addresses, emails) are encrypted with Spark's built-in `aes_encrypt`/`aes_decrypt` (base64-encoded) before landing in Bronze, and only decrypted downstream when needed (`SPARK-BASICS/src/main/python/encryption.py`, `PIIEncryptor` in the Databricks notebooks). When adding new PII fields, wire them through the same encrypt/decrypt helper rather than inlining new crypto logic.
- **Geocoding + geohashing**: missing lat/lng is backfilled via the OpenCage API (`geocoding.py`'s `GeocoderService`), then hashed with `pygeohash` (`ghsh.encode(lat, lng, precision=4)`) so hotels and weather records can be joined on `geohash`.
- **Secrets are placeholders, not real values**: files in this repo intentionally contain dummy values like `OPENCAGE_API_KEY="xxx"`, `PII_ENCRYPTION_KEY="yyy"`, and `<PLACEHOLDER>` tokens in Terraform/YAML. Never fill these with real keys/credentials in commits — supply them via environment variables or local overrides instead (see the commented-out local `SparkSession` block in `main_etl.py` using `os.getenv(...)`).
- **Terraform lifecycle is provision → use → destroy**: every module's README ends with a mandatory `terraform destroy` (and, for k8s modules, `kubectl delete -f ...` / `helm uninstall` first) because these are graded exercises run against free-tier cloud accounts with tight quotas. When modifying a module's infra, keep this teardown step intact and up to date.
- **Windows CRLF gotcha**: shell scripts under `docker/` (e.g. `entrypoint.sh`) must be LF, not CRLF — Windows users run `dos2unix` before building. Preserve LF line endings if editing these scripts.
