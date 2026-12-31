#!/usr/bin/env bash
set -euo pipefail

mkdir -p /lake/warehouse
mkdir -p /lake/metastore
mkdir -p /tmp/spark-local
mkdir -p /opt/spark/logs

chown -R spark:spark /lake /tmp/spark-local /opt/spark/logs

su spark -s /bin/bash -c '
/opt/spark/sbin/start-connect-server.sh \
  --master local[*] \
  --conf spark.connect.grpc.binding.address=0.0.0.0 \
  --conf spark.connect.grpc.binding.port=15002 \
  --conf spark.sql.warehouse.dir=/lake/warehouse \
  --conf spark.sql.catalogImplementation=hive \
  --conf "spark.hadoop.javax.jdo.option.ConnectionURL=jdbc:derby:/lake/metastore/metastore_db;create=true" \
  --conf spark.hadoop.javax.jdo.option.ConnectionDriverName=org.apache.derby.jdbc.EmbeddedDriver \
  --conf spark.local.dir=/tmp/spark-local
'

tail -f /dev/null