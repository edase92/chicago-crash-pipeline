FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN dbt system install-drivers \
    && find /root/.cache/com.getdbt/adbc -name 'libadbc_driver_*.so' \
       ! -name 'libadbc_driver_bigquery-*' ! -name 'libadbc_driver_dbt-*' -delete \
    && rm -rf logs

CMD ["dbt", "build", "--target", "prod"]
